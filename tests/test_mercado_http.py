"""Cliente das rotas de faixa salarial dos agents, com transporte simulado (sem rede nem banco)."""

import copy
import hashlib
import json
import logging

import httpx
import jsonschema
import pytest

from artemis_backend.adapters.mercado_http import MercadoHttp
from artemis_backend.application.portas import MercadoIndisponivel
from tests.apoio.mercado import FAIXA, OCUPACOES
from tests.apoio.valores import RAIZ

TOKEN = "token-de-servico-de-teste"
URL = "http://agentes.invalid"
SCHEMA = RAIZ / "contratos" / "mercado.v1.schema.json"
CONTRATO = json.loads(SCHEMA.read_text("utf-8"))
# SHA-256 do mercado.v1.schema.json do artemishub_agents: ao mudar lá, copie e troque aqui.
SHA256_DO_SCHEMA_DOS_AGENTS = "fe302bddbb5f2f44dd09a2b69f82a5478d4776a75d138a989c1a9fa264ce548d"


def validar(nome: str, valor: dict) -> None:
    validador = {"$ref": f"#/$defs/{nome}", "$defs": CONTRATO["$defs"]}
    jsonschema.Draft202012Validator(validador).validate(valor)


def cliente(responder) -> tuple[MercadoHttp, list[httpx.Request]]:
    pedidos: list[httpx.Request] = []

    def atender(pedido: httpx.Request) -> httpx.Response:
        pedidos.append(pedido)
        return responder(pedido)

    return MercadoHttp(URL, TOKEN, transporte=httpx.MockTransport(atender)), pedidos


def test_schema_igual_ao_dos_agents():
    assert hashlib.sha256(SCHEMA.read_bytes()).hexdigest() == SHA256_DO_SCHEMA_DOS_AGENTS


def test_exemplos_seguem_o_contrato():
    validar("Ocupacoes", OCUPACOES)
    validar("Faixa", FAIXA)


async def test_ocupacoes_com_token_e_termo():
    mercado, pedidos = cliente(lambda _: httpx.Response(200, json=OCUPACOES))
    saida = await mercado.ocupacoes("analista")
    assert saida.ocupacoes[0].cbo_familia == "2124"
    [pedido] = pedidos
    assert pedido.url.path == "/v1/mercado/ocupacoes"
    assert dict(pedido.url.params) == {"termo": "analista"}
    assert pedido.headers["authorization"] == f"Bearer {TOKEN}"


async def test_faixa_so_com_cbo_e_uf():
    mercado, pedidos = cliente(lambda _: httpx.Response(200, json=FAIXA))
    saida = await mercado.faixa("2124", "BA")
    assert saida.por_sexo.todos.p50 == 4800.0
    assert dict(pedidos[0].url.params) == {"cbo_familia": "2124", "uf": "BA"}


async def test_faixa_sem_recortes():
    vazia = {**FAIXA, "uf_usada": None, "suficiente": False, "por_sexo": {},
             "diferenca_bruta_mediana_pct": None}  # fmt: skip
    mercado, _ = cliente(lambda _: httpx.Response(200, json=vazia))
    saida = await mercado.faixa("9999", "SP")
    assert saida.suficiente is False and saida.por_sexo.todos is None


def _com_recorte_pequeno() -> dict:
    faixa = copy.deepcopy(FAIXA)
    faixa["por_sexo"]["todos"]["n"] = 12
    return faixa


@pytest.mark.parametrize(
    "resposta",
    [
        httpx.Response(500, json={"detail": "erro"}),
        httpx.Response(401, json={"detail": "token inválido"}),
        httpx.Response(200, json={**FAIXA, "extra": 1}),
        httpx.Response(200, json=_com_recorte_pequeno()),
        httpx.Response(200, content=b"nao e json"),
    ],
    ids=["500", "401", "campo a mais", "recorte com menos de 30", "corpo ilegivel"],
)
async def test_fora_do_contrato_fica_indisponivel(resposta, caplog):
    mercado, _ = cliente(lambda _: resposta)
    with caplog.at_level(logging.WARNING), pytest.raises(MercadoIndisponivel):
        await mercado.faixa("2124", "BA")
    assert TOKEN not in caplog.text


async def test_sem_conexao_fica_indisponivel():
    def cair(pedido):
        raise httpx.ConnectError("recusada", request=pedido)

    mercado, _ = cliente(cair)
    with pytest.raises(MercadoIndisponivel):
        await mercado.ocupacoes("analista")
