# Perfil da usuária e dados de impacto: plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** guardar o perfil estruturado do onboarding e, separados dele, os dados de impacto com consentimento, com rotas `GET/PUT/DELETE` para cada um.

**Architecture:** duas tabelas novas (`perfis`, `dados_de_impacto`), uma linha por usuária, com cascata da conta. Domínio com os códigos fechados, serviço na `application`, repositório SQL e rotas nos `adapters`, montados em `main.py` como o currículo. Nada de impacto passa por `perguntar.py` nem por `agentes_http.py`.

**Tech Stack:** Python 3.12, FastAPI, Pydantic 2, SQLAlchemy 2 async, Alembic, Postgres 16, pytest com testcontainers.

**Spec:** `docs/superpowers/specs/2026-12-03-perfil-e-dados-de-impacto-design.md`. Tela: `artemishub_frontend/docs/superpowers/specs/2026-12-03-onboarding-design.md`. Issue: #42 (primeira entrega da #40).

## Global Constraints

- Códigos exatamente como na tabela "Esquema" do desenho; nulo = não respondeu, `nao_informado` = preferiu não informar.
- `areas`: até 3, sem repetição. `situacao`: sem repetição. `cargo`: 1 a 80 caracteres depois de `strip` e de juntar espaços; sem quebra de linha nem caractere de controle; vazio vira `None`.
- `onboarding`: ordem `None < "dispensado" < "concluido"`; o `PUT` grava o maior entre o guardado e o enviado, nunca erra por isso.
- `DELETE /v1/perfil` deixa a linha só com `onboarding = "concluido"`.
- Versão do consentimento `2026-12-03`; texto: "Autorizo o uso destas respostas, sem meu nome, nas estatísticas de impacto da Artemis. Elas ficam separadas do meu perfil, não vão para a IA e posso apagá-las quando quiser em Minha conta."
- Versão diferente da vigente: 409 `ErroDeConflito` com `codigo: "consentimento_desatualizado"`.
- Toda consulta filtra por `usuaria_id`; nada de valor do perfil ou de impacto em log, `detail` ou 422.
- Rotas com `usuaria_atual`, `response_model` e `responses=erros(...)`; `PUT` e `DELETE` passam pela checagem de `Origin` que `usuaria_atual` já faz.
- Comandos: `uv run pytest -q` (Docker ligado) e `uv run ruff check . && uv run ruff format --check .`.

## Review Focus

1. Duas abas gravando o perfil ao mesmo tempo: o `onboarding` não pode regredir (a regra do "maior" fica no SQL, não só em Python). Teste em Task 3.
2. Cargo com só espaços, emoji, 80 caracteres com acento (conta caracteres, não bytes) e `​`: espaço de largura zero conta como controle? Decidido: categorias Unicode `Cc` e `Cf` são recusadas. Teste em Task 1.
3. `PUT /v1/dados-de-impacto` com os três `nao_informado`: é resposta válida (ela escolheu), grava. Teste em Task 4.
4. Conta excluída no meio de um `PUT`: a FK com cascata recusa o insert; deve virar 401 de token inválido, não 500. Teste em Task 3.
5. 422 de código inválido não pode repetir o valor enviado (ex.: `cor_raca: "preta "`). Teste em Task 4.

---

### Task 1: domínio do perfil e dos dados de impacto

**Files:**
- Create: `artemis_backend/domain/perfil.py`, `artemis_backend/domain/impacto.py`
- Test: `tests/test_perfil_dominio.py`, `tests/test_impacto_dominio.py`

**Interfaces:**
- Produces (`domain/perfil.py`): `SITUACOES`, `FORMACOES`, `AREAS`, `EXPERIENCIAS`, `UFS`, `ALVOS`, `ESTADOS_DO_ONBOARDING = ("dispensado", "concluido")` como `tuple[str, ...]` na ordem do desenho; `MAXIMO_DE_AREAS = 3`; `TAMANHO_DO_CARGO = 80`; `normalizar_cargo(texto: str | None) -> str | None` (levanta `ValueError`); `mais_avancado(guardado: str | None, enviado: str | None) -> str | None`; `@dataclass(frozen=True) Perfil(situacao: tuple[str, ...], formacao, areas: tuple[str, ...], cargo, experiencia, uf, alvo, onboarding: str | None, atualizado_em: datetime | None)` com `Perfil.vazio()`.
- Produces (`domain/impacto.py`): `FAIXAS_DE_IDADE`, `CORES_OU_RACAS`, `GENEROS`; `VERSAO_DO_CONSENTIMENTO = "2026-12-03"`; `TEXTO_DO_CONSENTIMENTO` (texto exato das Global Constraints); `class ConsentimentoDesatualizado(Exception)`; `@dataclass(frozen=True) DadosDeImpacto(faixa_idade, cor_raca, genero: str | None, consentiu_em: datetime)`.

- [ ] **Step 1: testes que falham**

```python
@pytest.mark.parametrize("entrada,esperado", [
    (None, None), ("", None), ("   ", None),
    ("  analista   de  dados ", "analista de dados"),
    ("é" * 80, "é" * 80),
])
def test_normalizar_cargo(entrada, esperado):
    assert normalizar_cargo(entrada) == esperado

@pytest.mark.parametrize("entrada", ["é" * 81, "a\nb", "a\x00", "a​b"])
def test_normalizar_cargo_recusa(entrada):
    with pytest.raises(ValueError):
        normalizar_cargo(entrada)

@pytest.mark.parametrize("guardado,enviado,esperado", [
    (None, None, None), (None, "dispensado", "dispensado"), ("dispensado", None, "dispensado"),
    ("dispensado", "concluido", "concluido"), ("concluido", "dispensado", "concluido"),
    ("concluido", None, "concluido"), ("concluido", "concluido", "concluido"),
])
def test_onboarding_nunca_volta(guardado, enviado, esperado):
    assert mais_avancado(guardado, enviado) == esperado

def test_listas_do_desenho():
    assert AREAS == ("software", "dados_ia", "infra_seguranca", "produto_design",
                     "engenharias", "ciencias", "saude_bio", "descobrindo")
    assert len(UFS) == 28 and UFS[-1] == "EX"
    assert FAIXAS_DE_IDADE[0] == "menos_de_18" and FAIXAS_DE_IDADE[-1] == "nao_informado"
```

Em `test_impacto_dominio.py`: as três listas iguais às do desenho e `VERSAO_DO_CONSENTIMENTO == "2026-12-03"`.

- [ ] **Step 2: rodar e ver falhar** — `uv run pytest tests/test_perfil_dominio.py tests/test_impacto_dominio.py -q` → `ModuleNotFoundError`.
- [ ] **Step 3: implementar os dois módulos.** `normalizar_cargo` usa `unicodedata.category(c) in {"Cc", "Cf"}` para recusar e `" ".join(texto.split())` para juntar espaços.
- [ ] **Step 4: rodar e ver passar.**
- [ ] **Step 5: commit** — `feat: códigos do perfil e dos dados de impacto (#42)`.

### Task 2: migração e tabelas

**Files:**
- Create: `migrations/versions/0007_perfil_e_impacto.py`
- Modify: `artemis_backend/adapters/tabelas.py` (classes `Perfil` e `DadosDeImpacto`)
- Test: `tests/test_migracoes.py` (caso novo)

**Interfaces:**
- Consumes: listas de Task 1.
- Produces: tabelas `perfis` e `dados_de_impacto` com as colunas do desenho; ORM `tabelas.Perfil` e `tabelas.DadosDeImpacto`.

- [ ] **Step 1: teste que falha** — em `test_migracoes.py`, `test_checks_do_perfil_batem_com_o_dominio`: lê `pg_constraint` das duas tabelas e confere que cada lista do domínio aparece no `CHECK` correspondente (conjunto de literais extraído com regex `'([^']+)'`). E `test_downgrade_de_0007_remove_as_tabelas`.
- [ ] **Step 2: rodar e ver falhar.**
- [ ] **Step 3: escrever a migração** (`revision = "0007"`, `down_revision = "0006"`). As listas são **copiadas** como literais na migração (migração não importa o domínio, para não mudar com ele). `CHECK`s: `situacao <@ ARRAY[...]` e `cardinality(areas) <= 3` e `areas <@ ARRAY[...]`; `formacao IS NULL OR formacao IN (...)` e afins; `char_length(cargo) BETWEEN 1 AND 80`. Repetição nos arrays é barrada no domínio/esquema (Postgres não tem `CHECK` simples para isso). FKs com `ondelete="CASCADE"`; `atualizado_em`/`consentiu_em` com `server_default=now()`.
- [ ] **Step 4: rodar `uv run pytest tests/test_migracoes.py -q` e ver passar.**
- [ ] **Step 5: commit** — `feat: tabelas do perfil e dos dados de impacto (#42)`.

### Task 3: perfil — repositório, serviço e rotas

**Files:**
- Create: `artemis_backend/application/perfis.py`, `artemis_backend/adapters/repositorio_perfis.py`, `artemis_backend/adapters/esquemas_perfil.py`, `artemis_backend/adapters/rotas_perfil.py`
- Modify: `artemis_backend/application/portas.py` (`RepositorioPerfis`), `artemis_backend/main.py` (`app.state.perfis`, `include_router`)
- Test: `tests/test_perfil.py`

**Interfaces:**
- Consumes: Task 1 e Task 2.
- Produces:
  - `RepositorioPerfis(Protocol)`: `obter(usuaria_id) -> Perfil | None`, `salvar(usuaria_id, perfil: Perfil) -> Perfil`, `apagar_respostas(usuaria_id) -> None`.
  - `ServicoPerfis(repositorio)`: `obter(usuaria_id) -> Perfil` (vazio se não há linha), `salvar(usuaria_id, perfil) -> Perfil`, `apagar(usuaria_id) -> None`.
  - `PedidoPerfil` (Pydantic, `extra="forbid"`): `situacao: list[Literal[...]] = []`, `formacao: Literal[...] | None = None`, `areas: list[Literal[...]] = Field([], max_length=3)`, `cargo: str | None = None` (validador chama `normalizar_cargo`), `experiencia`, `uf`, `alvo`, `onboarding: Literal["dispensado", "concluido"] | None = None`; validador recusa repetição em `situacao` e `areas`.
  - `PerfilSaida`: os mesmos campos mais `atualizado_em: datetime | None`; `PerfilSaida.de(perfil)`.
  - Rotas `GET/PUT/DELETE /v1/perfil` (tag `perfil`).

- [ ] **Step 1: testes que falham** (fixtures `cliente`, `ana`, `entrar_como`, `sessao` do `conftest.py`)

```python
ROTA = "/v1/perfil"
CHEIO = {"situacao": ["estudo", "estagio"], "formacao": "graduacao_andamento",
         "areas": ["dados_ia"], "cargo": " analista  de dados ", "experiencia": "menos_de_1",
         "uf": "PE", "alvo": "oportunidade", "onboarding": "dispensado"}

async def test_sem_perfil_responde_vazio(cliente, ana):
    r = await cliente.get(ROTA, headers=ana)
    assert r.status_code == 200
    assert r.json() == {"situacao": [], "formacao": None, "areas": [], "cargo": None,
                        "experiencia": None, "uf": None, "alvo": None,
                        "onboarding": None, "atualizado_em": None}

async def test_salvar_e_ler(cliente, ana):
    r = await cliente.put(ROTA, headers=ana, json=CHEIO)
    assert r.status_code == 200 and r.json()["cargo"] == "analista de dados"
    assert (await cliente.get(ROTA, headers=ana)).json() == r.json()

async def test_put_substitui_tudo(cliente, ana):
    await cliente.put(ROTA, headers=ana, json=CHEIO)
    r = await cliente.put(ROTA, headers=ana, json={"uf": "SP"})
    assert r.json()["areas"] == [] and r.json()["uf"] == "SP"
    assert r.json()["onboarding"] == "dispensado"  # nulo enviado mantém o guardado

async def test_onboarding_nunca_volta(cliente, ana): ...  # concluido + PUT dispensado -> concluido

async def test_onboarding_nao_regride_em_corrida(cliente, ana):
    # asyncio.gather de PUT "concluido" e PUT "dispensado", 10 vezes; no fim, "concluido"

@pytest.mark.parametrize("corpo", [
    {"areas": ["software", "dados_ia", "ciencias", "engenharias"]},
    {"areas": ["software", "software"]}, {"situacao": ["estudo", "estudo"]},
    {"uf": "XX"}, {"formacao": "phd"}, {"cargo": "x" * 81}, {"cargo": "a\nb"},
    {"onboarding": "iniciado"}, {"sexo": "f"},
])
async def test_recusa_fora_do_esquema(cliente, ana, corpo):
    r = await cliente.put(ROTA, headers=ana, json=corpo)
    assert r.status_code == 422
    assert all("input" not in d for d in r.json()["detail"])

async def test_apagar_deixa_concluido(cliente, ana):
    await cliente.put(ROTA, headers=ana, json=CHEIO)
    assert (await cliente.delete(ROTA, headers=ana)).status_code == 204
    corpo = (await cliente.get(ROTA, headers=ana)).json()
    assert corpo["onboarding"] == "concluido" and corpo["areas"] == [] and corpo["uf"] is None
    assert (await cliente.delete(ROTA, headers=ana)).status_code == 204  # idempotente

async def test_isolamento(cliente, ana, entrar_como):
    bia = await entrar_como(BIA)
    await cliente.put(ROTA, headers=ana, json=CHEIO)
    assert (await cliente.get(ROTA, headers=bia)).json()["uf"] is None
    await cliente.delete(ROTA, headers=bia)
    assert (await cliente.get(ROTA, headers=ana)).json()["uf"] == "PE"

async def test_excluir_conta_apaga_perfil(cliente, ana, sessao): ...  # contar(sessao, tabelas.Perfil) == 0

async def test_conta_apagada_no_meio_vira_401(cliente, ana): ...
    # apaga a usuária direto no banco e faz PUT: 401 com TOKEN_INVALIDO, nunca 500

async def test_sem_sessao_401(cliente): ...  # GET, PUT, DELETE
```

O teste de origem existente (`test_sessao_origem.py`) passa a cobrir `PUT` e `DELETE /v1/perfil` sozinho, por `rotas_protegidas(app)`: rode-o também.

- [ ] **Step 2: rodar `uv run pytest tests/test_perfil.py -q` e ver falhar.**
- [ ] **Step 3: implementar.** `salvar` é um só `INSERT … ON CONFLICT (usuaria_id) DO UPDATE` em que `onboarding` vira `CASE` que escolhe o maior entre `perfis.onboarding` e `excluded.onboarding` pela ordem `NULL < 'dispensado' < 'concluido'` (a regra fica no SQL para a corrida; `mais_avancado` é a mesma regra no domínio, usada nos testes de unidade). `IntegrityError` de FK vira `TokenInvalido` no serviço, como em `contas`. `apagar_respostas` é um `INSERT … ON CONFLICT DO UPDATE` que zera as respostas e grava `onboarding = 'concluido'`.
- [ ] **Step 4: rodar `uv run pytest tests/test_perfil.py tests/test_sessao_origem.py -q` e ver passar.**
- [ ] **Step 5: commit** — `feat: rotas do perfil da usuária (#42)`.

### Task 4: dados de impacto — repositório, serviço e rotas

**Files:**
- Create: `artemis_backend/application/impacto.py`, `artemis_backend/adapters/repositorio_impacto.py`, `artemis_backend/adapters/rotas_impacto.py`
- Modify: `artemis_backend/application/portas.py` (`RepositorioDadosDeImpacto`), `artemis_backend/adapters/esquemas_perfil.py`, `artemis_backend/main.py` (`app.state.impacto`)
- Test: `tests/test_dados_de_impacto.py`

**Interfaces:**
- Consumes: Task 1, Task 2; `ErroDeConflito` de `adapters/esquemas_conversas.py`.
- Produces:
  - `RepositorioDadosDeImpacto(Protocol)`: `obter(usuaria_id) -> DadosDeImpacto | None`, `salvar(usuaria_id, faixa_idade, cor_raca, genero, versao: str) -> DadosDeImpacto`, `apagar(usuaria_id) -> None`.
  - `ServicoDadosDeImpacto`: `obter`, `salvar(usuaria_id, faixa_idade, cor_raca, genero, versao)` (levanta `ConsentimentoDesatualizado` se `versao != VERSAO_DO_CONSENTIMENTO`), `apagar`.
  - `PedidoDadosDeImpacto` (`extra="forbid"`): três `Literal[...] | None` e `consentimento_versao: str = Field(max_length=20)`; validador recusa os três nulos.
  - `DadosDeImpactoSaida`: `compartilhado: bool`, os três campos, `consentiu_em: datetime | None`, `consentimento: ConsentimentoDeImpacto {versao: str, texto: str}`.
  - Rotas `GET/PUT/DELETE /v1/dados-de-impacto` (tag `perfil`); o `PUT` declara `409: {"model": ErroDeConflito, ...}`.

- [ ] **Step 1: testes que falham**

```python
ROTA = "/v1/dados-de-impacto"
PEDIDO = {"faixa_idade": "de_25_a_34", "cor_raca": "parda", "genero": "mulher_cis",
          "consentimento_versao": "2026-12-03"}

async def test_sem_dados_mostra_o_consentimento(cliente, ana):
    corpo = (await cliente.get(ROTA, headers=ana)).json()
    assert corpo["compartilhado"] is False and corpo["cor_raca"] is None
    assert corpo["consentimento"] == {"versao": "2026-12-03", "texto": TEXTO_DO_CONSENTIMENTO}

async def test_compartilhar_e_ler(cliente, ana): ...  # compartilhado True, consentiu_em termina em "Z"
async def test_tres_nao_informado_vale(cliente, ana): ...  # 200
async def test_tres_nulos_recusado(cliente, ana): ...  # 422

async def test_versao_antiga_409(cliente, ana, sessao):
    r = await cliente.put(ROTA, headers=ana, json={**PEDIDO, "consentimento_versao": "2026-01-01"})
    assert r.status_code == 409 and r.json()["codigo"] == "consentimento_desatualizado"
    assert await contar(sessao, tabelas.DadosDeImpacto) == 0

async def test_422_nao_repete_o_valor(cliente, ana):
    r = await cliente.put(ROTA, headers=ana, json={**PEDIDO, "cor_raca": "preta "})
    assert r.status_code == 422 and "preta " not in r.text

async def test_apagar_retira(cliente, ana): ...  # DELETE 204, GET compartilhado False, DELETE de novo 204
async def test_isolamento_e_cascata(cliente, ana, entrar_como, sessao): ...
async def test_perfil_nunca_traz_impacto(cliente, ana):
    await cliente.put(ROTA, headers=ana, json=PEDIDO)
    perfil = (await cliente.get("/v1/perfil", headers=ana)).text
    assert "parda" not in perfil and "mulher_cis" not in perfil
```

- [ ] **Step 2: rodar e ver falhar.**
- [ ] **Step 3: implementar.** `salvar` faz upsert e grava `consentiu_em = now()` e `consentimento_versao`. A rota converte `ConsentimentoDesatualizado` em `JSONResponse(ErroDeConflito(detail="O texto da autorização mudou. Leia de novo para compartilhar.", codigo="consentimento_desatualizado").model_dump(), 409)`.
- [ ] **Step 4: rodar e ver passar** (com `tests/test_sessao_origem.py`).
- [ ] **Step 5: commit** — `feat: dados de impacto com consentimento próprio (#42)`.

### Task 5: garantias de privacidade

**Files:**
- Test: `tests/test_impacto_privacidade.py`; caso novo em `tests/test_log_do_postgres.py`

**Interfaces:**
- Consumes: rotas de Task 3 e 4; `AgentesFake` (`tests/apoio/agentes.py`), `perguntar` (fixture).

- [ ] **Step 1: testes**
  - `test_pergunta_nao_leva_impacto`: compartilha `PEDIDO`, faz uma pergunta e confere que nenhum pedido guardado no `AgentesFake` contém `"parda"`, `"mulher_cis"` ou `"de_25_a_34"` (no JSON inteiro do pedido).
  - `test_modulos_dos_agentes_nao_importam_impacto`: com `ast`, lê `application/perguntar.py`, `adapters/agentes_http.py` e `application/conversas.py` e confere que nenhum `import` cita `impacto` nem `repositorio_impacto`.
  - `test_nada_de_impacto_nos_logs` (`caplog` em `DEBUG`): `PUT` válido e um 422; nenhum registro contém `"parda"` nem `"preta "`.
  - Em `test_log_do_postgres.py`: `PUT` com `cor_raca` inválido na API não chega ao banco; e um `PUT` válido seguido de `logs_ate_o_marcador` não deixa `"parda"` no log do Postgres.
- [ ] **Step 2: rodar.** Se algo falhar, corrija na origem (não no teste).
- [ ] **Step 3: commit** — `test: dados de impacto fora dos agents e dos logs (#42)`.

### Task 6: contrato e documentação

**Files:**
- Modify: `contratos/openapi.json` (exportado), `README.md` (seção "Perfil e dados de impacto"), `AGENTS.md` (um item novo)

- [ ] **Step 1:** `uv run python -m ferramentas.exportar_openapi` e `uv run pytest tests/test_openapi.py -q` → PASS.
- [ ] **Step 2:** README com as 6 rotas, os códigos (link para o desenho) e o 409. Item no `AGENTS.md`: "Perfil e dados de impacto (`adapters/rotas_perfil.py`, `adapters/rotas_impacto.py`): esquema fechado no domínio e nos `CHECK` da 0007 (mudou um, mude o outro; `test_migracoes` confere). `onboarding` nunca regride (SQL do upsert). Dados de impacto ficam fora do perfil, nunca vão aos agents, a logs nem ao Langfuse; só `perguntar` e `agentes_http` estão proibidos de importá-los (`test_impacto_privacidade`). Versão do consentimento em `domain/impacto.py`: mudou o texto, suba a versão."
- [ ] **Step 3:** suíte inteira e lint: `uv run pytest -q && uv run ruff check . && uv run ruff format --check .` → tudo verde.
- [ ] **Step 4: commit** — `docs: rotas do perfil e dos dados de impacto (#42)`.
- [ ] **Step 5:** PR para `staging`, título `feat: perfil da usuária e dados de impacto para o onboarding`, `Closes #42`, `Refs #40`, citando o PR do ADR-016 (artemishub_docs#86). Risco R3: plano de rollback (`alembic downgrade 0006` apaga as duas tabelas; sem outra dependência) e duas revisoras.
