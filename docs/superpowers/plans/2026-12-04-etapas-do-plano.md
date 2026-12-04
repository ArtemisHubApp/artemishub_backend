# Estado das etapas do alvo (RF-16) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Guardar o estado de cada etapa do roadmap do Início (não iniciada, em andamento, concluída) por usuária e alvo, com `GET /v1/plano` e `PUT /v1/plano/{alvo}/{etapa}`.

**Architecture:** Domínio fechado em `domain/plano.py` (etapas por alvo, estados). Tabela `etapas_do_alvo` com chave `(usuaria_id, alvo, etapa)`, upsert no repositório SQL, serviço fino em `application/planos.py`, rotas em `adapters/rotas_plano.py`. Mesmo padrão do perfil (backend#42).

**Tech Stack:** Python 3.12, FastAPI, SQLAlchemy async, Alembic, Postgres 16, pytest com testcontainers.

**Spec:** [artemishub_frontend/docs/superpowers/specs/2026-12-04-inicio-com-alvo-design.md](https://github.com/ArtemisHubApp/artemishub_frontend/blob/feat/28-inicio-com-alvo/docs/superpowers/specs/2026-12-04-inicio-com-alvo-design.md) (seção "Contrato").

## Global Constraints

- Alvos: `oportunidade`, `valor`, `proximo_passo` (os de `domain.perfil.ALVOS`).
- Etapas: `valor` = `faixa`, `argumentos`, `treino`; `oportunidade` = `curriculo`, `bolsas`, `candidatura`; `proximo_passo` = `destino`, `caminhos`, `primeiro_passo`.
- Estados: `nao_iniciada`, `em_andamento`, `concluida`.
- Sessão obrigatória; o `PUT` exige `Origin` (o middleware de sempre); toda consulta filtra por `usuaria_id`.
- Etapas apagadas em cascata com a conta; `DELETE /v1/perfil` não as apaga.
- Os CHECK da migração são cópias das listas do domínio (a migração não muda se o domínio mudar); `test_migracoes` confere.
- Sem dado pessoal novo: só códigos fechados e data.

## Review Focus

1. Etapa de outro alvo (`PUT /v1/plano/valor/bolsas`): 422, não 200.
2. Duas abas gravando a mesma etapa: o upsert não estoura chave duplicada.
3. Usuária apagada entre a sessão e o `PUT`: `TokenInvalido` → 401, como no perfil.
4. `GET` de outra usuária nunca vê as etapas da Ana.
5. Corpo com campo extra (`{"estado": "concluida", "x": 1}`): 422.

---

### Task 1: Domínio e migração

**Files:**
- Create: `artemis_backend/domain/plano.py`, `migrations/versions/0008_etapas_do_alvo.py`, `tests/test_plano_dominio.py`
- Modify: `artemis_backend/adapters/tabelas.py` (classe `EtapaDoAlvo`), `tests/test_migracoes.py`

**Interfaces:**
- Produces: `ETAPAS: dict[str, tuple[str, ...]]`, `ESTADOS: tuple[str, ...]`, `etapa_valida(alvo: str, etapa: str) -> bool`, `@dataclass(frozen=True) EtapaGuardada(alvo: str, etapa: str, estado: str, atualizado_em: datetime)`; tabela `etapas_do_alvo` (`usuaria_id` FK cascata, `alvo`, `etapa`, `estado` Text, `atualizado_em`), PK `(usuaria_id, alvo, etapa)`, CHECK de alvo, estado e do par alvo/etapa.

- [ ] **Step 1: testes que falham**
  - `test_plano_dominio.py`: `etapa_valida("valor", "faixa")` é True; `etapa_valida("valor", "bolsas")` e `etapa_valida("x", "faixa")` são False; `ETAPAS` tem 3 etapas por alvo e as chaves são `domain.perfil.ALVOS`.
  - `test_migracoes.py`: `test_checks_do_plano_batem_com_o_dominio` (as listas da 0008 iguais a `ETAPAS` e `ESTADOS`); `test_etapa_de_outro_alvo_e_recusada_pelo_banco` (insert `("valor", "bolsas")` levanta `IntegrityError`); `test_apagar_usuaria_apaga_as_etapas`.
- [ ] **Step 2:** `uv run pytest -q tests/test_plano_dominio.py tests/test_migracoes.py` → FAIL (módulo e tabela inexistentes).
- [ ] **Step 3:** domínio, modelo em `tabelas.py` e a migração 0008 (`down_revision = "0007"`, `downgrade` derruba a tabela). O CHECK do par é `(alvo, etapa) IN (...)` gerado das listas copiadas.
- [ ] **Step 4:** mesmo comando → PASS, incluindo `test_migracao_sobe_desce_e_bate_com_os_modelos`.
- [ ] **Step 5:** commit `feat: domínio e tabela das etapas do alvo`.

### Task 2: Repositório e serviço

**Files:**
- Create: `artemis_backend/adapters/repositorio_planos.py`, `artemis_backend/application/planos.py`
- Modify: `artemis_backend/application/portas.py` (Protocol `RepositorioPlanos`), `artemis_backend/main.py` (`app.state.planos`)

**Interfaces:**
- Consumes: Task 1.
- Produces: `RepositorioPlanosSql(sessoes)` com `listar(usuaria_id) -> list[EtapaGuardada]` (ordem: alvo, depois a ordem de `ETAPAS`) e `gravar(usuaria_id, alvo, etapa, estado) -> EtapaGuardada` (upsert em `(usuaria_id, alvo, etapa)`, `atualizado_em = now()`; `IntegrityError` de FK → `TokenInvalido`); `ServicoPlanos(repositorio)` com `obter(usuaria_id)` e `mudar(usuaria_id, alvo, etapa, estado)`, que levanta `EtapaInvalida` (nova, em `domain/plano.py`) se `etapa_valida` for falso ou o estado não estiver em `ESTADOS`.

- [ ] **Step 1:** os testes de rota da Task 3 cobrem o repositório pelo HTTP, como no perfil; aqui só o teste de serviço com um repositório falso em `tests/test_planos_servico.py`: `mudar` com etapa de outro alvo levanta `EtapaInvalida` e não chama `gravar`.
- [ ] **Step 2:** `uv run pytest -q tests/test_planos_servico.py` → FAIL.
- [ ] **Step 3:** implementar.
- [ ] **Step 4:** → PASS.
- [ ] **Step 5:** commit `feat: repositório e serviço das etapas do alvo`.

### Task 3: Rotas, OpenAPI e docs

**Files:**
- Create: `artemis_backend/adapters/esquemas_plano.py`, `artemis_backend/adapters/rotas_plano.py`, `tests/test_plano.py`
- Modify: `artemis_backend/main.py` (`include_router`), `contratos/openapi.json`, `tests/test_openapi.py` (`ERROS`), `README.md`

**Interfaces:**
- Consumes: Task 2.
- Produces: `GET /v1/plano` → `PlanoSaida {etapas: list[EtapaSaida]}`; `PUT /v1/plano/{alvo}/{etapa}` com `PedidoEtapa {estado: Literal[...]}` (strict, `extra=forbid`) → `EtapaSaida {alvo, etapa, estado, atualizado_em}`. Respostas documentadas: `GET` 401 e 503; `PUT` 401, 403, 422 e 503. `atualizado_em` termina em `Z`, como no perfil.

- [ ] **Step 1: testes que falham** em `tests/test_plano.py`:
  - `test_sem_etapas_responde_lista_vazia`
  - `test_gravar_e_ler` (`PUT` `valor/faixa` `em_andamento`, depois `GET` traz essa etapa)
  - `test_gravar_de_novo_substitui_o_estado`
  - `test_trocar_de_alvo_mantem_o_progresso` (grava `valor/faixa`, depois `oportunidade/curriculo`; `GET` traz as duas)
  - `test_etapa_de_outro_alvo_e_422`, `test_alvo_desconhecido_e_422`, `test_estado_desconhecido_e_422`, `test_campo_extra_e_422`
  - `test_sem_sessao_e_401`, `test_put_sem_origin_e_403`
  - `test_outra_usuaria_nao_ve` (Ana grava; Bia lê lista vazia)
  - `test_apagar_o_perfil_nao_apaga_as_etapas`
  - `test_usuaria_apagada_no_meio_e_401` (apaga a linha da usuária e faz o `PUT`, como `TOKEN_INVALIDO` no perfil)
- [ ] **Step 2:** `uv run pytest -q tests/test_plano.py` → FAIL (404).
- [ ] **Step 3:** esquemas, rotas (erro `EtapaInvalida` → 422 com o corpo de validação de sempre), `include_router`; regenerar `contratos/openapi.json` com `uv run python -m ferramentas.exportar_openapi`; acrescentar as rotas em `ERROS` do `test_openapi`; README: seção "Plano do Início (RF-16)".
- [ ] **Step 4:** `uv run pytest -q` → PASS (Docker ligado); `uv run ruff check . && uv run ruff format --check .` limpos.
- [ ] **Step 5:** commit `feat: rotas do plano para o roadmap do Início`.
