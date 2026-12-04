from typing import Annotated

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse

from artemis_backend.adapters.autenticacao import Usuaria
from artemis_backend.adapters.esquemas_de_erro import Erro, erros
from artemis_backend.adapters.esquemas_mercado import UF, FaixaSaida, OcupacoesSaida
from artemis_backend.application.portas import Mercado, MercadoIndisponivel

roteador = APIRouter(prefix="/v1/mercado", tags=["mercado"])

_INDISPONIVEL = {503: {"model": Erro, "description": "Consulta salarial indisponível"}}
_RESPOSTAS = {**erros(401, 422), **_INDISPONIVEL}


def _indisponivel() -> JSONResponse:
    return JSONResponse(
        {"detail": "Não deu para consultar os salários agora, tente de novo"},
        503,
        headers={"Retry-After": "10"},
    )


def _mercado(request: Request) -> Mercado:
    return request.app.state.mercado


@roteador.get("/ocupacoes", response_model=OcupacoesSaida, responses=_RESPOSTAS)
async def ocupacoes(
    request: Request,
    _: Usuaria,
    termo: Annotated[str, Query(min_length=2, max_length=60)],
):
    """Até 5 ocupações da CBO parecidas com o termo, com a família usada na faixa."""
    try:
        return await _mercado(request).ocupacoes(termo.strip())
    except MercadoIndisponivel:
        return _indisponivel()


@roteador.get("/faixa", response_model=FaixaSaida, responses=_RESPOSTAS)
async def faixa(
    request: Request,
    _: Usuaria,
    cbo_familia: Annotated[str, Query(pattern=r"^[0-9]{4}$")],
    uf: UF,
):
    """P25, mediana e P75 da RAIS por sexo. O salário dela não vem: a comparação é no app."""
    try:
        return await _mercado(request).faixa(cbo_familia, uf)
    except MercadoIndisponivel:
        return _indisponivel()
