from datetime import UTC, datetime

from artemis_backend.adapters.banco import criar_fabrica_de_sessoes
from artemis_backend.adapters.oportunidades_sql import CatalogoSql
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
