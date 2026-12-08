FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/app/.venv

COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY README.md alembic.ini ./
COPY artemis_backend ./artemis_backend
COPY migrations ./migrations
COPY contratos ./contratos
RUN uv sync --locked --no-dev --no-editable

RUN useradd --system --uid 10001 artemis \
    && chown -R artemis:artemis /app

USER artemis
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"

CMD ["uvicorn", "artemis_backend.main:app_de_ambiente", "--factory", "--host", "0.0.0.0", "--port", "8000"]
