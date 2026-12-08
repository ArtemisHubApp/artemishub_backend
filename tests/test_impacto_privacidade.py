import ast
import logging
from pathlib import Path

from tests.test_dados_de_impacto import PEDIDO, ROTA

PACOTE = Path(__file__).resolve().parents[1] / "artemis_backend"
VALORES = ("parda", "mulher_cis", "de_25_a_34")
MODULOS_QUE_FALAM_COM_OS_AGENTS = (
    "application/perguntar.py",
    "adapters/agentes_http.py",
    "application/conversas.py",
)


async def test_pergunta_nao_leva_impacto(cliente, ana, perguntar, agentes):
    assert (await cliente.put(ROTA, headers=ana, json=PEDIDO)).status_code == 200
    assert (await perguntar()).status_code in (200, 201)
    assert agentes.chamadas
    enviado = repr((agentes.chamadas, agentes.referencias, agentes.curriculos))
    for valor in VALORES:
        assert valor not in enviado


def _importados(caminho: Path) -> list[str]:
    arvore = ast.parse(caminho.read_text(encoding="utf-8"))
    nomes: list[str] = []
    for no in ast.walk(arvore):
        if isinstance(no, ast.Import):
            nomes += [a.name for a in no.names]
        elif isinstance(no, ast.ImportFrom):
            nomes += [no.module or ""] + [a.name for a in no.names]
    return nomes


def test_modulos_dos_agentes_nao_importam_impacto():
    for relativo in MODULOS_QUE_FALAM_COM_OS_AGENTS:
        caminho = PACOTE / relativo
        assert caminho.exists(), relativo
        assert not [n for n in _importados(caminho) if "impacto" in n], relativo


async def test_nada_de_impacto_nos_logs(cliente, ana, caplog):
    caplog.set_level(logging.DEBUG)
    assert (await cliente.put(ROTA, headers=ana, json=PEDIDO)).status_code == 200
    r = await cliente.put(ROTA, headers=ana, json={**PEDIDO, "cor_raca": "preta "})
    assert r.status_code == 422
    assert "parda" not in caplog.text
    assert "preta " not in caplog.text
