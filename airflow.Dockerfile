FROM apache/airflow:3.1.6-python3.12
COPY --from=ghcr.io/astral-sh/uv:0.10.12 /uv /usr/local/bin/uv
WORKDIR /artemis
ENV UV_PROJECT_ENVIRONMENT=/home/airflow/backend-venv \
    ARTEMIS_BACKEND_PYTHON=/home/airflow/backend-venv/bin/python \
    AIRFLOW__CORE__DAGS_FOLDER=/artemis/dags \
    AIRFLOW__CORE__LOAD_EXAMPLES=False
COPY --chown=airflow:0 pyproject.toml uv.lock README.md ./
COPY --chown=airflow:0 artemis_backend ./artemis_backend
RUN uv sync --locked --no-dev --no-editable
COPY --chown=airflow:0 dags ./dags
COPY --chown=airflow:0 config ./config
COPY --chown=airflow:0 ferramentas/rodar_dag_oportunidades.sh /artemis/rodar_dag_oportunidades.sh
ENTRYPOINT ["bash", "/artemis/rodar_dag_oportunidades.sh"]
