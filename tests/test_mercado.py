"""Rotas `GET /v1/mercado/...`: sessão obrigatória, repasse aos agents e nada guardado."""

import pytest

from tests.apoio.mercado import FAIXA, OCUPACOES


async def test_sem_sessao_401(cliente, mercado):
    assert (await cliente.get("/v1/mercado/ocupacoes?termo=analista")).status_code == 401
    assert (await cliente.get("/v1/mercado/faixa?cbo_familia=2124&uf=BA")).status_code == 401
    assert mercado.consultas == []


async def test_ocupacoes(cliente, ana, mercado):
    r = await cliente.get("/v1/mercado/ocupacoes", params={"termo": " analista "}, headers=ana)
    assert r.status_code == 200
    assert r.json() == OCUPACOES
    assert mercado.consultas == [("ocupacoes", "analista")]


async def test_faixa(cliente, ana, mercado):
    r = await cliente.get(
        "/v1/mercado/faixa", params={"cbo_familia": "2124", "uf": "BA"}, headers=ana
    )
    assert r.status_code == 200
    assert r.json()["por_sexo"]["todos"] == FAIXA["por_sexo"]["todos"]
    assert mercado.consultas == [("faixa", "2124", "BA")]


async def test_salario_na_url_nao_vai_aos_agents(cliente, ana, mercado):
    r = await cliente.get(
        "/v1/mercado/faixa",
        params={"cbo_familia": "2124", "uf": "BA", "salario": "3000"},
        headers=ana,
    )
    assert r.status_code == 200
    assert mercado.consultas == [("faixa", "2124", "BA")]


@pytest.mark.parametrize(
    "rota",
    [
        "/v1/mercado/ocupacoes?termo=a",
        "/v1/mercado/ocupacoes",
        "/v1/mercado/faixa?cbo_familia=21&uf=BA",
        "/v1/mercado/faixa?cbo_familia=2124&uf=XX",
        "/v1/mercado/faixa?cbo_familia=2124",
    ],
)
async def test_pedido_invalido_422(cliente, ana, mercado, rota):
    assert (await cliente.get(rota, headers=ana)).status_code == 422
    assert mercado.consultas == []


async def test_agents_fora_do_ar_503(cliente, ana, mercado):
    mercado.falhar = True
    r = await cliente.get("/v1/mercado/faixa?cbo_familia=2124&uf=BA", headers=ana)
    assert r.status_code == 503
    assert r.headers["retry-after"] == "10"
    assert r.json() == {"detail": "Não deu para consultar os salários agora, tente de novo"}
