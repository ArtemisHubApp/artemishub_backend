"""Currículo no mesmo chat: ligado nas conversas novas, desligável em cada uma."""

import json

import httpx
import pytest

from artemis_backend.adapters.agentes_http import AgentesHttp
from artemis_backend.application.perguntar import RespostaAgentes
from ferramentas.agentes_simulados.pedido import pedido_valido
from ferramentas.agentes_simulados.resposta import responder as responder_simulado
from tests.apoio.contrato import validador
from tests.apoio.valores import BIA

CURRICULO = {
    "texto": "Analista de dados. Contato ana@example.com",
    "origem": "pdf_texto",
    "modelo": "pymupdf",
    "retirar": [],
}
MASCARADO = "Analista de dados. Contato [e-mail]"


async def salvar(cliente, cabecalho):
    assert (
        await cliente.put("/v1/curriculo", headers=cabecalho, json=CURRICULO)
    ).status_code == 200


async def nova(cliente, cabecalho) -> dict:
    return (await cliente.post("/v1/conversas", headers=cabecalho)).json()


async def ligar(cliente, cabecalho, conversa_id, ligado=True):
    return await cliente.patch(
        f"/v1/conversas/{conversa_id}", headers=cabecalho, json={"usa_curriculo": ligado}
    )


async def test_sem_curriculo_a_conversa_nasce_desligada(cliente, ana, agentes, perguntar):
    assert (await perguntar()).status_code == 201

    assert agentes.curriculos == [None]


async def test_conversa_nova_ja_vem_ligada_e_manda_o_texto_mascarado(
    cliente, ana, agentes, perguntar
):
    await salvar(cliente, ana)
    conversa = await nova(cliente, ana)

    assert conversa["usa_curriculo"] is True
    await perguntar(id_=conversa["id"])
    assert agentes.curriculos == [MASCARADO]


async def test_conversa_anterior_continua_sem_ate_ela_ligar(
    cliente, ana, agentes, conversa, perguntar
):
    await salvar(cliente, ana)
    await perguntar()

    r = await ligar(cliente, ana, conversa)
    assert (r.status_code, r.json()["usa_curriculo"]) == (200, True)
    await perguntar()

    assert agentes.curriculos == [None, MASCARADO]


async def test_desligar_para_de_mandar(cliente, ana, agentes, perguntar):
    await salvar(cliente, ana)
    conversa = await nova(cliente, ana)
    r = await ligar(cliente, ana, conversa["id"], False)

    assert r.json()["usa_curriculo"] is False
    assert r.json()["atualizada_em"] == conversa["atualizada_em"]
    await perguntar(id_=conversa["id"])
    assert agentes.curriculos == [None]
    detalhe = (await cliente.get(f"/v1/conversas/{conversa['id']}", headers=ana)).json()
    assert detalhe["usa_curriculo"] is False


async def test_ligar_sem_curriculo_e_409(cliente, ana, conversa):
    r = await ligar(cliente, ana, conversa)

    assert r.status_code == 409
    assert (await ligar(cliente, ana, conversa, False)).status_code == 200


async def test_apagar_o_curriculo_desliga_todas(cliente, ana, agentes, conversa, perguntar):
    await salvar(cliente, ana)
    conversa = await nova(cliente, ana)
    await cliente.delete("/v1/curriculo", headers=ana)

    lista = (await cliente.get("/v1/conversas", headers=ana)).json()["itens"]
    assert [c["usa_curriculo"] for c in lista] == [False, False]
    assert (await perguntar(id_=conversa["id"])).status_code == 201
    assert agentes.curriculos == [None]


async def test_bia_nao_mexe_na_conversa_da_ana_nem_usa_o_curriculo_dela(
    cliente, ana, conversa, entrar_como, agentes, perguntar
):
    await salvar(cliente, ana)
    bia = await entrar_como(BIA)

    assert (await ligar(cliente, bia, conversa, False)).status_code == 404
    da_bia = await nova(cliente, bia)
    assert da_bia["usa_curriculo"] is False
    await perguntar(id_=da_bia["id"], cabecalho=bia)
    assert agentes.curriculos == [None]


@pytest.mark.parametrize("corpo", [{}, {"usa_curriculo": "sim"}, {"usa_curriculo": None}])
async def test_corpo_invalido_e_422(cliente, ana, conversa, corpo):
    r = await cliente.patch(f"/v1/conversas/{conversa}", headers=ana, json=corpo)

    assert r.status_code == 422


@pytest.mark.parametrize("curriculo", [None, MASCARADO])
async def test_pedido_aos_agentes_segue_o_contrato(curriculo):
    pedidos = []
    resposta = {
        "resposta": "oi",
        "aprovada": True,
        "bloqueada": False,
        "fora_de_escopo": False,
        "lembranca": None,
        "trace_id": "t",
        "passos": [],
    }

    def atender(pedido):
        pedidos.append(json.loads(pedido.content))
        return httpx.Response(200, json=resposta)

    cliente = AgentesHttp("http://a.invalid", "t", transporte=httpx.MockTransport(atender))
    obtida = await cliente.responder("Olá?", "s", [], None, curriculo=curriculo)

    assert isinstance(obtida, RespostaAgentes)
    [pedido] = pedidos
    assert validador("pedido").is_valid(pedido) and pedido_valido(pedido)
    if curriculo is None:
        assert "curriculo" not in pedido
    else:
        assert pedido["curriculo"] == {"texto": MASCARADO, "objetivo": None}


@pytest.mark.parametrize(
    "curriculo",
    [{"texto": ""}, {"texto": "a", "objetivo": None, "x": 1}, {"texto": "a" * 30_001}, "texto"],
)
def test_simulador_e_contrato_recusam_curriculo_errado(curriculo):
    pedido = {"pergunta": "p", "sessao": "s", "historico": [], "lembranca": None}
    pedido["curriculo"] = curriculo

    assert not validador("pedido").is_valid(pedido)
    assert not pedido_valido(pedido)


def test_simulador_avisa_que_recebeu_o_curriculo_sem_repetir_o_texto():
    com = responder_simulado("oi", com_curriculo=True)["resposta"]

    assert "currículo" in com and MASCARADO not in com
    assert "currículo" not in responder_simulado("oi")["resposta"]
