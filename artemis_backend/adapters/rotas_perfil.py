from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status

from artemis_backend.adapters.autenticacao import Usuaria, token_invalido
from artemis_backend.adapters.esquemas_de_erro import erros
from artemis_backend.adapters.esquemas_perfil import PedidoPerfil, PerfilSaida
from artemis_backend.application.perfis import ServicoPerfis
from artemis_backend.domain.usuaria import TokenInvalido

roteador = APIRouter(prefix="/v1/perfil", tags=["perfil"])


def _servico(request: Request) -> ServicoPerfis:
    return request.app.state.perfis


Perfis = Annotated[ServicoPerfis, Depends(_servico)]


@roteador.get("", response_model=PerfilSaida, responses=erros(401, 503))
async def ver(usuaria_id: Usuaria, perfis: Perfis) -> PerfilSaida:
    """Sem perfil guardado, tudo vazio e `onboarding` nulo: ela ainda não viu o onboarding."""
    return PerfilSaida.de(await perfis.obter(usuaria_id))


@roteador.put("", response_model=PerfilSaida, responses=erros(401, 403, 422, 503))
async def salvar(pedido: PedidoPerfil, usuaria_id: Usuaria, perfis: Perfis) -> PerfilSaida:
    """Substitui as respostas. `onboarding` só avança (nulo, dispensado, concluído)."""
    try:
        return PerfilSaida.de(await perfis.salvar(usuaria_id, pedido.para_dominio()))
    except TokenInvalido:
        raise token_invalido() from None


@roteador.delete("", status_code=status.HTTP_204_NO_CONTENT, responses=erros(401, 403, 503))
async def apagar(usuaria_id: Usuaria, perfis: Perfis) -> Response:
    """Apaga as respostas e marca o onboarding como concluído, para ele não voltar."""
    try:
        await perfis.apagar(usuaria_id)
    except TokenInvalido:
        raise token_invalido() from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)
