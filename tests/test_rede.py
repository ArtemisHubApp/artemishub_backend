import uuid

import pytest
from sqlalchemy import delete

from artemis_backend.adapters import tabelas
from tests.apoio.banco import contar
from tests.apoio.sessao import com_origem, em_cookie
from tests.apoio.valores import BIA, TOKEN_INVALIDO

ROTA = "/v1/rede/publicacoes"
CHAVES = {
    "id",
    "autora",
    "tema",
    "texto",
    "imagem",
    "criada_em",
    "curtidas",
    "curtida",
    "salva",
    "comentarios",
    "minha",
}


@pytest.fixture
async def bia(entrar_como):
    return await entrar_como(BIA)


async def publicar(cliente, quem, texto="Consegui a vaga!", tema="carreira", **extra):
    r = await cliente.post(ROTA, headers=quem, data={"texto": texto, "tema": tema, **extra})
    assert r.status_code == 201, r.text
    return r.json()


async def feed(cliente, quem, **params):
    r = await cliente.get(ROTA, headers=quem, params=params)
    assert r.status_code == 200, r.text
    return r.json()


async def test_feed_vazio(cliente, ana):
    assert await feed(cliente, ana) == {"publicacoes": [], "proximo": None}


async def test_publicar_e_ler(cliente, ana):
    criada = await publicar(cliente, ana, texto="  Dica de entrevista:\nestude o case  ")
    assert set(criada) == CHAVES
    assert criada["texto"] == "Dica de entrevista:\nestude o case"
    assert criada["autora"] == {"apelido": "Ana Souza", "area": None}
    assert criada["imagem"] is None
    assert (criada["curtidas"], criada["curtida"], criada["salva"]) == (0, False, False)
    assert (criada["comentarios"], criada["minha"]) == (0, True)
    assert criada["criada_em"].endswith("Z")
    assert (await feed(cliente, ana))["publicacoes"] == [criada]


async def test_autora_traz_so_apelido_e_area(cliente, ana, bia):
    perfil = {"areas": ["dados_ia"], "cargo": "Analista", "uf": "BA"}
    assert (await cliente.put("/v1/perfil", headers=ana, json=perfil)).status_code == 200
    await publicar(cliente, ana)
    autora = (await feed(cliente, bia))["publicacoes"][0]["autora"]
    assert autora == {"apelido": "Ana Souza", "area": "Dados e IA"}


async def test_mais_recente_primeiro_e_paginas_de_20(cliente, ana):
    for i in range(21):
        await publicar(cliente, ana, texto=f"publicação {i}")
    primeira = await feed(cliente, ana)
    assert len(primeira["publicacoes"]) == 20
    assert primeira["publicacoes"][0]["texto"] == "publicação 20"
    segunda = await feed(cliente, ana, cursor=primeira["proximo"])
    assert [p["texto"] for p in segunda["publicacoes"]] == ["publicação 0"]
    assert segunda["proximo"] is None


async def test_cursor_estragado_e_422(cliente, ana):
    r = await cliente.get(ROTA, headers=ana, params={"cursor": "x" * 48})
    assert r.status_code == 422


async def test_filtro_por_tema(cliente, ana):
    await publicar(cliente, ana, tema="carreira")
    await publicar(cliente, ana, tema="trocas", texto="troca")
    so_trocas = await feed(cliente, ana, tema="trocas")
    assert [p["texto"] for p in so_trocas["publicacoes"]] == ["troca"]


async def test_salvas_so_de_quem_pede(cliente, ana, bia):
    primeira = await publicar(cliente, ana)
    await publicar(cliente, ana, texto="outra")
    r = await cliente.put(f"{ROTA}/{primeira['id']}/salva", headers=bia)
    assert r.status_code == 200 and r.json() == {"salva": True}
    assert [p["id"] for p in (await feed(cliente, bia, salvas="true"))["publicacoes"]] == [
        primeira["id"]
    ]
    assert (await feed(cliente, ana, salvas="true"))["publicacoes"] == []
    r = await cliente.delete(f"{ROTA}/{primeira['id']}/salva", headers=bia)
    assert r.json() == {"salva": False}
    assert (await feed(cliente, bia, salvas="true"))["publicacoes"] == []


async def test_busca_no_texto_sem_diferenciar_maiusculas(cliente, ana):
    await publicar(cliente, ana, texto="Dica de Negociação salarial")
    await publicar(cliente, ana, texto="sobre estágio")
    achadas = await feed(cliente, ana, busca="  negociação ")
    assert [p["texto"] for p in achadas["publicacoes"]] == ["Dica de Negociação salarial"]


async def test_busca_ignora_acento_nos_dois_lados(cliente, ana):
    await publicar(cliente, ana, texto="Quanto pedir de SALÁRIO na proposta?")
    await publicar(cliente, ana, texto="Dicas de estagio em dados")
    await publicar(cliente, ana, texto="outra coisa")
    achou = await feed(cliente, ana, busca="salario")
    assert [p["texto"] for p in achou["publicacoes"]] == ["Quanto pedir de SALÁRIO na proposta?"]
    assert len((await feed(cliente, ana, busca="SALÁRIO"))["publicacoes"]) == 1
    assert len((await feed(cliente, ana, busca="estágio"))["publicacoes"]) == 1


async def test_busca_combina_com_tema_e_com_salvas(cliente, ana, bia):
    await publicar(cliente, ana, tema="carreira", texto="estágio em dados")
    trocas = await publicar(cliente, ana, tema="trocas", texto="estágio em software")
    await cliente.put(f"{ROTA}/{trocas['id']}/salva", headers=bia)
    so_trocas = await feed(cliente, ana, tema="trocas", busca="estágio")
    assert [p["texto"] for p in so_trocas["publicacoes"]] == ["estágio em software"]
    salvas = await feed(cliente, bia, salvas="true", busca="estágio")
    assert [p["id"] for p in salvas["publicacoes"]] == [trocas["id"]]


async def test_busca_trata_curinga_como_letra(cliente, ana):
    await publicar(cliente, ana, texto="100% remoto")
    await publicar(cliente, ana, texto="vaga_de_dados")
    await publicar(cliente, ana, texto="outra coisa")
    assert [p["texto"] for p in (await feed(cliente, ana, busca="%"))["publicacoes"]] == [
        "100% remoto"
    ]
    assert [p["texto"] for p in (await feed(cliente, ana, busca="_"))["publicacoes"]] == [
        "vaga_de_dados"
    ]


async def test_busca_com_caractere_de_controle_e_422_e_nao_500(cliente, ana):
    r = await cliente.get(ROTA, headers=ana, params={"busca": "dados\x00"})
    assert r.status_code == 422


async def test_busca_vazia_traz_tudo_e_longa_demais_e_422(cliente, ana):
    await publicar(cliente, ana)
    assert len((await feed(cliente, ana, busca="   "))["publicacoes"]) == 1
    r = await cliente.get(ROTA, headers=ana, params={"busca": "a" * 101})
    assert r.status_code == 422


async def test_tema_com_salvas_e_422(cliente, ana):
    r = await cliente.get(ROTA, headers=ana, params={"tema": "trocas", "salvas": "true"})
    assert r.status_code == 422


@pytest.mark.parametrize(
    "dados",
    [
        {"texto": "", "tema": "carreira"},
        {"texto": "a" * 1001, "tema": "carreira"},
        {"texto": "oi", "tema": "vagas"},
        {"texto": "oi"},
        {"tema": "carreira"},
    ],
)
async def test_publicacao_invalida_e_422(cliente, ana, sessao, dados):
    r = await cliente.post(ROTA, headers=ana, data=dados)
    assert r.status_code == 422
    assert await contar(sessao, tabelas.Publicacao) == 0


async def test_corpo_que_nao_e_formulario_e_422(cliente, ana):
    r = await cliente.post(ROTA, headers=ana, json={"texto": "oi", "tema": "carreira"})
    assert r.status_code == 422


async def test_curtida_depende_de_quem_pede(cliente, ana, bia):
    criada = await publicar(cliente, ana)
    r = await cliente.put(f"{ROTA}/{criada['id']}/curtida", headers=ana)
    assert r.status_code == 200 and r.json() == {"curtidas": 1, "curtida": True}
    da_bia = (await feed(cliente, bia))["publicacoes"][0]
    assert (da_bia["curtidas"], da_bia["curtida"], da_bia["minha"]) == (1, False, False)


async def test_curtir_duas_vezes_conta_uma_e_descurtir(cliente, ana):
    criada = await publicar(cliente, ana)
    await cliente.put(f"{ROTA}/{criada['id']}/curtida", headers=ana)
    r = await cliente.put(f"{ROTA}/{criada['id']}/curtida", headers=ana)
    assert r.json() == {"curtidas": 1, "curtida": True}
    r = await cliente.delete(f"{ROTA}/{criada['id']}/curtida", headers=ana)
    assert r.json() == {"curtidas": 0, "curtida": False}


async def test_curtir_ou_salvar_o_que_nao_existe_e_404(cliente, ana):
    for metodo in ("PUT", "DELETE"):
        for marca in ("curtida", "salva"):
            r = await cliente.request(metodo, f"{ROTA}/{uuid.uuid4()}/{marca}", headers=ana)
            assert r.status_code == 404


async def test_comentar_listar_e_excluir(cliente, ana, bia):
    criada = await publicar(cliente, ana)
    url = f"{ROTA}/{criada['id']}/comentarios"
    r = await cliente.post(url, headers=bia, json={"texto": "  Parabéns! "})
    assert r.status_code == 201
    comentario = r.json()
    assert set(comentario) == {"id", "autora", "texto", "criado_em", "meu"}
    assert (comentario["texto"], comentario["meu"]) == ("Parabéns!", True)
    await cliente.post(url, headers=ana, json={"texto": "Obrigada"})
    lista = (await cliente.get(url, headers=ana)).json()["comentarios"]
    assert [c["texto"] for c in lista] == ["Parabéns!", "Obrigada"]
    assert [c["meu"] for c in lista] == [False, True]
    assert (await feed(cliente, ana))["publicacoes"][0]["comentarios"] == 2

    r = await cliente.delete(f"/v1/rede/comentarios/{comentario['id']}", headers=ana)
    assert r.status_code == 404
    r = await cliente.delete(f"/v1/rede/comentarios/{comentario['id']}", headers=bia)
    assert r.status_code == 204
    assert [c["texto"] for c in (await cliente.get(url, headers=ana)).json()["comentarios"]] == [
        "Obrigada"
    ]


async def test_publicacao_cheia_recusa_comentario_com_422(cliente, ana, monkeypatch):
    monkeypatch.setattr("artemis_backend.application.rede.MAXIMO_DE_COMENTARIOS", 2)
    criada = await publicar(cliente, ana)
    url = f"{ROTA}/{criada['id']}/comentarios"
    for texto in ("um", "dois"):
        assert (await cliente.post(url, headers=ana, json={"texto": texto})).status_code == 201
    r = await cliente.post(url, headers=ana, json={"texto": "três"})
    assert r.status_code == 422
    assert r.json()["detail"][0]["type"] == "limite_de_comentarios"
    assert len((await cliente.get(url, headers=ana)).json()["comentarios"]) == 2


@pytest.mark.parametrize("corpo", [{"texto": ""}, {"texto": "a" * 501}, {"texto": "oi", "x": 1}])
async def test_comentario_invalido_e_422(cliente, ana, corpo):
    criada = await publicar(cliente, ana)
    r = await cliente.post(f"{ROTA}/{criada['id']}/comentarios", headers=ana, json=corpo)
    assert r.status_code == 422


async def test_comentar_em_publicacao_que_nao_existe_e_404(cliente, ana):
    url = f"{ROTA}/{uuid.uuid4()}/comentarios"
    assert (await cliente.post(url, headers=ana, json={"texto": "oi"})).status_code == 404
    assert (await cliente.get(url, headers=ana)).status_code == 404


async def test_bia_nao_exclui_a_publicacao_da_ana(cliente, ana, bia):
    criada = await publicar(cliente, ana)
    r = await cliente.delete(f"{ROTA}/{criada['id']}", headers=bia)
    assert r.status_code == 404
    assert len((await feed(cliente, ana))["publicacoes"]) == 1


async def test_excluir_leva_comentarios_curtidas_e_salvas(cliente, ana, bia, sessao):
    criada = await publicar(cliente, ana)
    await cliente.post(f"{ROTA}/{criada['id']}/comentarios", headers=bia, json={"texto": "oi"})
    await cliente.put(f"{ROTA}/{criada['id']}/curtida", headers=bia)
    await cliente.put(f"{ROTA}/{criada['id']}/salva", headers=bia)
    r = await cliente.delete(f"{ROTA}/{criada['id']}", headers=ana)
    assert r.status_code == 204
    for tabela in (
        tabelas.Publicacao,
        tabelas.ComentarioDaRede,
        tabelas.CurtidaDaRede,
        tabelas.SalvaDaRede,
    ):
        assert await contar(sessao, tabela) == 0
    assert (await cliente.delete(f"{ROTA}/{criada['id']}", headers=ana)).status_code == 404


async def test_texto_com_html_volta_igual(cliente, ana):
    texto = "<script>alert(1)</script><img src=x onerror=alert(1)>"
    assert (await publicar(cliente, ana, texto=texto))["texto"] == texto


async def test_sem_sessao_e_401(cliente):
    assert (await cliente.get(ROTA)).status_code == 401
    r = await cliente.post(ROTA, data={"texto": "oi", "tema": "carreira"})
    assert r.status_code == 401


async def test_escrita_com_cookie_sem_origin_e_403(cliente, ana, sessao):
    cookie = com_origem(em_cookie(ana), None)
    r = await cliente.post(ROTA, headers=cookie, data={"texto": "oi", "tema": "carreira"})
    assert r.status_code == 403
    assert await contar(sessao, tabelas.Publicacao) == 0


async def test_usuaria_apagada_no_meio_e_401(cliente, ana, sessao):
    await sessao.execute(delete(tabelas.Usuaria))
    await sessao.commit()
    r = await cliente.post(ROTA, headers=ana, data={"texto": "oi", "tema": "carreira"})
    assert r.status_code == 401
    assert r.json() == TOKEN_INVALIDO


async def test_respostas_nao_vao_para_o_cache(cliente, ana):
    r = await cliente.get(ROTA, headers=ana)
    assert r.headers["cache-control"] == "no-store"
