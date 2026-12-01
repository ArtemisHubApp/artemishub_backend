import asyncio
import logging
from typing import Annotated

import httpx
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, ValidationError

from artemis_backend.application.portas import LeitorIndisponivel
from artemis_backend.domain.curriculo import (
    MODELO_MAXIMO,
    TEXTO_MAXIMO,
    ArquivoRecusado,
    Categoria,
    LeituraDeCurriculo,
    Origem,
    TipoDeArquivo,
    TrechoPessoal,
)

_log = logging.getLogger(__name__)

_LIMITE_EM_SEGUNDOS = 90.0
_TIPOS_MIME = {"pdf": "application/pdf", "jpeg": "image/jpeg", "png": "image/png"}


def _sem_nul(texto: str) -> str:
    if "\x00" in texto:  # o Postgres não guarda NUL
        raise ValueError("caractere inválido")
    return texto


Texto = Annotated[str, AfterValidator(_sem_nul), Field(min_length=1)]


class _Contrato(BaseModel):
    """Espelha contratos/leitor.v1.schema.json, sem conversão de tipos nem campo a mais."""

    model_config = ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True)


class _Trecho(_Contrato):
    categoria: Categoria
    texto: Annotated[Texto, Field(max_length=300)]


class _Leitura(_Contrato):
    texto: Annotated[Texto, Field(max_length=TEXTO_MAXIMO)]
    origem: Origem
    modelo: Annotated[str, Field(max_length=MODELO_MAXIMO)]
    trechos: Annotated[list[_Trecho], Field(max_length=50)]


class LeitorHttp:
    """Cliente do `POST /v1/ler`. Não registra o arquivo, o texto nem o token; não tenta de novo."""

    def __init__(
        self,
        url: str,
        token: str,
        timeout: float = _LIMITE_EM_SEGUNDOS,
        transporte: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._endereco = url.rstrip("/") + "/v1/ler"
        self._timeout = timeout
        self._cliente = httpx.AsyncClient(
            headers={"Authorization": f"Bearer {token}"},
            timeout=None,
            follow_redirects=False,
            trust_env=False,
            transport=transporte,
        )

    async def ler(self, conteudo: bytes, tipo: TipoDeArquivo) -> LeituraDeCurriculo:
        resposta = await self._enviar(conteudo, tipo)
        if resposta.status_code == httpx.codes.UNPROCESSABLE_ENTITY:
            raise ArquivoRecusado("tipo")
        if resposta.status_code != httpx.codes.OK:
            raise self._indisponivel(f"status {resposta.status_code}")
        try:
            lida = _Leitura.model_validate_json(resposta.content)
        except ValidationError:
            # A mensagem do pydantic pode citar o conteúdo recebido.
            raise self._indisponivel("resposta fora do contrato") from None
        trechos = tuple(TrechoPessoal(t.categoria, t.texto) for t in lida.trechos)
        return LeituraDeCurriculo(lida.texto, lida.origem, lida.modelo, trechos)

    async def fechar(self) -> None:
        await self._cliente.aclose()

    async def _enviar(self, conteudo: bytes, tipo: TipoDeArquivo) -> httpx.Response:
        cabecalhos = {"Content-Type": _TIPOS_MIME[tipo]}
        try:
            async with asyncio.timeout(self._timeout):
                return await self._cliente.post(
                    self._endereco, content=conteudo, headers=cabecalhos
                )
        except (httpx.HTTPError, httpx.InvalidURL, OSError) as erro:  # TimeoutError é OSError
            raise self._indisponivel(type(erro).__name__) from None

    @staticmethod
    def _indisponivel(motivo: str) -> LeitorIndisponivel:
        _log.warning("Leitor de currículo indisponível: %s", motivo)
        return LeitorIndisponivel(motivo)
