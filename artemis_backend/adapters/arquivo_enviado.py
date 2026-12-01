"""Lê o arquivo de um `multipart/form-data` só em memória.

O `UploadFile` do FastAPI passa para um arquivo temporário em disco acima de 1 MB, e o currículo
não pode ir para o disco. Por isso o corpo é lido aqui, com limite, sem ter para onde transbordar.
"""

from collections.abc import AsyncIterator

from fastapi import Request
from python_multipart.exceptions import FormParserError
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from artemis_backend.domain.curriculo import TAMANHO_MAXIMO, ArquivoRecusado

CAMPO = "arquivo"
_FOLGA_DO_MULTIPART = 64 * 1024  # fronteiras e cabeçalhos das partes
_CORPO_MAXIMO = TAMANHO_MAXIMO + _FOLGA_DO_MULTIPART


class PedidoSemArquivo(ValueError):
    pass


class _SoNaMemoria(MultiPartParser):
    spool_max_size = _CORPO_MAXIMO + 1


async def _corpo_limitado(request: Request) -> AsyncIterator[bytes]:
    lidos = 0
    async for bloco in request.stream():
        lidos += len(bloco)
        if lidos > _CORPO_MAXIMO:
            raise ArquivoRecusado("tamanho")
        yield bloco


async def ler_arquivo_enviado(request: Request) -> bytes:
    """Levanta PedidoSemArquivo ou ArquivoRecusado("tamanho")."""
    if not request.headers.get("content-type", "").lower().startswith("multipart/form-data"):
        raise PedidoSemArquivo
    parser = _SoNaMemoria(request.headers, _corpo_limitado(request), max_files=1, max_fields=0)
    try:
        formulario = await parser.parse()
    except (MultiPartException, FormParserError, KeyError):
        raise PedidoSemArquivo from None
    try:
        arquivo = formulario.get(CAMPO)
        if not isinstance(arquivo, UploadFile):
            raise PedidoSemArquivo
        conteudo = await arquivo.read()
    finally:
        await formulario.close()
    if len(conteudo) > TAMANHO_MAXIMO:
        raise ArquivoRecusado("tamanho")
    return conteudo
