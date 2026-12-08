"""Constrói a imagem do Airflow, executa o cenário isolado e grava o relatório local."""

import json
import os
import subprocess
import sys
from pathlib import Path

RELATORIO = Path("relatorio-oportunidades.json")


def main() -> int:
    codigo = 1
    relatorio = {"resultado": "falha", "execucoes": [], "etapa": "construir imagem"}
    RELATORIO.write_text(json.dumps(relatorio, indent=2), encoding="utf-8")
    try:
        subprocess.run(
            ["docker", "build", "-f", "airflow.Dockerfile", "-t", "artemis-oportunidades", "."],
            check=True,
        )
        relatorio["etapa"] = "executar pytest com Airflow e PostgreSQL"
        RELATORIO.write_text(json.dumps(relatorio, indent=2), encoding="utf-8")
        ambiente = {**os.environ, "ARTEMIS_HARNESS_OPORTUNIDADES": "1"}
        if sys.platform == "win32":
            # Os containers próprios saem pelo context manager mesmo sem o Ryuk no Windows.
            ambiente.setdefault("TESTCONTAINERS_RYUK_DISABLED", "true")
        codigo = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "tests/test_harness_oportunidades.py"],
            env=ambiente,
            check=False,
        ).returncode
    except (OSError, subprocess.CalledProcessError) as erro:
        relatorio["erro"] = type(erro).__name__
    else:
        relatorio = json.loads(RELATORIO.read_text(encoding="utf-8"))
        relatorio["codigo_pytest"] = codigo
    relatorio["resultado"] = "ok" if codigo == 0 and relatorio["execucoes"] else "falha"
    RELATORIO.write_text(
        json.dumps(relatorio, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return codigo or int(relatorio["resultado"] != "ok")


if __name__ == "__main__":
    raise SystemExit(main())
