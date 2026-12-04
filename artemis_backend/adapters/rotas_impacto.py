from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.responses import JSONResponse

from artemis_backend.adapters.autenticacao import Usuaria, token_invalido
from artemis_backend.adapters.esquemas_de_erro import erros
from artemis_backend.adapters.esquemas_perfil import (
    DadosDeImpactoSaida,
    ErroDeConsentimento,
    PedidoDadosDeImpacto,
)
from artemis_backend.application.impacto import ServicoDadosDeImpacto
from artemis_backend.domain.impacto import ConsentimentoDesatualizado
from artemis_backend.domain.usuaria import TokenInvalido

roteador = APIRouter(prefix="/v1/dados-de-impacto", tags=["perfil"])


def _servico(request: Request) -> ServicoDadosDeImpacto:
    return request.app.state.impacto


Impacto = Annotated[ServicoDadosDeImpacto, Depends(_servico)]

_DESATUALIZADO = {
    409: {"model": ErroDeConsentimento, "description": "O texto da autorização mudou"}
}


@roteador.get("", response_model=DadosDeImpactoSaida, responses=erros(401, 503))
async def ver(usuaria_id: Usuaria, impacto: Impacto) -> DadosDeImpactoSaida:
    """O que ela compartilhou (ou nada) e o texto vigente da autorização."""
    return DadosDeImpactoSaida.de(await impacto.obter(usuaria_id))


@roteador.put(
    "",
    response_model=DadosDeImpactoSaida,
    responses={**erros(401, 403, 422, 503), **_DESATUALIZADO},
)
async def compartilhar(pedido: PedidoDadosDeImpacto, usuaria_id: Usuaria, impacto: Impacto):
    """Grava com o consentimento; fica fora do perfil e nunca vai aos agents."""
    try:
        dados = await impacto.salvar(
            usuaria_id,
            pedido.faixa_idade,
            pedido.cor_raca,
            pedido.genero,
            pedido.consentimento_versao,
        )
    except ConsentimentoDesatualizado:
        erro = ErroDeConsentimento(
            detail="O texto da autorização mudou. Leia de novo para compartilhar.",
            codigo="consentimento_desatualizado",
        )
        return JSONResponse(erro.model_dump(), status.HTTP_409_CONFLICT)
    except TokenInvalido:
        raise token_invalido() from None
    return DadosDeImpactoSaida.de(dados)


@roteador.delete("", status_code=status.HTTP_204_NO_CONTENT, responses=erros(401, 403, 503))
async def apagar(usuaria_id: Usuaria, impacto: Impacto) -> Response:
    """Apagar é retirar o consentimento."""
    await impacto.apagar(usuaria_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
