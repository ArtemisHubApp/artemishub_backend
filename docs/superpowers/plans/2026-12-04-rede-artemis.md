# Rede Artemis (backend) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rotas `/v1/rede` para publicar (texto, tema e uma imagem opcional), listar com filtro e paginação, curtir, salvar, comentar e excluir o que é dela, tudo no Postgres do backend.

**Architecture:** Domínio em `domain/rede.py`; imagem validada pelos bytes e recodificada em WebP sem metadados em `adapters/imagem_da_rede.py` (Pillow); cinco tabelas com cascata a partir de `usuarias`; repositório SQL, serviço `application/rede.py` e rotas `adapters/rotas_rede.py`. Paginação com o cursor de `adapters/cursor.py`, como em conversas. Upload lido só em memória, como o currículo (`adapters/arquivo_enviado.py`).

**Tech Stack:** Python 3.12, FastAPI, SQLAlchemy async, Alembic, Postgres 16, Pillow (nova), pytest com testcontainers.

**Spec:** [artemishub_frontend/docs/superpowers/specs/2026-12-04-rede-artemis-design.md](https://github.com/ArtemisHubApp/artemishub_frontend/blob/feat/29-rede-artemis/docs/superpowers/specs/2026-12-04-rede-artemis-design.md) (seções "Contrato", "Imagem" e "Exclusão").

## Global Constraints

- Temas: `carreira`, `trocas`, `mentoria`.
- Texto da publicação: 1 a 1000 caracteres depois de juntar espaços em volta (quebras de linha internas ficam); comentário: 1 a 500; descrição da imagem: opcional, até 300. Caractere de controle (fora `\n`) é recusado.
- Imagem: até 5 MB enviados; PNG, JPEG ou WebP pelos primeiros bytes; até 25 milhões de pixels; rotação do EXIF aplicada; no máximo 2000 px no lado maior; guardada só recodificada em WebP sem metadados.
- 20 publicações por página, mais recentes primeiro; comentários mais antigos primeiro, até 200.
- Excluir o que não é dela responde 404, igual a não existir.
- `autora.apelido` = `usuarias.nome`; `autora.area` = rótulo da primeira área do perfil ou `null`. Nunca e-mail, cargo nem UF.
- Sessão em todas; `Origin` na escrita (middleware de sempre); `Cache-Control: no-store` em `/v1`.
- Nada da Rede vai aos agents, ao Langfuse nem aos logs.
- Os CHECK da migração são cópias das listas do domínio; `test_migracoes` confere.

## Review Focus

1. GIF ou SVG renomeado para `.png`, e um PNG de 1×1 com cabeçalho dizendo 30000×30000: 422, nunca 500 nem memória estourada.
2. Foto JPEG com GPS e orientação 6: a imagem servida não tem EXIF e sai na posição certa.
3. Bia tenta `DELETE` na publicação e no comentário da Ana: 404, e nada some.
4. Ana apaga a conta com comentário na publicação da Bia: o comentário some, a publicação da Bia fica.
5. Duas curtidas seguidas (duas abas): o total sobe uma vez.

---

### Task 1: Domínio, tabelas e migração

**Files:** Create `artemis_backend/domain/rede.py`, `migrations/versions/0009_rede.py` (se o backend#46 entrar antes, `down_revision` é a 0008 dele; senão, 0008 com `down_revision = "0007"`; ajuste ao abrir o PR), `tests/test_rede_dominio.py`. Modify `artemis_backend/adapters/tabelas.py`, `tests/test_migracoes.py`.

**Interfaces — Produces:**
- `TEMAS: tuple[str, ...]`, `TAMANHO_DA_PUBLICACAO = 1000`, `TAMANHO_DO_COMENTARIO = 500`, `TAMANHO_DA_DESCRICAO = 300`, `POR_PAGINA = 20`, `MAXIMO_DE_COMENTARIOS = 200`.
- `normalizar_texto(texto: str, maximo: int) -> str` (levanta `TextoInvalido`), `normalizar_descricao(texto: str | None) -> str | None`.
- Tabelas: `publicacoes` (`id` uuid, `usuaria_id` FK cascata, `tema` CHECK, `texto`, `criada_em`, índice `(criada_em desc, id)` e `(tema, criada_em desc)`); `imagens_da_rede` (`publicacao_id` PK/FK cascata, `conteudo` bytea, `descricao`, `largura`, `altura`); `comentarios_da_rede` (`id`, `publicacao_id` FK cascata, `usuaria_id` FK cascata, `texto`, `criado_em`); `curtidas_da_rede` e `salvas_da_rede` (PK `(publicacao_id, usuaria_id)`, ambas FK cascata, `criada_em`).

- [ ] **Step 1:** testes: `normalizar_texto("  oi\nvocê  ", 1000)` → `"oi\nvocê"`; vazio, só espaços, 1001 caracteres e `"\x07"` levantam `TextoInvalido`; `normalizar_descricao("  ")` → `None`; em `test_migracoes`: `test_checks_da_rede_batem_com_o_dominio`, `test_apagar_usuaria_apaga_o_que_ela_fez_na_rede` (publicação dela, comentário dela na publicação de outra, curtida e salva somem; a publicação da outra fica).
- [ ] **Step 2:** `uv run pytest -q tests/test_rede_dominio.py tests/test_migracoes.py` → FAIL.
- [ ] **Step 3:** implementar; a migração cria e o `downgrade` derruba as cinco tabelas.
- [ ] **Step 4:** → PASS, incluindo `test_migracao_sobe_desce_e_bate_com_os_modelos`.
- [ ] **Step 5:** commit `feat: domínio e tabelas da Rede Artemis`.

### Task 2: Imagem

**Files:** Create `artemis_backend/adapters/imagem_da_rede.py`, `tests/test_imagem_da_rede.py`, `tests/apoio/imagens.py` (gera as imagens de teste com o Pillow em memória: JPEG com GPS e orientação 6, PNG, WebP, GIF, PNG com cabeçalho de 30000×30000, bytes aleatórios). Modify `pyproject.toml` e `uv.lock` (`pillow`).

**Interfaces — Produces:** `ImagemRecusada(motivo: Literal["tamanho", "formato", "dimensoes"])`; `recodificar(dados: bytes) -> ImagemPronta(conteudo: bytes, largura: int, altura: int)`. Confere o tipo pelos primeiros bytes antes de abrir; `Image.MAX_IMAGE_PIXELS` não basta (ele só avisa abaixo do dobro): compare `largura * altura` com o limite logo depois do `Image.open`, antes do `load()`.

- [ ] **Step 1:** testes: cada formato aceito sai WebP; o JPEG com GPS sai sem EXIF (`Image.open(...).getexif()` vazio) e girado (largura e altura trocadas); 3000×1000 sai 2000×667; GIF e bytes aleatórios → `formato`; acima de 5 MB → `tamanho`; 30000×30000 → `dimensoes`, sem decodificar.
- [ ] **Step 2:** FAIL. **Step 3:** implementar. **Step 4:** PASS.
- [ ] **Step 5:** commit `feat: recodificação da imagem da Rede sem metadados`.

### Task 3: Repositório e serviço

**Files:** Create `artemis_backend/adapters/repositorio_rede.py`, `artemis_backend/application/rede.py`, `tests/test_rede_servico.py`. Modify `artemis_backend/application/portas.py`, `artemis_backend/main.py` (`app.state.rede`).

**Interfaces:**
- Consumes: Tasks 1 e 2.
- Produces: `ServicoRede` com `listar(usuaria_id, tema: str | None, salvas: bool, depois_de: PosicaoNaLista | None) -> PaginaDePublicacoes`, `publicar(usuaria_id, texto, tema, imagem: bytes | None, descricao: str | None) -> Publicacao`, `excluir(usuaria_id, publicacao_id)`, `curtir(usuaria_id, publicacao_id, ligar: bool) -> (curtidas, curtida)`, `salvar(usuaria_id, publicacao_id, ligar: bool) -> bool`, `comentarios(usuaria_id, publicacao_id)`, `comentar(usuaria_id, publicacao_id, texto)`, `excluir_comentario(usuaria_id, comentario_id)`, `imagem(publicacao_id) -> bytes`. `NaoEncontrada` para inexistente ou de outra. A área vem de um `JOIN` com `perfis` (primeiro item de `areas`) e o rótulo de um dicionário no domínio, cópia dos rótulos do onboarding.

- [ ] **Step 1:** teste de serviço com repositório falso: `publicar` com tema fora da lista levanta `TemaInvalido` sem gravar; com imagem, chama `recodificar` antes de gravar; `excluir` de outra levanta `NaoEncontrada`.
- [ ] **Step 2:** FAIL. **Step 3:** implementar; curtir e salvar com `INSERT ... ON CONFLICT DO NOTHING` e `DELETE`. **Step 4:** PASS.
- [ ] **Step 5:** commit `feat: repositório e serviço da Rede Artemis`.

### Task 4: Rotas, OpenAPI e docs

**Files:** Create `artemis_backend/adapters/esquemas_rede.py`, `artemis_backend/adapters/rotas_rede.py`, `tests/test_rede.py`, `tests/test_rede_imagem.py`. Modify `artemis_backend/main.py`, `artemis_backend/adapters/arquivo_enviado.py` (o limite vira parâmetro, para a Rede usar 5 MB sem mudar o do currículo), `contratos/openapi.json`, `tests/test_openapi.py`, `README.md`.

**Interfaces — Produces:** as rotas da tabela "Contrato" da spec; o `POST` de publicação é `multipart/form-data` com `texto`, `tema`, `imagem` e `descricao_da_imagem`; `imagem.url` = `/v1/rede/imagens/{id}`. Erros: `TextoInvalido`, `TemaInvalido` e `ImagemRecusada` → 422 com `detail` dizendo o campo e o motivo (`"imagem: tamanho"`); `NaoEncontrada` → 404.

- [ ] **Step 1: testes** em `tests/test_rede.py`:
  - feed vazio; publicar e ler; ordem mais recente primeiro; 21 publicações → 20 e `proximo`, e a segunda página traz 1;
  - filtro por tema; `salvas=true` só traz as salvas por quem pede; `tema` com `salvas` → 422;
  - `autora` traz apelido e área, e nunca `email`, `cargo` ou `uf` (confere as chaves); sem perfil, `area` é `null`;
  - `minha`, `curtida` e `salva` dependem de quem pede (Ana curte; Bia vê `curtida: false` e o total 1);
  - curtir duas vezes conta uma; descurtir;
  - comentar, listar (ordem), excluir o próprio; Bia excluindo o da Ana → 404;
  - Bia excluindo a publicação da Ana → 404 e a publicação continua; Ana exclui e os comentários, curtidas e salvas somem;
  - texto com `<script>` volta igual (o escape é do frontend);
  - sem sessão → 401; escrita sem `Origin` → 403.
  - em `tests/test_rede_imagem.py`: publicar com o JPEG com GPS e baixar a imagem: `image/webp`, `nosniff`, sem EXIF; GIF renomeado → 422 `imagem: formato`; 6 MB → 422 `imagem: tamanho`; sem descrição → `descricao: null`.
- [ ] **Step 2:** FAIL (404). **Step 3:** implementar; `uv run python -m ferramentas.exportar_openapi`; rotas em `ERROS` do `test_openapi`; README: seção "Rede Artemis", com a imagem e a dependência nova.
- [ ] **Step 4:** `uv run pytest -q` (Docker ligado) e `uv run ruff check . && uv run ruff format --check .` → limpos.
- [ ] **Step 5:** commit `feat: rotas da Rede Artemis`.
