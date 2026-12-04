from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.exceptions import RequestValidationError

from artemis_backend.adapters.autenticacao import Usuaria, token_invalido
from artemis_backend.adapters.esquemas_de_erro import erros
from artemis_backend.adapters.esquemas_plano import (
    Alvo,
    Etapa,
    EtapaSaida,
    PedidoEtapa,
    PlanoSaida,
)
from artemis_backend.application.planos import ServicoPlanos
from artemis_backend.domain.plano import EtapaInvalida
from artemis_backend.domain.usuaria import TokenInvalido

roteador = APIRouter(prefix="/v1/plano", tags=["plano"])


def _servico(request: Request) -> ServicoPlanos:
    return request.app.state.planos


Planos = Annotated[ServicoPlanos, Depends(_servico)]


@roteador.get("", response_model=PlanoSaida, responses=erros(401, 503))
async def ver(usuaria_id: Usuaria, planos: Planos) -> PlanoSaida:
    """Só as etapas com estado guardado; etapa ausente vale `nao_iniciada`."""
    return PlanoSaida(etapas=[EtapaSaida.de(e) for e in await planos.obter(usuaria_id)])


@roteador.put("/{alvo}/{etapa}", response_model=EtapaSaida, responses=erros(401, 403, 422, 503))
async def mudar(
    alvo: Alvo, etapa: Etapa, pedido: PedidoEtapa, usuaria_id: Usuaria, planos: Planos
) -> EtapaSaida:
    """Grava o estado de uma etapa; a etapa tem de ser do alvo (senão 422)."""
    try:
        return EtapaSaida.de(await planos.mudar(usuaria_id, alvo, etapa, pedido.estado))
    except EtapaInvalida:
        erro = {"loc": ("path", "etapa"), "msg": "Etapa de outro alvo", "type": "etapa_invalida"}
        raise RequestValidationError([erro]) from None
    except TokenInvalido:
        raise token_invalido() from None
