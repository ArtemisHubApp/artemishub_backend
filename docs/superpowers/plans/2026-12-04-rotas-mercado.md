# Rotas de faixa salarial para a tela Salários & Mercado: plano

**Issue:** #44 (S2, R2: contrato novo com os agents e com o app). **Spec:** `artemishub_frontend/docs/superpowers/specs/2026-12-04-salarios-e-mercado-design.md`. Agents: artemishub_agents#103.

## Tarefa única: porta, cliente HTTP e rotas

- `application/portas.py`: `Mercado` (`ocupacoes`, `faixa`) e `MercadoIndisponivel`.
- `adapters/esquemas_mercado.py`: modelos estritos do `contratos/mercado.v1.schema.json` (cópia do agents, conferida por SHA-256 no teste).
- `adapters/mercado_http.py`: `MercadoHttp` com limite total de 10 s; status diferente de 200, corpo fora do contrato ou falha de rede viram `MercadoIndisponivel` (log só com o motivo).
- `adapters/rotas_mercado.py`: `GET /v1/mercado/ocupacoes` e `GET /v1/mercado/faixa`, com sessão; 503 com `Retry-After: 10`.
- `main.py`: `criar_app(..., mercado=None)` cria e fecha o próprio `MercadoHttp`.

- [x] Testes do cliente com transporte simulado (`tests/test_mercado_http.py`) e das rotas com o `MercadoFake` (`tests/test_mercado.py`, precisam do Postgres em Docker)
- [x] `openapi.json` regenerado; `test_openapi` com as duas rotas
- [x] README
