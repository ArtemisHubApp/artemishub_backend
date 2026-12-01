import asyncio
import json
import logging

import httpx
import jsonschema
import pytest

from artemis_backend.adapters.leitor_http import LeitorHttp
from artemis_backend.application.portas import LeitorIndisponivel
from artemis_backend.domain.curriculo import ArquivoRecusado, TrechoPessoal
from tests.apoio.valores import RAIZ

BOA = {
    "texto": "Marina Ficticia\nPython",
    "origem": "foto",
    "modelo": "tesseract",
    "trechos": [{"categoria": "nome", "texto": "Marina Ficticia"}],
}


def leitor(responder, timeout=5.0) -> LeitorHttp:
    return LeitorHttp(
        "http://leitor.invalid/", "token-leitor", timeout, httpx.MockTransport(responder)
    )


async def test_envia_bytes_tipo_e_token():
    pedidos = []

    def responder(pedido):
        pedidos.append(pedido)
        return httpx.Response(200, json=BOA)

    await leitor(responder).ler(b"\xff\xd8\xffbytes", "jpeg")

    [pedido] = pedidos
    assert str(pedido.url) == "http://leitor.invalid/v1/ler"
    assert pedido.content == b"\xff\xd8\xffbytes"
    assert pedido.headers["content-type"] == "image/jpeg"
    assert pedido.headers["authorization"] == "Bearer token-leitor"


async def test_resposta_valida_vira_leitura():
    leitura = await leitor(lambda _: httpx.Response(200, json=BOA)).ler(b"x", "png")

    assert (leitura.texto, leitura.origem, leitura.modelo) == (BOA["texto"], "foto", "tesseract")
    assert leitura.trechos == (TrechoPessoal("nome", "Marina Ficticia"),)


@pytest.mark.parametrize(
    "mudanca", [{"extra": 1}, {"origem": "fax"}, {"texto": ""}, {"texto": "a\x00"}]
)
async def test_resposta_fora_do_contrato_e_indisponivel(mudanca):
    cliente = leitor(lambda _: httpx.Response(200, json={**BOA, **mudanca}))
    with pytest.raises(LeitorIndisponivel):
        await cliente.ler(b"x", "pdf")


@pytest.mark.parametrize("status", [401, 413, 415, 500, 503])
async def test_outro_status_e_indisponivel(status):
    with pytest.raises(LeitorIndisponivel):
        await leitor(lambda _: httpx.Response(status)).ler(b"x", "pdf")


async def test_erro_de_rede_e_indisponivel():
    def falhar(_):
        raise httpx.ConnectError("sem rede")

    with pytest.raises(LeitorIndisponivel):
        await leitor(falhar).ler(b"x", "pdf")


async def test_422_vira_arquivo_recusado():
    with pytest.raises(ArquivoRecusado) as erro:
        await leitor(lambda _: httpx.Response(422, json={"detail": "x"})).ler(b"x", "pdf")
    assert erro.value.motivo == "tipo"


async def test_estoura_o_tempo_total():
    async def lento(_):
        await asyncio.sleep(1)
        return httpx.Response(200, json=BOA)

    with pytest.raises(LeitorIndisponivel):
        await leitor(lento, timeout=0.05).ler(b"x", "pdf")


async def test_nao_registra_corpo(caplog):
    with caplog.at_level(logging.DEBUG):
        await leitor(lambda _: httpx.Response(200, json=BOA)).ler(b"segredo-do-arquivo", "pdf")
        with pytest.raises(LeitorIndisponivel):
            fora = {**BOA, "extra": "Marina"}
            await leitor(lambda _: httpx.Response(200, json=fora)).ler(b"x", "pdf")

    registros = "\n".join(r.getMessage() for r in caplog.records)
    assert "segredo-do-arquivo" not in registros and "Marina" not in registros


def test_exemplo_vale_no_contrato():
    contrato = json.loads((RAIZ / "contratos" / "leitor.v1.schema.json").read_text("utf-8"))
    jsonschema.validate(BOA, contrato)
