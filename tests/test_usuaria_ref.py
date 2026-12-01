"""Pseudônimo da usuária para o rastreio: estável, sem expor id nem e-mail."""

import json
import re
import uuid

import httpx
import pytest

from artemis_backend.adapters.agentes_http import AgentesHttp
from artemis_backend.application.portas import AgentesIndisponiveis
from artemis_backend.domain.rastreio import referencia_para_rastreio
from tests.apoio.banco import linha
from tests.apoio.contrato import validador
from tests.apoio.valores import ANA, SEGREDO_DE_TESTE

ID = uuid.UUID("11111111-1111-4111-8111-111111111111")
OUTRO_ID = uuid.UUID("22222222-2222-4222-8222-222222222222")


def test_referencia_e_estavel_e_em_hexadecimal():
    ref = referencia_para_rastreio(ID, SEGREDO_DE_TESTE)
    assert ref == referencia_para_rastreio(ID, SEGREDO_DE_TESTE)
    assert re.fullmatch(r"[0-9a-f]{64}", ref)
    assert ID.hex not in ref


def test_referencia_muda_com_a_usuaria_e_com_o_segredo():
    ref = referencia_para_rastreio(ID, SEGREDO_DE_TESTE)
    assert ref != referencia_para_rastreio(OUTRO_ID, SEGREDO_DE_TESTE)
    assert ref != referencia_para_rastreio(ID, SEGREDO_DE_TESTE + "x")


async def test_pedido_aos_agentes_leva_a_referencia(perguntar, sessao, conversa, agentes):
    await perguntar("p1")
    await perguntar("p2")
    usuaria_id = (await linha(sessao, conversa)).usuaria_id
    esperada = referencia_para_rastreio(usuaria_id, SEGREDO_DE_TESTE)
    assert agentes.referencias == [esperada, esperada]


async def test_cliente_http_envia_so_a_referencia():
    pedidos = []

    def atender(pedido):
        pedidos.append(json.loads(pedido.content))
        return httpx.Response(500)

    transporte = httpx.MockTransport(atender)
    agentes = AgentesHttp("http://agentes.invalid", "token", transporte=transporte)
    ref = referencia_para_rastreio(ID, SEGREDO_DE_TESTE)
    try:
        with pytest.raises(AgentesIndisponiveis):  # o 500 é esperado; interessa o corpo enviado
            await agentes.responder(
                pergunta="oi", sessao="s", historico=[], lembranca=None, usuaria_ref=ref
            )
    finally:
        await agentes.fechar()
    assert pedidos[0]["usuaria_ref"] == ref
    assert validador("pedido").is_valid(pedidos[0])
    enviado = json.dumps(pedidos[0])
    assert str(ID) not in enviado and ID.hex not in enviado and ANA not in enviado
