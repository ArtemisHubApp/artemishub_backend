import os
import subprocess

import pendulum
from airflow.sdk import dag, get_current_context, task


@dag(
    dag_id="dag_oportunidades",
    schedule=None,  # O GitHub Actions agenda o Airflow efêmero.
    start_date=pendulum.datetime(2026, 12, 7, tz="America/Sao_Paulo"),
    catchup=False,
)
def oportunidades():
    @task
    def coletar():
        contexto = get_current_context()
        comando = [
            os.environ["ARTEMIS_BACKEND_PYTHON"],
            "-m",
            "artemis_backend.adapters.coletar_oportunidades",
            "--snapshot",
            os.environ.get("ARTEMIS_SNAPSHOT") or contexto["run_id"],
            "--config",
            os.environ.get("ARTEMIS_FONTES", "/artemis/config/oportunidades.json"),
        ]
        if fixtures := os.environ.get("ARTEMIS_FIXTURES"):
            comando.extend(["--fixtures", fixtures])
        elif academia := os.environ.get("ARTEMIS_ACADEMIA"):
            comando.extend(["--academia", academia])
        subprocess.run(comando, check=True)

    coletar()


dag_oportunidades = oportunidades()
