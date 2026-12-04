import asyncio
import logging

import httpx
from pydantic import BaseModel, ValidationError

from artemis_backend.adapters.esquemas_mercado import FaixaSaida, OcupacoesSaida
from artemis_backend.application.portas import MercadoIndisponivel

_log = logging.getLogger(__name__)

_LIMITE_EM_SEGUNDOS = 10.0


class MercadoHttp:
    """Cliente das rotas `GET /v1/mercado/...` dos agents. Somente leitura, sem dado pessoal."""

    def __init__(
        self,
        url: str,
        token: str,
        timeout: float = _LIMITE_EM_SEGUNDOS,
        transporte: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base = url.rstrip("/") + "/v1/mercado"
        self._timeout = timeout
        self._cliente = httpx.AsyncClient(
            headers={"Authorization": f"Bearer {token}"},
            timeout=None,
            follow_redirects=False,
            trust_env=False,
            transport=transporte,
        )

    async def ocupacoes(self, termo: str) -> OcupacoesSaida:
        return await self._obter("/ocupacoes", {"termo": termo}, OcupacoesSaida)

    async def faixa(self, cbo_familia: str, uf: str) -> FaixaSaida:
        return await self._obter("/faixa", {"cbo_familia": cbo_familia, "uf": uf}, FaixaSaida)

    async def fechar(self) -> None:
        await self._cliente.aclose()

    async def _obter[M: BaseModel](
        self, rota: str, parametros: dict[str, str], modelo: type[M]
    ) -> M:
        try:
            async with asyncio.timeout(self._timeout):
                resposta = await self._cliente.get(self._base + rota, params=parametros)
        except (httpx.HTTPError, httpx.InvalidURL, OSError) as erro:  # TimeoutError é OSError
            raise _indisponivel(type(erro).__name__) from None
        if resposta.status_code != httpx.codes.OK:
            raise _indisponivel(f"status {resposta.status_code}")
        try:
            return modelo.model_validate_json(resposta.content)
        except ValidationError:
            raise _indisponivel("resposta fora do contrato") from None


def _indisponivel(motivo: str) -> MercadoIndisponivel:
    _log.warning("Consulta salarial indisponível: %s", motivo)
    return MercadoIndisponivel(motivo)
