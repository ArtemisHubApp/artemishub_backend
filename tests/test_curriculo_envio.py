import logging
import tempfile

import pytest

from artemis_backend.adapters.tabelas import Curriculo
from artemis_backend.application.portas import LeitorIndisponivel
from artemis_backend.domain.curriculo import TAMANHO_MAXIMO, ArquivoRecusado
from tests.apoio.banco import contar

PDF = b"%PDF-1.7\nconteudo ficticio"
ROTA = "/v1/curriculo/leitura"


def arquivo(conteudo=PDF, nome="cv.pdf", tipo="application/pdf", campo="arquivo"):
    return {campo: (nome, conteudo, tipo)}


async def test_le_pdf_e_devolve_texto_sem_gravar(cliente, ana, leitor, sessao):
    r = await cliente.post(ROTA, headers=ana, files=arquivo())

    assert r.status_code == 200
    assert r.json() == {
        "texto": leitor.leitura.texto,
        "origem": "pdf_texto",
        "modelo": "pymupdf",
        "trechos": [{"categoria": "nome", "texto": "Beatriz Ficticia"}],
    }
    assert leitor.chamadas == [(PDF, "pdf")]
    assert await contar(sessao, Curriculo) == 0


async def test_tipo_vem_do_conteudo_e_nao_do_nome(cliente, ana, leitor):
    png = b"\x89PNG\r\n\x1a\nresto"
    r = await cliente.post(ROTA, headers=ana, files=arquivo(png, "foto.jpg", "image/jpeg"))

    assert r.status_code == 200
    assert leitor.chamadas == [(png, "png")]


async def test_extensao_mentirosa_e_415(cliente, ana, leitor):
    r = await cliente.post(ROTA, headers=ana, files=arquivo(b"PK\x03\x04zip"))

    assert r.status_code == 415
    assert leitor.chamadas == []


@pytest.mark.parametrize("sobra", [1, 5 * 1024 * 1024])
async def test_arquivo_grande_e_413(cliente, ana, leitor, sobra):
    grande = PDF + b"0" * (TAMANHO_MAXIMO - len(PDF) + sobra)
    r = await cliente.post(ROTA, headers=ana, files=arquivo(grande))

    assert r.status_code == 413
    assert leitor.chamadas == []


async def test_para_de_ler_o_corpo_ao_passar_do_limite(cliente, ana, leitor):
    enviados = []

    async def sem_fim():
        yield b'--x\r\nContent-Disposition: form-data; name="arquivo"; filename="a"\r\n\r\n%PDF-'
        for _ in range(100):
            enviados.append(1)
            yield b"0" * (1024 * 1024)

    cabecalho = {**ana, "Content-Type": "multipart/form-data; boundary=x"}
    r = await cliente.post(ROTA, headers=cabecalho, content=sem_fim())

    assert r.status_code == 413
    assert len(enviados) <= 12


async def test_arquivo_no_limite_passa(cliente, ana, leitor):
    cheio = PDF + b"0" * (TAMANHO_MAXIMO - len(PDF))
    r = await cliente.post(ROTA, headers=ana, files=arquivo(cheio))

    assert r.status_code == 200
    assert len(leitor.chamadas[0][0]) == TAMANHO_MAXIMO


async def test_arquivo_nunca_vai_para_o_disco(cliente, ana, leitor, monkeypatch):
    def proibido(*_, **__):
        raise AssertionError("o currículo não pode ir para o disco")

    monkeypatch.setattr(tempfile.SpooledTemporaryFile, "rollover", proibido)
    r = await cliente.post(ROTA, headers=ana, files=arquivo(PDF + b"0" * (3 * 1024 * 1024)))

    assert r.status_code == 200


@pytest.mark.parametrize(
    "pedido",
    [
        {},
        {"files": arquivo(campo="outro")},
        {"data": {"arquivo": "so texto"}},
        {"json": {"arquivo": "x"}},
        {"content": b"lixo", "headers": {"Content-Type": "multipart/form-data"}},
        {"files": [("arquivo", ("a.pdf", PDF)), ("arquivo", ("b.pdf", PDF))]},
    ],
)
async def test_pedido_sem_um_arquivo_e_422(cliente, ana, leitor, pedido):
    cabecalho = {**ana, **pedido.pop("headers", {})}
    r = await cliente.post(ROTA, headers=cabecalho, **pedido)

    assert r.status_code == 422
    assert isinstance(r.json()["detail"], list)
    assert leitor.chamadas == []


async def test_leitor_fora_e_503_sem_gravar(cliente, ana, leitor, sessao):
    leitor.erro = LeitorIndisponivel("fora")
    r = await cliente.post(ROTA, headers=ana, files=arquivo())

    assert r.status_code == 503
    assert r.headers["retry-after"]
    assert await contar(sessao, Curriculo) == 0


async def test_leitor_422_e_415(cliente, ana, leitor):
    leitor.erro = ArquivoRecusado("tipo")
    r = await cliente.post(ROTA, headers=ana, files=arquivo())

    assert r.status_code == 415


async def test_sem_sessao_nao_le(cliente, leitor):
    r = await cliente.post(ROTA, files=arquivo())

    assert r.status_code == 401
    assert leitor.chamadas == []


async def test_log_sem_texto_do_curriculo(cliente, ana, caplog):
    with caplog.at_level(logging.DEBUG):
        await cliente.post(ROTA, headers=ana, files=arquivo(PDF + b" segredo-ficticio"))
        await cliente.put(
            "/v1/curriculo",
            headers=ana,
            json={"texto": "Beatriz Ficticia", "origem": "foto", "modelo": "m", "retirar": []},
        )
        await cliente.get("/v1/curriculo", headers=ana)

    registros = "\n".join(r.getMessage() for r in caplog.records)
    assert "segredo-ficticio" not in registros and "Beatriz" not in registros
