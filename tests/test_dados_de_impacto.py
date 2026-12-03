from artemis_backend.adapters import tabelas
from artemis_backend.domain.impacto import TEXTO_DO_CONSENTIMENTO
from tests.apoio.banco import contar
from tests.apoio.valores import BIA

ROTA = "/v1/dados-de-impacto"
PEDIDO = {
    "faixa_idade": "de_25_a_34",
    "cor_raca": "parda",
    "genero": "mulher_cis",
    "consentimento_versao": "2026-12-03",
}


async def test_sem_dados_mostra_o_consentimento(cliente, ana):
    corpo = (await cliente.get(ROTA, headers=ana)).json()
    assert corpo == {
        "compartilhado": False,
        "faixa_idade": None,
        "cor_raca": None,
        "genero": None,
        "consentiu_em": None,
        "consentimento": {"versao": "2026-12-03", "texto": TEXTO_DO_CONSENTIMENTO},
    }


async def test_compartilhar_e_ler(cliente, ana):
    r = await cliente.put(ROTA, headers=ana, json=PEDIDO)
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["compartilhado"] is True and corpo["cor_raca"] == "parda"
    assert corpo["consentiu_em"].endswith("Z")
    assert (await cliente.get(ROTA, headers=ana)).json() == corpo


async def test_tres_nao_informado_vale(cliente, ana):
    corpo = {**PEDIDO, "faixa_idade": "nao_informado", "cor_raca": "nao_informado"}
    corpo["genero"] = "nao_informado"
    assert (await cliente.put(ROTA, headers=ana, json=corpo)).status_code == 200


async def test_tres_nulos_recusado(cliente, ana, sessao):
    corpo = {"consentimento_versao": "2026-12-03"}
    assert (await cliente.put(ROTA, headers=ana, json=corpo)).status_code == 422
    assert await contar(sessao, tabelas.DadosDeImpacto) == 0


async def test_versao_antiga_409(cliente, ana, sessao):
    r = await cliente.put(ROTA, headers=ana, json={**PEDIDO, "consentimento_versao": "2026-01-01"})
    assert r.status_code == 409
    assert r.json()["codigo"] == "consentimento_desatualizado"
    assert await contar(sessao, tabelas.DadosDeImpacto) == 0


async def test_422_nao_repete_o_valor(cliente, ana):
    r = await cliente.put(ROTA, headers=ana, json={**PEDIDO, "cor_raca": "preta "})
    assert r.status_code == 422 and "preta " not in r.text


async def test_recusa_campo_a_mais(cliente, ana):
    r = await cliente.put(ROTA, headers=ana, json={**PEDIDO, "nome": "Ana"})
    assert r.status_code == 422


async def test_apagar_retira(cliente, ana):
    await cliente.put(ROTA, headers=ana, json=PEDIDO)
    assert (await cliente.delete(ROTA, headers=ana)).status_code == 204
    assert (await cliente.get(ROTA, headers=ana)).json()["compartilhado"] is False
    assert (await cliente.delete(ROTA, headers=ana)).status_code == 204


async def test_isolamento_e_cascata(cliente, ana, entrar_como, sessao):
    bia = await entrar_como(BIA)
    await cliente.put(ROTA, headers=ana, json=PEDIDO)
    assert (await cliente.get(ROTA, headers=bia)).json()["compartilhado"] is False
    await cliente.delete(ROTA, headers=bia)
    assert (await cliente.get(ROTA, headers=ana)).json()["compartilhado"] is True
    await cliente.delete("/v1/conta", headers=ana)
    assert await contar(sessao, tabelas.DadosDeImpacto) == 0


async def test_perfil_nunca_traz_impacto(cliente, ana):
    await cliente.put(ROTA, headers=ana, json=PEDIDO)
    perfil = (await cliente.get("/v1/perfil", headers=ana)).text
    assert "parda" not in perfil and "mulher_cis" not in perfil


async def test_sem_sessao_401(cliente):
    for metodo in ("GET", "PUT", "DELETE"):
        assert (await cliente.request(metodo, ROTA, json=PEDIDO)).status_code == 401
