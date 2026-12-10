from datetime import UTC, datetime

import pytest

from artemis_backend.adapters import rotas_oportunidades
from artemis_backend.adapters.banco import criar_fabrica_de_sessoes
from artemis_backend.adapters.oportunidades_sql import CatalogoSql, SnapshotVazio
from artemis_backend.domain.oportunidades import Item


async def test_publicacao_preserva_identidade_e_salvas(app, cliente, ana):
    catalogo = CatalogoSql(criar_fabrica_de_sessoes(app.state.motor))
    item = Item(
        id_externo="1",
        tipo="vaga",
        titulo="Engenheira de software",
        organizacao="Empresa Fictícia",
        url="https://example.com/vaga",
        afirmativa=True,
    )
    agora = datetime(2026, 12, 7, tzinfo=UTC)
    await catalogo.publicar("fixture", "Fonte fictícia", agora, "primeira", [item], set())
    url = "/v1/oportunidades"
    primeira = (await cliente.get(url, headers=ana, params={"afirmativa": "true"})).json()
    (vaga,) = primeira["oportunidades"]
    salva = url + "/" + vaga["id"] + "/salva"
    assert (await cliente.put(salva, headers=ana)).status_code == 204
    atualizado = item.model_copy(update={"titulo": "Engenheira de software II"})
    await catalogo.publicar("fixture", "Fonte fictícia", agora, "segunda", [atualizado], set())
    lista = (await cliente.get(url, headers=ana, params={"salvas": "true"})).json()
    (nova,) = lista["oportunidades"]
    assert nova["id"] == vaga["id"]
    assert nova["vista_pela_primeira_vez_em"] == vaga["vista_pela_primeira_vez_em"]
    assert nova["titulo"] == atualizado.titulo
    await catalogo.publicar("fixture", "Fonte fictícia", agora, "terceira", [], set())
    await catalogo.publicar("fixture", "Fonte fictícia", agora, "terceira", [], set())
    assert (await cliente.get(url, headers=ana)).json()["total"] == 1
    await catalogo.publicar("fixture", "Fonte fictícia", agora, "quarta", [], set())
    assert (await cliente.get(url, headers=ana)).json()["total"] == 0
    await catalogo.publicar("fixture", "Fonte fictícia", agora, "quinta", [item], set())
    assert (await cliente.get(url, headers=ana, params={"salvas": "true"})).json()["total"] == 1


async def test_alias_ativo_preserva_identidade_e_salvas(app, cliente, ana):
    catalogo = CatalogoSql(criar_fabrica_de_sessoes(app.state.motor))
    agora = datetime(2026, 12, 7, tzinfo=UTC)
    oficial = Item(
        id_externo="1",
        tipo="vaga",
        titulo="Engenheira de software",
        organizacao="Empresa Fictícia",
        cidade="São Paulo",
        url="https://example.com/job/1",
    )
    await catalogo.publicar("a", "Fonte A", agora, "1", [oficial], set())
    url = "/v1/oportunidades"
    (item,) = (await cliente.get(url, headers=ana)).json()["oportunidades"]
    salva = f"{url}/{item['id']}/salva"
    assert (await cliente.put(salva, headers=ana)).status_code == 204
    alias = oficial.model_copy(
        update={"url": oficial.url + "?gh_src=fixture", "afirmativa": True, "uf": "SP"}
    )
    duvidosa = oficial.model_copy(update={"id_externo": "2", "url": "https://example.com/job/2"})
    resultado = await catalogo.publicar("b", "Fonte B", agora, "1", [alias, duvidosa], set())
    assert resultado["duplicadas"] == resultado["possiveis_duplicadas"] == 1
    assert (await cliente.get(url, headers=ana)).json()["total"] == 2
    (filtrada,) = (
        await cliente.get(
            url,
            headers=ana,
            params={"afirmativa": True, "uf": "SP"},
        )
    ).json()["oportunidades"]
    assert filtrada["id"] == item["id"] and filtrada["salva"]
    await catalogo.publicar("a", "Fonte A", agora, "2", [], {"1"})
    (atual,) = (await cliente.get(url, headers=ana, params={"salvas": True})).json()[
        "oportunidades"
    ]
    assert atual["id"] == item["id"]
    assert atual["fonte"] == "Fonte B"
    assert atual["vista_pela_primeira_vez_em"] == item["vista_pela_primeira_vez_em"]
    assert (await cliente.delete(salva, headers=ana)).status_code == 204
    assert (await cliente.get(url, headers=ana, params={"salvas": True})).json()["total"] == 0


async def test_teto_e_vazio_inesperado_nao_avancam_ausencias(app, cliente, ana):
    catalogo = CatalogoSql(criar_fabrica_de_sessoes(app.state.motor))
    agora = datetime(2026, 12, 7, tzinfo=UTC)
    item = Item(
        id_externo="1",
        tipo="vaga",
        titulo="Engenheira de software",
        organizacao="Empresa Fictícia",
        url="https://example.com/job/1",
    )
    await catalogo.publicar("a", "Fonte A", agora, "1", [item], set(), lidas=1)
    for snapshot in ("2", "3"):
        with pytest.raises(SnapshotVazio):
            await catalogo.publicar("a", "Fonte A", agora, snapshot, [], set(), lidas=0)
    for snapshot in ("4", "5"):
        await catalogo.publicar("a", "Fonte A", agora, snapshot, [], set(), lidas=1, completa=False)
    assert (await cliente.get("/v1/oportunidades", headers=ana)).json()["total"] == 1


async def test_recentes_ordena_catalogo_antes_de_paginar(app, cliente, ana, monkeypatch):
    monkeypatch.setattr(rotas_oportunidades, "TAMANHO", 2)
    catalogo = CatalogoSql(criar_fabrica_de_sessoes(app.state.motor))
    agora = datetime(2026, 12, 7, tzinfo=UTC)
    datas = (None, "2026-12-03", "2026-12-01", "2026-12-05")
    itens = [
        Item.model_validate(
            dict(
                id_externo=str(i),
                tipo="vaga",
                titulo=f"Engenheira {i}",
                organizacao="Empresa Fictícia",
                url=f"https://example.com/job/{i}",
                publicada_em=data,
            )
        )
        for i, data in enumerate(datas)
    ]
    await catalogo.publicar("a", "Fonte A", agora, "1", itens, set())
    url = "/v1/oportunidades"
    filtros = {"ordem": "recentes"}
    primeira = (await cliente.get(url, headers=ana, params=filtros)).json()
    segunda = (
        await cliente.get(
            url,
            headers=ana,
            params={**filtros, "cursor": primeira["proximo"]},
        )
    ).json()
    assert primeira["total"] == segunda["total"] == 4
    assert segunda["proximo"] is None
    assert [i["publicada_em"] for i in primeira["oportunidades"] + segunda["oportunidades"]] == [
        "2026-12-05",
        "2026-12-03",
        "2026-12-01",
        None,
    ]


async def test_busca_com_byte_nulo_retorna_422(cliente, ana):
    resposta = await cliente.get("/v1/oportunidades?busca=%00", headers=ana)
    assert resposta.status_code == 422
    assert resposta.json()["detail"][0]["loc"][-1] == "busca"


def oportunidade(externo, tipo="vaga", **campos):
    return Item.model_validate(
        {
            "id_externo": externo,
            "tipo": tipo,
            "titulo": "Engenheira",
            "organizacao": "Empresa Fictícia",
            "url": f"https://example.com/{externo}",
            **campos,
        }
    )


async def test_http_filtros_prazo_e_salvas(app, cliente, ana, entrar_como):
    catalogo = CatalogoSql(criar_fabrica_de_sessoes(app.state.motor))
    agora = datetime.now(UTC)
    itens = [
        oportunidade("vaga", titulo="Ciência 50%_!", uf="SP", modelo="remoto", nivel="junior"),
        oportunidade("outra", titulo="Ciência 50ABC", uf="RJ", modelo="presencial", nivel="pleno"),
        oportunidade("curso", "curso", formato="online", gratuito=True),
        oportunidade("evento", "evento", formato="presencial"),
        oportunidade("vencida", inscricoes_ate="2000-01-01"),
    ]
    await catalogo.publicar("a", "Fonte A", agora, "1", itens, set())
    url = "/v1/oportunidades"

    async def listar(headers=ana, **params):
        resposta = await cliente.get(url, headers=headers, params=params)
        assert resposta.status_code == 200, resposta.text
        return resposta.json()["oportunidades"]

    assert len(await listar()) == 4
    (vaga,) = await listar(tipo="vaga", uf="SP", modelo="remoto", nivel="junior")
    assert len(await listar(busca="ciência")) == len(await listar(busca="ciencia")) == 2
    for termo in ("%", "_", "!"):
        assert [v["id"] for v in await listar(busca=termo)] == [vaga["id"]]
    (curso,) = await listar(tipo=["curso", "evento"], formato="online", gratuito=True)
    assert curso["tipo"] == "curso"
    (evento,) = await listar(tipo=["curso", "evento"], formato="presencial", gratuito=False)
    assert evento["tipo"] == "evento"
    salva = f"{url}/{vaga['id']}/salva"
    assert (await cliente.put(salva, headers=ana)).status_code == 204
    assert vaga["id"] not in {v["id"] for v in await listar(salvas=False)}
    bia = await entrar_como("bia@example.com")
    assert await listar(headers=bia, salvas=True) == []
    assert (await cliente.delete(salva, headers=bia)).status_code == 204
    assert len(await listar(salvas=True)) == 1
    assert (
        await cliente.put(
            f"{url}/00000000-0000-0000-0000-000000000000/salva",
            headers=ana,
        )
    ).status_code == 404
    await catalogo.publicar("a", "Fonte A", agora, "2", itens[1:], {"vaga"})
    assert (await cliente.put(salva, headers=ana)).status_code == 404
    for _ in range(2):
        assert (await cliente.delete(salva, headers=ana)).status_code == 204
    await catalogo.publicar("a", "Fonte A", agora, "3", itens, set())
    assert await listar(salvas=True) == []


async def test_importador_academia_rejeita_vaga(app, tmp_path, monkeypatch, capsys):
    import json

    from artemis_backend.adapters.coletar_oportunidades import executar

    monkeypatch.setenv("DATABASE_URL", app.state.motor.url.render_as_string(hide_password=False))
    config = tmp_path / "fontes.json"
    config.write_text("[]", encoding="utf-8")
    academia = tmp_path / "academia.json"
    academia.write_text(f"[{oportunidade('vaga').model_dump_json()}]", encoding="utf-8")
    assert await executar("teste", config, None, academia) == 1
    relatorio = json.loads(capsys.readouterr().out.split("RELATORIO_OPORTUNIDADES ", 1)[1])
    assert relatorio["academia-curada"] == {"estado": "falha", "erro": "ValueError"}
