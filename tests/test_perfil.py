import asyncio

import pytest
from sqlalchemy import delete

from artemis_backend.adapters import tabelas
from tests.apoio.banco import contar
from tests.apoio.valores import BIA, TOKEN_INVALIDO

ROTA = "/v1/perfil"
CHEIO = {
    "situacao": ["estudo", "estagio"],
    "formacao": "graduacao_andamento",
    "areas": ["dados_ia"],
    "cargo": " analista  de dados ",
    "experiencia": "menos_de_1",
    "uf": "PE",
    "alvo": "oportunidade",
    "onboarding": "dispensado",
}
VAZIO = {
    "situacao": [],
    "formacao": None,
    "areas": [],
    "cargo": None,
    "experiencia": None,
    "uf": None,
    "alvo": None,
    "onboarding": None,
    "atualizado_em": None,
}


async def test_sem_perfil_responde_vazio(cliente, ana):
    r = await cliente.get(ROTA, headers=ana)
    assert r.status_code == 200
    assert r.json() == VAZIO


async def test_salvar_e_ler(cliente, ana):
    r = await cliente.put(ROTA, headers=ana, json=CHEIO)
    assert r.status_code == 200
    assert r.json()["cargo"] == "analista de dados"
    assert r.json()["atualizado_em"].endswith("Z")
    assert (await cliente.get(ROTA, headers=ana)).json() == r.json()


async def test_put_substitui_tudo_menos_o_onboarding(cliente, ana):
    await cliente.put(ROTA, headers=ana, json=CHEIO)
    r = await cliente.put(ROTA, headers=ana, json={"uf": "SP"})
    assert r.json()["areas"] == [] and r.json()["uf"] == "SP"
    assert r.json()["onboarding"] == "dispensado"


async def test_onboarding_nunca_volta(cliente, ana):
    await cliente.put(ROTA, headers=ana, json={"onboarding": "concluido"})
    r = await cliente.put(ROTA, headers=ana, json={"onboarding": "dispensado"})
    assert r.status_code == 200 and r.json()["onboarding"] == "concluido"


async def test_onboarding_nao_regride_em_corrida(cliente, ana):
    for _ in range(10):
        await asyncio.gather(
            cliente.put(ROTA, headers=ana, json={"onboarding": "concluido"}),
            cliente.put(ROTA, headers=ana, json={"onboarding": "dispensado"}),
        )
    assert (await cliente.get(ROTA, headers=ana)).json()["onboarding"] == "concluido"


@pytest.mark.parametrize(
    "corpo",
    [
        {"areas": ["software", "dados_ia", "ciencias", "engenharias"]},
        {"areas": ["software", "software"]},
        {"situacao": ["estudo", "estudo"]},
        {"uf": "XX"},
        {"formacao": "phd"},
        {"cargo": "x" * 81},
        {"cargo": "a\nb"},
        {"cargo": 12},
        {"onboarding": "iniciado"},
        {"sexo": "f"},
    ],
)
async def test_recusa_fora_do_esquema(cliente, ana, corpo):
    r = await cliente.put(ROTA, headers=ana, json=corpo)
    assert r.status_code == 422
    assert all("input" not in d for d in r.json()["detail"])
    assert "x" * 81 not in r.text and "XX" not in r.text and "phd" not in r.text


async def test_apagar_deixa_concluido(cliente, ana):
    await cliente.put(ROTA, headers=ana, json=CHEIO)
    assert (await cliente.delete(ROTA, headers=ana)).status_code == 204
    corpo = (await cliente.get(ROTA, headers=ana)).json()
    assert {**corpo, "atualizado_em": None} == {**VAZIO, "onboarding": "concluido"}
    assert (await cliente.delete(ROTA, headers=ana)).status_code == 204


async def test_isolamento(cliente, ana, entrar_como):
    bia = await entrar_como(BIA)
    await cliente.put(ROTA, headers=ana, json=CHEIO)
    assert (await cliente.get(ROTA, headers=bia)).json()["uf"] is None
    await cliente.put(ROTA, headers=bia, json={"uf": "AM"})
    await cliente.delete(ROTA, headers=bia)
    assert (await cliente.get(ROTA, headers=ana)).json()["uf"] == "PE"


async def test_excluir_conta_apaga_perfil(cliente, ana, sessao):
    await cliente.put(ROTA, headers=ana, json=CHEIO)
    await cliente.delete("/v1/conta", headers=ana)
    assert await contar(sessao, tabelas.Perfil) == 0


async def test_conta_apagada_no_meio_vira_401(cliente, ana, sessao):
    await sessao.execute(delete(tabelas.Usuaria))
    await sessao.commit()
    for metodo in ("GET", "PUT", "DELETE"):
        r = await cliente.request(metodo, ROTA, headers=ana, json=CHEIO)
        assert (r.status_code, r.json()) == (401, TOKEN_INVALIDO), metodo


async def test_sem_sessao_401(cliente):
    for metodo in ("GET", "PUT", "DELETE"):
        r = await cliente.request(metodo, ROTA, json=CHEIO)
        assert r.status_code == 401, metodo
