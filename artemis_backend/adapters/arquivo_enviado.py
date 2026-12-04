"""Lê um `multipart/form-data` só em memória.

O `UploadFile` do FastAPI passa para um arquivo temporário em disco acima de 1 MB, e o arquivo
enviado (currículo, imagem da Rede) não pode ir para o disco. Por isso o corpo é lido aqui, com
limite, sem ter para onde transbordar.
"""

from collections.abc import AsyncIterator
from dataclasses import dataclass

from fastapi import Request
from python_multipart.exceptions import FormParserError
from starlette.datastructures import UploadFile
from starlette.formparsers import FormParser, MultiPartException, MultiPartParser

from artemis_backend.domain.curriculo import TAMANHO_MAXIMO, ArquivoRecusado

CAMPO = "arquivo"
_FOLGA_DO_MULTIPART = 64 * 1024  # fronteiras, cabeçalhos e campos de texto


class PedidoSemArquivo(ValueError):
    """Não é `multipart/form-data`, ou está estragado, ou falta o arquivo do currículo."""


class ArquivoGrandeDemais(ValueError):
    pass


@dataclass(frozen=True)
class Formulario:
    campos: dict[str, str]
    arquivo: bytes | None


async def _corpo_limitado(request: Request, maximo: int) -> AsyncIterator[bytes]:
    lidos = 0
    async for bloco in request.stream():
        lidos += len(bloco)
        if lidos > maximo:
            raise ArquivoGrandeDemais
        yield bloco


async def ler_formulario(
    request: Request, limite: int, campo_do_arquivo: str, campos: int
) -> Formulario:
    """Até `campos` campos de texto e um arquivo de até `limite` bytes, opcional.

    Sem arquivo, aceita também `application/x-www-form-urlencoded`. Levanta PedidoSemArquivo
    (corpo que não é formulário) ou ArquivoGrandeDemais.
    """
    tipo = request.headers.get("content-type", "").lower()
    corpo_maximo = limite + _FOLGA_DO_MULTIPART
    corpo = _corpo_limitado(request, corpo_maximo)
    if tipo.startswith("application/x-www-form-urlencoded"):
        parser: FormParser | MultiPartParser = FormParser(request.headers, corpo)
    elif tipo.startswith("multipart/form-data"):
        parser = MultiPartParser(
            request.headers,
            corpo,
            max_files=1,
            max_fields=campos,
            max_part_size=_FOLGA_DO_MULTIPART,
        )
        parser.spool_max_size = corpo_maximo + 1
    else:
        raise PedidoSemArquivo
    try:
        formulario = await parser.parse()
    except (MultiPartException, FormParserError, KeyError):
        raise PedidoSemArquivo from None
    try:
        textos = {k: v for k, v in formulario.multi_items() if isinstance(v, str)}
        enviado = formulario.get(campo_do_arquivo)
        arquivo = await enviado.read() if isinstance(enviado, UploadFile) else None
    finally:
        await formulario.close()
    if arquivo is not None and len(arquivo) > limite:
        raise ArquivoGrandeDemais
    return Formulario(textos, arquivo)


async def ler_arquivo_enviado(request: Request) -> bytes:
    """O currículo. Levanta PedidoSemArquivo ou ArquivoRecusado("tamanho")."""
    try:
        formulario = await ler_formulario(request, TAMANHO_MAXIMO, CAMPO, campos=0)
    except ArquivoGrandeDemais:
        raise ArquivoRecusado("tamanho") from None
    if formulario.arquivo is None:
        raise PedidoSemArquivo
    return formulario.arquivo
