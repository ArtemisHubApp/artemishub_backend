import pytest
from sqlalchemy import delete

from artemis_backend.adapters import tabelas
from tests.apoio.banco import contar
from tests.apoio.sessao import ORIGEM_NEGADA, com_origem, em_cookie
from tests.apoio.valores import BIA, TOKEN_INVALIDO

ROTA = "/v1/plano"


def rota(alvo: str, etapa: str) -> str:
    return f"{ROTA}/{alvo}/{etapa}"


async def test_sem_etapas_responde_lista_vazia(cliente, ana):
    r = await cliente.get(ROTA, headers=ana)
    assert (r.status_code, r.json()) == (200, {"etapas": []})


async def test_gravar_e_ler(cliente, ana):
    r = await cliente.put(rota("valor", "faixa"), headers=ana, json={"estado": "em_andamento"})
    assert r.status_code == 200
    assert {k: r.json()[k] for k in ("alvo", "etapa", "estado")} == {
        "alvo": "valor",
        "etapa": "faixa",
        "estado": "em_andamento",
    }
    assert r.json()["atualizado_em"].endswith("Z")
    assert (await cliente.get(ROTA, headers=ana)).json() == {"etapas": [r.json()]}


async def test_gravar_de_novo_substitui_o_estado(cliente, ana):
    await cliente.put(rota("valor", "faixa"), headers=ana, json={"estado": "em_andamento"})
    await cliente.put(rota("valor", "faixa"), headers=ana, json={"estado": "concluida"})
    etapas = (await cliente.get(ROTA, headers=ana)).json()["etapas"]
    assert [(e["etapa"], e["estado"]) for e in etapas] == [("faixa", "concluida")]


async def test_trocar_de_alvo_mantem_o_progresso(cliente, ana):
    await cliente.put(rota("valor", "faixa"), headers=ana, json={"estado": "concluida"})
    await cliente.put(
        rota("oportunidade", "curriculo"), headers=ana, json={"estado": "em_andamento"}
    )
    etapas = (await cliente.get(ROTA, headers=ana)).json()["etapas"]
    assert [(e["alvo"], e["etapa"]) for e in etapas] == [
        ("oportunidade", "curriculo"),
        ("valor", "faixa"),
    ]


async def test_etapas_vem_na_ordem_do_roadmap(cliente, ana):
    for etapa in ("treino", "faixa", "argumentos"):
        await cliente.put(rota("valor", etapa), headers=ana, json={"estado": "concluida"})
    etapas = (await cliente.get(ROTA, headers=ana)).json()["etapas"]
    assert [e["etapa"] for e in etapas] == ["faixa", "argumentos", "treino"]


@pytest.mark.parametrize(
    ("alvo", "etapa", "corpo"),
    [
        pytest.param("valor", "bolsas", {"estado": "concluida"}, id="etapa-de-outro-alvo"),
        pytest.param("x", "faixa", {"estado": "concluida"}, id="alvo-desconhecido"),
        pytest.param("valor", "faixa", {"estado": "feita"}, id="estado-desconhecido"),
        pytest.param("valor", "faixa", {"estado": "concluida", "x": 1}, id="campo-extra"),
        pytest.param("valor", "faixa", {}, id="sem-estado"),
        pytest.param("valor", "faixa", {"estado": 1}, id="estado-nao-texto"),
    ],
)
async def test_pedido_fora_do_esquema_e_422(cliente, ana, sessao, alvo, etapa, corpo):
    r = await cliente.put(rota(alvo, etapa), headers=ana, json=corpo)
    assert r.status_code == 422
    assert all("input" not in d for d in r.json()["detail"])
    assert await contar(sessao, tabelas.EtapaDoAlvo) == 0


async def test_sem_sessao_e_401(cliente):
    assert (await cliente.get(ROTA)).status_code == 401
    r = await cliente.put(rota("valor", "faixa"), json={"estado": "concluida"})
    assert r.status_code == 401


async def test_put_sem_origin_e_403(cliente, ana, sessao):
    cookie = em_cookie(ana)
    r = await cliente.put(
        rota("valor", "faixa"), headers=com_origem(cookie, None), json={"estado": "concluida"}
    )
    assert (r.status_code, r.json()) == (403, ORIGEM_NEGADA)
    assert await contar(sessao, tabelas.EtapaDoAlvo) == 0


async def test_outra_usuaria_nao_ve(cliente, ana, entrar_como):
    bia = await entrar_como(BIA)
    await cliente.put(rota("valor", "faixa"), headers=ana, json={"estado": "concluida"})
    assert (await cliente.get(ROTA, headers=bia)).json() == {"etapas": []}


async def test_apagar_o_perfil_nao_apaga_as_etapas(cliente, ana):
    await cliente.put(rota("valor", "faixa"), headers=ana, json={"estado": "concluida"})
    assert (await cliente.delete("/v1/perfil", headers=ana)).status_code == 204
    assert len((await cliente.get(ROTA, headers=ana)).json()["etapas"]) == 1


async def test_apagar_a_conta_apaga_as_etapas(cliente, ana, sessao):
    await cliente.put(rota("valor", "faixa"), headers=ana, json={"estado": "concluida"})
    await cliente.delete("/v1/conta", headers=ana)
    assert await contar(sessao, tabelas.EtapaDoAlvo) == 0


async def test_usuaria_apagada_no_meio_e_401(cliente, ana, sessao):
    await sessao.execute(delete(tabelas.Usuaria))
    await sessao.commit()
    r = await cliente.put(rota("valor", "faixa"), headers=ana, json={"estado": "concluida"})
    assert (r.status_code, r.json()) == (401, TOKEN_INVALIDO)


async def test_duas_abas_gravando_a_mesma_etapa(cliente, ana):
    import asyncio

    respostas = await asyncio.gather(
        *(
            cliente.put(rota("valor", "faixa"), headers=ana, json={"estado": estado})
            for estado in ("em_andamento", "concluida") * 5
        )
    )
    assert {r.status_code for r in respostas} == {200}
    assert len((await cliente.get(ROTA, headers=ana)).json()["etapas"]) == 1
