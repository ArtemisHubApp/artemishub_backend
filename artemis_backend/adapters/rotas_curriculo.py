from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from artemis_backend.adapters.arquivo_enviado import (
    CAMPO,
    PedidoSemArquivo,
    ler_arquivo_enviado,
)
from artemis_backend.adapters.autenticacao import Usuaria
from artemis_backend.adapters.esquemas_curriculo import (
    CurriculoSaida,
    LeituraSaida,
    PedidoCurriculo,
)
from artemis_backend.adapters.esquemas_de_erro import Erro, erros
from artemis_backend.application.curriculos import ServicoCurriculos
from artemis_backend.application.portas import LeitorIndisponivel
from artemis_backend.domain.curriculo import (
    ArquivoRecusado,
    CurriculoInexistente,
    TextoInvalido,
)

roteador = APIRouter(prefix="/v1/curriculo", tags=["curriculo"])


def _servico(request: Request) -> ServicoCurriculos:
    return request.app.state.curriculos


Curriculos = Annotated[ServicoCurriculos, Depends(_servico)]

_NAO_ENCONTRADO = {404: {"model": Erro, "description": "Currículo não encontrado"}}
_RECUSAS = {
    413: {"model": Erro, "description": "Arquivo maior que 10 MB"},
    415: {"model": Erro, "description": "Tipo não aceito (PDF, JPEG ou PNG) ou arquivo ilegível"},
    503: {"model": Erro, "description": "Leitor de currículo ou banco indisponível"},
}
# O corpo é lido à mão (ver arquivo_enviado), então o OpenAPI é descrito aqui.
_CORPO_COM_ARQUIVO = {
    "requestBody": {
        "required": True,
        "content": {
            "multipart/form-data": {
                "schema": {
                    "type": "object",
                    "required": [CAMPO],
                    "properties": {CAMPO: {"type": "string", "format": "binary"}},
                }
            }
        },
    }
}


def _invalido(campo: str, mensagem: str) -> RequestValidationError:
    return RequestValidationError([{"loc": ("body", campo), "msg": mensagem, "type": "invalido"}])


def _nao_encontrado() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "Currículo não encontrado")


@roteador.post(
    "/leitura",
    response_model=LeituraSaida,
    responses={**erros(401, 403, 422), **_RECUSAS},
    openapi_extra=_CORPO_COM_ARQUIVO,
)
async def ler(request: Request, _: Usuaria, curriculos: Curriculos):
    """Lê o arquivo e devolve o texto para conferir. Nada é gravado."""
    try:
        return LeituraSaida.de(await curriculos.ler(await ler_arquivo_enviado(request)))
    except PedidoSemArquivo:
        raise _invalido(CAMPO, "envie um arquivo no campo 'arquivo'") from None
    except ArquivoRecusado as erro:
        if erro.motivo == "tamanho":
            raise HTTPException(413, "Arquivo maior que 10 MB") from None
        raise HTTPException(415, "Envie um PDF, JPEG ou PNG que possa ser lido") from None
    except LeitorIndisponivel:
        return JSONResponse(
            {"detail": "Não deu para ler o arquivo agora, tente de novo"},
            503,
            headers={"Retry-After": "10"},
        )


@roteador.put("", responses=erros(401, 403, 422, 503))
async def salvar(
    pedido: PedidoCurriculo, usuaria_id: Usuaria, curriculos: Curriculos
) -> CurriculoSaida:
    """Guarda o texto conferido, sempre mascarado; substitui o anterior."""
    try:
        curriculo = await curriculos.salvar(
            usuaria_id, pedido.texto, pedido.origem, pedido.modelo, pedido.retirar
        )
    except TextoInvalido as erro:
        raise _invalido("texto", str(erro)) from None
    return CurriculoSaida.de(curriculo)


@roteador.get("", responses={**erros(401, 503), **_NAO_ENCONTRADO})
async def ver(usuaria_id: Usuaria, curriculos: Curriculos) -> CurriculoSaida:
    try:
        return CurriculoSaida.de(await curriculos.obter(usuaria_id))
    except CurriculoInexistente:
        raise _nao_encontrado() from None


@roteador.delete(
    "",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={**erros(401, 403, 503), **_NAO_ENCONTRADO},
)
async def apagar(usuaria_id: Usuaria, curriculos: Curriculos) -> Response:
    try:
        await curriculos.apagar(usuaria_id)
    except CurriculoInexistente:
        raise _nao_encontrado() from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)
