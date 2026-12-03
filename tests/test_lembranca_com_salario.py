import logging

import httpx
import pytest
from sqlalchemy import text

from artemis_backend.adapters.agentes_http import AgentesHttp
from artemis_backend.adapters.banco import criar_fabrica_de_sessoes
from artemis_backend.adapters.repositorio_perguntas import RepositorioPerguntasSql
from artemis_backend.application.perguntar import ServicoPerguntas
from tests.apoio.agentes import resposta_dos_agentes
from tests.apoio.banco import linha, mudar
from tests.apoio.conversas import LEMBRANCA
from tests.apoio.valores import ANA

SALARIO = 7777.77
COM_SALARIO = {**LEMBRANCA, "pergunta_pendente": "cargo", "salario_informado": SALARIO}
CORPO_DOS_AGENTES = {
    "resposta": "Olá",
    "aprovada": True,
    "bloqueada": False,
    "fora_de_escopo": False,
    "lembranca": COM_SALARIO,
    "trace_id": "t",
    "passos": [],
}


async def salarios_guardados(sessao) -> int:
    await sessao.rollback()
    consulta = text(
        "SELECT count(*) FROM conversas WHERE lembranca ->> 'salario_informado' IS NOT NULL"
    )
    return await sessao.scalar(consulta)


async def test_lembranca_com_campos_novos_e_guardada_e_reenviada_aos_agents(
    perguntar, sessao, conversa, agentes
):
    agentes.resposta = resposta_dos_agentes(lembranca=COM_SALARIO)
    await perguntar("primeira")
    assert (await linha(sessao, conversa)).lembranca == COM_SALARIO
    await perguntar("segunda")
    assert agentes.chamadas[-1][3] == COM_SALARIO


async def test_lembranca_antiga_sem_campos_novos_e_reenviada_igual(
    perguntar, sessao, conversa, agentes
):
    await mudar(sessao, conversa, lembranca=LEMBRANCA)
    await perguntar()
    assert agentes.chamadas[-1][3] == LEMBRANCA
    assert (await linha(sessao, conversa)).lembranca == LEMBRANCA


async def test_salario_lembrado_some_ao_apagar_a_conversa_e_a_conta(
    cliente, entrar_como, sessao, agentes
):
    ana = await entrar_como(ANA)
    agentes.resposta = resposta_dos_agentes(lembranca=COM_SALARIO)
    for _ in range(2):
        id_ = (await cliente.post("/v1/conversas", headers=ana)).json()["id"]
        await cliente.post(f"/v1/conversas/{id_}/mensagens", json={"pergunta": "p"}, headers=ana)
    assert await salarios_guardados(sessao) == 2

    assert (await cliente.delete(f"/v1/conversas/{id_}", headers=ana)).status_code == 204
    assert await salarios_guardados(sessao) == 1
    assert (await cliente.delete("/v1/conta", headers=ana)).status_code == 204
    assert await salarios_guardados(sessao) == 0


def _com_agentes_http(app, corpo, status=200):
    agentes_http = AgentesHttp(
        "http://agentes.invalid",
        "token",
        transporte=httpx.MockTransport(lambda _: httpx.Response(status, json=corpo)),
    )
    repositorio = RepositorioPerguntasSql(criar_fabrica_de_sessoes(app.state.motor))
    app.state.perguntas = ServicoPerguntas(repositorio, agentes_http, lambda _: "0" * 64)
    return agentes_http


async def test_salario_lembrado_nao_aparece_no_log(app, perguntar, sessao, conversa, caplog):
    caplog.set_level(logging.DEBUG)
    http = _com_agentes_http(app, CORPO_DOS_AGENTES)
    r = await perguntar()
    assert r.status_code == 201
    assert (await linha(sessao, conversa)).lembranca["salario_informado"] == SALARIO
    await perguntar()  # reenvia o salário aos agents
    invalida = {**CORPO_DOS_AGENTES, "lembranca": {**COM_SALARIO, "salario_informado": -SALARIO}}
    http._cliente._transport = httpx.MockTransport(lambda _: httpx.Response(200, json=invalida))
    terceira = await perguntar()
    assert terceira.json()["resposta"]["aprovada"] is False  # resposta fora do contrato
    await http.fechar()
    assert "7777" not in caplog.text


@pytest.mark.parametrize("corpo", [b'{"pergunta": ""}', b'{"texto": "x"}', b'{"pergunta": "x'])
async def test_salario_lembrado_nao_aparece_no_erro_422_nem_500(
    cliente, ana, conversa, sessao, agentes, caplog, corpo
):
    caplog.set_level(logging.DEBUG)
    await mudar(sessao, conversa, lembranca=COM_SALARIO)
    cabecalho = {**ana, "Content-Type": "application/json"}
    r422 = await cliente.post(
        f"/v1/conversas/{conversa}/mensagens", headers=cabecalho, content=corpo
    )
    assert r422.status_code == 422

    agentes.erro = RuntimeError("falha inesperada")
    r500 = await cliente.post(
        f"/v1/conversas/{conversa}/mensagens", headers=ana, json={"pergunta": "p"}
    )
    assert r500.status_code == 500
    assert "7777" not in r422.text + r500.text + caplog.text
