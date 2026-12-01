import pytest

from artemis_backend.adapters.tabelas import Curriculo
from tests.apoio.banco import contar
from tests.apoio.valores import BIA

ROTA = "/v1/curriculo"


def pedido(texto="Analista de dados com Python", retirar=(), **mudancas):
    base = {"texto": texto, "origem": "pdf_texto", "modelo": "pymupdf", "retirar": list(retirar)}
    return {**base, **mudancas}


async def test_salvar_mascara_sempre(cliente, ana):
    texto = "ana@example.com (61) 99812-3047 CPF 123.456.789-09 CEP 70040-010"
    r = await cliente.put(ROTA, headers=ana, json=pedido(texto))

    assert r.status_code == 200
    assert r.json()["texto"] == "[e-mail] [telefone] CPF [CPF] CEP [CEP]"
    assert (await cliente.get(ROTA, headers=ana)).json() == r.json()


async def test_salvar_retira_o_que_ela_escolheu(cliente, ana):
    r = await cliente.put(ROTA, headers=ana, json=pedido("Ana Souza\nPython", ["Ana Souza"]))

    assert r.json()["texto"] == "[retirado]\nPython"
    assert r.json()["atualizado_em"].endswith("Z")


async def test_salvar_substitui(cliente, ana, sessao):
    await cliente.put(ROTA, headers=ana, json=pedido("primeiro"))
    await cliente.put(ROTA, headers=ana, json=pedido("segundo", origem="foto"))

    atual = (await cliente.get(ROTA, headers=ana)).json()
    assert (atual["texto"], atual["origem"]) == ("segundo", "foto")
    assert await contar(sessao, Curriculo) == 1


@pytest.mark.parametrize(
    "corpo",
    [
        pedido(""),
        pedido("x" * 30_001),
        pedido("a\x00"),
        pedido(origem="fax"),
        pedido(modelo="m" * 101),
        pedido(retirar=["a"] * 21),
        {"texto": "só o texto"},
    ],
)
async def test_pedido_invalido_e_422_sem_eco(cliente, ana, corpo, sessao):
    r = await cliente.put(ROTA, headers=ana, json=corpo)

    assert r.status_code == 422
    assert all("input" not in erro for erro in r.json()["detail"])
    assert await contar(sessao, Curriculo) == 0


async def test_ver_e_apagar(cliente, ana):
    assert (await cliente.get(ROTA, headers=ana)).status_code == 404
    await cliente.put(ROTA, headers=ana, json=pedido())

    assert (await cliente.get(ROTA, headers=ana)).status_code == 200
    assert (await cliente.delete(ROTA, headers=ana)).status_code == 204
    assert (await cliente.get(ROTA, headers=ana)).status_code == 404
    assert (await cliente.delete(ROTA, headers=ana)).status_code == 404


async def test_bia_nao_ve_nem_apaga_o_da_ana(cliente, ana, entrar_como):
    await cliente.put(ROTA, headers=ana, json=pedido())
    bia = await entrar_como(BIA)

    assert (await cliente.get(ROTA, headers=bia)).status_code == 404
    assert (await cliente.delete(ROTA, headers=bia)).status_code == 404
    assert (await cliente.get(ROTA, headers=ana)).status_code == 200


async def test_excluir_conta_apaga_o_curriculo(cliente, ana, sessao):
    await cliente.put(ROTA, headers=ana, json=pedido())

    assert (await cliente.delete("/v1/conta", headers=ana)).status_code == 204
    assert await contar(sessao, Curriculo) == 0
