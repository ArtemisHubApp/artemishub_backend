import json
from datetime import date
from unittest.mock import AsyncMock

import httpx

from artemis_backend.adapters import coletar_oportunidades as coletor
from artemis_backend.adapters.descobrir_academia import descobrir
from artemis_backend.domain.oportunidades import Item


async def test_descoberta_compara_curadoria_e_pula_evento_passado():
    paginas = {
        "developers.google.com": '<h2 id="2027_timeline">2027</h2>',
        "www.zooniverse.org": (
            '<a href="/projects/autor/conhecido">Conhecido</a>'
            '<a href="/projects/autor/novo">Novo</a>'
            '<a href="/projects/autor/novo/">Duplicado</a>'
        ),
        "fosdem.org": (
            '<tr><td><a href="https://example.com/antigo">Antigo</a></td>'
            '<td>Local</td><td><time datetime="2026-01-20"></time></td></tr>'
            '<tr><td><a href="https://example.com/novo">Novo</a></td>'
            '<td>Local</td><td><time datetime="2027-01-20"></time></td></tr>'
        ),
    }
    curado = Item(
        id_externo="projeto",
        tipo="projeto",
        titulo="Conhecido",
        organizacao="Zooniverse",
        url="https://www.zooniverse.org/projects/autor/conhecido/",
    )
    transporte = httpx.MockTransport(
        lambda pedido: httpx.Response(200, text=paginas[pedido.url.host])
    )
    async with httpx.AsyncClient(transport=transporte) as cliente:
        resultado = await descobrir(cliente, [curado], date(2026, 12, 12))
    assert resultado["programa"]["novas_para_revisao"][0].endswith("#2027_timeline")
    assert resultado["projeto"]["novas_para_revisao"] == [
        "https://www.zooniverse.org/projects/autor/novo"
    ]
    assert resultado["evento"]["novas_para_revisao"] == ["https://example.com/novo"]


async def test_descoberta_isola_falha_http():
    transporte = httpx.MockTransport(
        lambda pedido: httpx.Response(503 if pedido.url.host == "fosdem.org" else 200)
    )
    async with httpx.AsyncClient(transport=transporte) as cliente:
        resultado = await descobrir(cliente, [], date(2026, 12, 12))
    assert resultado["evento"] == {"estado": "falha", "erro": "HTTPStatusError"}
    assert resultado["projeto"] == {"estado": "ok", "novas_para_revisao": []}


async def test_coletor_emite_relatorio_com_curadoria_invalida(tmp_path, monkeypatch, capsys):
    config = tmp_path / "fontes.json"
    config.write_text("[]", encoding="utf-8")
    curadoria = tmp_path / "academia.json"
    curadoria.write_text("{", encoding="utf-8")
    motor = AsyncMock()
    monkeypatch.setenv("DATABASE_URL", "postgresql://localhost/teste")
    monkeypatch.setattr(coletor, "criar_motor", lambda _: motor)
    monkeypatch.setattr(coletor, "criar_fabrica_de_sessoes", lambda _: None)
    monkeypatch.setattr(coletor.academia, "FONTES", ())
    descoberta = AsyncMock(side_effect=RuntimeError("detalhe interno"))
    monkeypatch.setattr(coletor.descobrir_academia, "descobrir", descoberta)

    assert await coletor.executar("teste", config, None, curadoria) == 1
    relatorio = json.loads(capsys.readouterr().out.split("RELATORIO_OPORTUNIDADES ", 1)[1])
    assert relatorio["academia-curada"] == {"estado": "falha", "erro": "ValidationError"}
    assert descoberta.await_args.args[1] == []
    assert relatorio["academia-descoberta"] == {
        "estado": "informativo",
        "diagnostico": {"estado": "falha", "erro": "RuntimeError"},
    }
    motor.dispose.assert_awaited_once()
