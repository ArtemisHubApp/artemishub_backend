import json
import logging

import httpx
import pytest
import pytest_asyncio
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


class _Agentes:
    """Agentes de mentira atrás do `AgentesHttp` de verdade: guarda os pedidos e serve os corpos."""

    def __init__(self, app, *corpos) -> None:
        self.pedidos: list[dict] = []
        self._corpos = list(corpos)
        self.http = AgentesHttp(
            "http://agentes.invalid", "token", transporte=httpx.MockTransport(self._atender)
        )
        repositorio = RepositorioPerguntasSql(criar_fabrica_de_sessoes(app.state.motor))
        app.state.perguntas = ServicoPerguntas(repositorio, self.http, lambda _: "0" * 64)

    def _atender(self, pedido: httpx.Request) -> httpx.Response:
        self.pedidos.append(json.loads(pedido.content))
        return httpx.Response(200, json=self._corpos.pop(0))

    @property
    def lembrancas_enviadas(self) -> list:
        return [p["lembranca"] for p in self.pedidos]


def com_lembranca(lembranca) -> dict:
    return {**CORPO_DOS_AGENTES, "lembranca": lembranca}


@pytest_asyncio.fixture
async def fechar_agentes():
    abertos: list[_Agentes] = []
    yield abertos
    for agentes in abertos:
        await agentes.http.fechar()


async def test_lembranca_com_campos_novos_passa_pelo_adaptador_e_volta_aos_agents(
    app, perguntar, sessao, conversa, fechar_agentes
):
    agentes = _Agentes(app, com_lembranca(COM_SALARIO), com_lembranca(COM_SALARIO))
    fechar_agentes.append(agentes)
    await perguntar("primeira")
    assert (await linha(sessao, conversa)).lembranca == COM_SALARIO
    await perguntar("segunda")
    assert agentes.lembrancas_enviadas == [None, COM_SALARIO]


async def test_lembranca_antiga_sem_campos_novos_fica_sem_eles_e_e_reenviada_igual(
    app, perguntar, sessao, conversa, fechar_agentes
):
    agentes = _Agentes(app, com_lembranca(LEMBRANCA), com_lembranca(LEMBRANCA))
    fechar_agentes.append(agentes)
    await perguntar("primeira")
    assert (await linha(sessao, conversa)).lembranca == LEMBRANCA
    await perguntar("segunda")
    assert agentes.lembrancas_enviadas[1] == LEMBRANCA
    assert not {"pergunta_pendente", "salario_informado"} & set(agentes.lembrancas_enviadas[1])


async def test_lembranca_sem_os_campos_substitui_a_guardada_e_apaga_o_salario(
    app, perguntar, sessao, conversa, fechar_agentes
):
    agentes = _Agentes(
        app, com_lembranca(COM_SALARIO), com_lembranca(LEMBRANCA), com_lembranca(LEMBRANCA)
    )
    fechar_agentes.append(agentes)
    await perguntar("primeira")
    await perguntar("segunda")
    assert (await linha(sessao, conversa)).lembranca == LEMBRANCA
    await perguntar("terceira")
    assert agentes.lembrancas_enviadas == [None, COM_SALARIO, LEMBRANCA]
    assert await salarios_guardados(sessao) == 0


async def test_nulo_explicito_nos_campos_novos_e_guardado_como_nulo(
    app, perguntar, sessao, conversa, fechar_agentes
):
    nulos = {**LEMBRANCA, "pergunta_pendente": None, "salario_informado": None}
    agentes = _Agentes(app, com_lembranca(nulos), com_lembranca(nulos))
    fechar_agentes.append(agentes)
    await perguntar("primeira")
    assert (await linha(sessao, conversa)).lembranca == nulos
    await perguntar("segunda")
    assert agentes.lembrancas_enviadas[1] == nulos


async def test_salario_lembrado_nao_aparece_no_log(
    app, perguntar, sessao, conversa, caplog, fechar_agentes
):
    caplog.set_level(logging.DEBUG)
    ok = com_lembranca(COM_SALARIO)
    invalida = com_lembranca({**COM_SALARIO, "salario_informado": -SALARIO})
    agentes = _Agentes(app, ok, ok, invalida)
    fechar_agentes.append(agentes)
    assert (await perguntar()).status_code == 201
    assert (await linha(sessao, conversa)).lembranca["salario_informado"] == SALARIO
    await perguntar()  # reenvia o salário aos agents
    terceira = await perguntar()
    assert terceira.json()["resposta"]["aprovada"] is False  # resposta fora do contrato
    assert "Agentes indisponíveis" in caplog.text  # prova que o log está sendo capturado
    assert "7777" not in caplog.text


@pytest.mark.parametrize("corpo", [b'{"pergunta": ""}', b'{"texto": "x"}', b'{"pergunta": "x'])
async def test_422_e_500_nao_ecoam_o_salario_guardado(
    cliente, ana, conversa, sessao, agentes, caplog, corpo
):
    # Só guarda contra eco do jsonb guardado: o salário não está no pedido nem na exceção.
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


# #53: o perfil do modelo salarial segue a mesma regra do salário
COM_PERFIL = {
    **COM_SALARIO,
    "cbo": "212405",
    "horas_semanais": 30,
    "experiencia_anos": 1,
    "escolaridade": "superior_completo",
}


async def test_perfil_na_lembranca_e_guardado_e_volta_aos_agents(
    app, perguntar, sessao, conversa, fechar_agentes
):
    agentes = _Agentes(app, com_lembranca(COM_PERFIL), com_lembranca(COM_PERFIL))
    fechar_agentes.append(agentes)
    await perguntar("primeira")
    assert (await linha(sessao, conversa)).lembranca == COM_PERFIL
    await perguntar("segunda")
    assert agentes.lembrancas_enviadas == [None, COM_PERFIL]


async def test_perfil_lembrado_nao_aparece_no_log(
    app, perguntar, sessao, conversa, caplog, fechar_agentes
):
    caplog.set_level(logging.DEBUG)
    invalida = com_lembranca({**COM_PERFIL, "escolaridade": "pos_doc_superior_completo"})
    agentes = _Agentes(app, com_lembranca(COM_PERFIL), invalida)
    fechar_agentes.append(agentes)
    await perguntar()
    assert (await perguntar()).json()["resposta"]["aprovada"] is False  # fora do contrato
    assert "Agentes indisponíveis" in caplog.text
    assert "superior_completo" not in caplog.text and "212405" not in caplog.text
