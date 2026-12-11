# 🌙 Artemis — Backend

### API da plataforma Artemis 💜

Este repositório contém a **API** do Artemis: a camada que conecta a interface web aos agentes de IA e à base de conhecimento, além de cuidar das regras de negócio, da autenticação e da persistência dos dados.

> 🚧 **Em desenvolvimento.** Hoje existem `GET /health`, o cadastro com consentimento (`POST /v1/auth/cadastro`), o login (`POST /v1/auth/login`), o banco Postgres (tabelas `usuarias`, `conversas` e `mensagens`), as migrações e as rotas de conversas (criar, listar, abrir, apagar uma ou todas e perguntar), todas protegidas por sessão (token ou cookie). A pergunta chama o serviço de agentes por HTTP, pelo contrato v1; o servidor real é a [artemishub_agents#36](https://github.com/ArtemisHubApp/artemishub_agents/issues/36) e nos testes os agentes são simulados. Também existem `GET /v1/consentimento`, a troca do nome (`PATCH /v1/conta`) e a exclusão da conta (`DELETE /v1/conta`). O texto do consentimento ainda precisa ser revisado pela equipe no ADR de LGPD. O compose com Postgres e backend é a [backend#11](https://github.com/ArtemisHubApp/artemishub_backend/issues/11) e ainda não existe.

## 🎯 Responsabilidades

- 🔐 **Autenticação e contas:** cadastro, login e gestão do perfil da usuária.
- 📄 **Upload de currículo e documentos:** recebimento e armazenamento seguro dos arquivos enviados.
- 🤖 **Orquestração das chamadas de IA:** encaminhar as solicitações ao `artemishub_agents` e devolver respostas com as fontes citadas.
- 💾 **Persistência:** histórico de conversas, análises de perfil e simulações de negociação.
- 🛡️ **Privacidade e segurança:** proteção de dados pessoais (LGPD), validação de entrada e controle de acesso.

## 🔌 Integrações

```mermaid
flowchart LR
    FE[artemishub_frontend] -->|HTTP / JSON| BE[artemishub_backend]
    BE --> DB[(Banco de dados)]
    BE --> AG[artemishub_agents]
    AG --> RAG[artemishub_rag]
```

## 🧰 Stack

Python 3.12, [uv](https://docs.astral.sh/uv/), FastAPI, SQLAlchemy 2 (async) com asyncpg, Alembic e Postgres 16. Pillow para recodificar as imagens da Rede. Testes com pytest e testcontainers. O código segue camadas `domain`, `application` e `adapters`, com as dependências apontando para dentro. As decisões ficam como ADR no [artemishub_docs](https://github.com/ArtemisHubApp/artemishub_docs).

## ▶️ Como executar

1. Instale as dependências: `uv sync`.
2. Suba um Postgres local (só para desenvolvimento; troque a senha):

   ```bash
   docker run --name artemis-postgres -e POSTGRES_USER=artemis -e POSTGRES_PASSWORD=<senha> \
     -e POSTGRES_DB=artemis -p 5432:5432 -d postgres:16
   ```

3. Copie `.env.example` para `.env` e preencha as variáveis: `DATABASE_URL`, `ARTEMIS_JWT_SEGREDO`, `ARTEMIS_AGENTS_URL`, `ARTEMIS_AGENTS_TOKEN`, `ARTEMIS_ORIGEM` e `ARTEMIS_COOKIE_SEGURO` (veja [Sessão no navegador](#sessão-no-navegador)). `ARTEMIS_JWT_SEGREDO` e `ARTEMIS_AGENTS_TOKEN` vêm vazios no `.env.example` de propósito: gere o segredo (`openssl rand -base64 48`, ou `python -c "import secrets; print(secrets.token_urlsafe(48))"` no Windows) e peça o token dos agentes à equipe. A API não sobe sem `ARTEMIS_JWT_SEGREDO`, que precisa ter pelo menos 32 bytes. Na `DATABASE_URL`, a `<senha>` é a mesma `POSTGRES_PASSWORD` do passo 2. Nunca commite o `.env`.
4. Aplique as migrações: `uv run --env-file .env alembic upgrade head`.
5. Inicie a API: `uv run --env-file .env uvicorn artemis_backend.main:app_de_ambiente --factory`. Teste em `http://localhost:8000/health`.

### Rotas de autenticação

| Rota | Corpo | Resposta |
|---|---|---|
| `POST /v1/auth/cadastro` | `nome` (como a usuária quer ser chamada, só o primeiro nome ou apelido; 1 a 40 caracteres), `email`, `senha` (8 a 128 caracteres), `consentimento` (precisa ser o booleano `true`) | 201 com `{"id": ...}`; 409 se o e-mail já existe; 422 se algo for inválido |
| `POST /v1/auth/login` | `email`, `senha` | 200 com `{"token": ..., "tipo": "bearer"}` (JWT de 60 minutos, sem refresh) e o cookie de sessão; 401 para senha errada ou e-mail sem conta, com a mesma resposta |
| `POST /v1/auth/sair` | nenhum | 204 e apaga o cookie; também 204 sem sessão. Não invalida um token já copiado |

No cadastro e no login, se o cabeçalho `Origin` vier, precisa ser igual a `ARTEMIS_ORIGEM`; senão, 403.

O e-mail é normalizado (espaços e maiúsculas) no cadastro e no login. O nome é como a usuária quer ser chamada (só o primeiro nome ou apelido, nunca o nome completo): aceita qualquer letra (acentos, nome social), perde os espaços das pontas, reduz os repetidos a um e não pode ter caractere de controle; 1 a 40 caracteres depois disso (a contagem é em pontos de código Unicode, depois de normalizar em NFC: um emoji pode valer mais de 1; caracteres invisíveis e nome sem letra, número ou símbolo são recusados), senão 422 sem repetir o que veio. Contas anteriores à migração 0004 ficaram com o nome provisório `Usuária`. O nome ainda não vai para os agentes (entra com o contrato da agents#36); nunca vai para os logs. O texto do consentimento já avisa que ele será enviado ao Gemini. A senha é guardada com argon2. As respostas 422 não repetem o que foi enviado. O cadastro repetido usa `INSERT ... ON CONFLICT DO NOTHING`, para o e-mail não aparecer no log do Postgres.

### Sessão no navegador

O login grava o cookie `artemis_sessao` (`HttpOnly`, `Secure`, `SameSite=Strict`, `Path=/`, 60 minutos), com o mesmo token do corpo. O frontend e a API ficam no mesmo endereço, sem CORS: em desenvolvimento, o Vite (`http://localhost:5173`) repassa `/v1` à API.

- As rotas protegidas aceitam `Authorization: Bearer <token>` ou o cookie. Com qualquer `Authorization`, mesmo inválido, o cookie é ignorado. `Authorization` ou cookie de sessão repetidos respondem 401.
- Com o cookie, todo método que não seja GET, HEAD ou OPTIONS exige `Origin` igual a `ARTEMIS_ORIGEM`; senão, 403 com `{"detail": "Origem não permitida"}`, antes de conferir a sessão. Sair com o cookie exige `Origin` mesmo com `Authorization`.
- As respostas de `/v1` levam `Cache-Control: no-store`.

| Variável | Valor |
|---|---|
| `ARTEMIS_ORIGEM` | obrigatória: `esquema://host[:porta]`, como o navegador escreve (minúsculas, sem a porta padrão, sem caminho nem barra no fim). `https`, exceto em `localhost` e `127.0.0.1` |
| `ARTEMIS_COOKIE_SEGURO` | `true` (padrão) ou `false`; `false` só com `ARTEMIS_ORIGEM` em `http` local |

A API não sobe com um valor fora disso.

### Conta e consentimento

| Rota | Resposta |
|---|---|
| `GET /v1/consentimento` | 200 com `{"texto": ...}`. Pública, para ser lida antes do cadastro. O texto diz o que vai para o Google Gemini (as perguntas) e para o Langfuse (perguntas, respostas, informações tiradas delas, identificador da conversa e o código da conta, sem e-mail), e que o nome poderá ser enviado aos dois |
| `GET /v1/conta` | Exige sessão. 200 com `{"id": ..., "nome": ..., "email": ...}` da própria usuária; 401 sem sessão válida |
| `PATCH /v1/conta` | Exige sessão (com cookie, `Origin` igual a `ARTEMIS_ORIGEM`, senão 403). Corpo `{"nome": ...}` com as mesmas regras do cadastro; 200 com a conta; 422 se o nome for inválido. Só muda a conta da dona do token; `id` e e-mail do corpo são ignorados |
| `DELETE /v1/conta` | Exige sessão. 204 e apaga a conta, as conversas, as mensagens e o cookie, sem volta; 401 sem sessão válida, inclusive numa segunda exclusão da mesma conta. O e-mail pode ser cadastrado de novo, sem as conversas antigas |

**O que a exclusão não apaga:** os traces do Langfuse permanecem, e o texto do consentimento diz isso. O texto é provisório: a equipe o revisa no ADR de LGPD. Depois da exclusão, o token continua assinado, mas responde 401 em todas as rotas.

### Rotas de conversas

Exigem sessão, por `Authorization: Bearer <token>` ou cookie (401 sem sessão válida). Cada usuária só enxerga as próprias conversas: a de outra usuária responde 404, igual a uma que não existe.

| Rota | Resposta |
|---|---|
| `POST /v1/conversas` | 201 com a conversa vazia: `id`, `titulo` (nulo até a primeira pergunta), `criada_em`, `atualizada_em` |
| `GET /v1/conversas?limite=50&cursor=...` | 200 com `{"itens": [...], "proximo": ...}`, da mais recente para a mais antiga (por `atualizada_em`). `limite` de 1 a 100 (padrão 50); `proximo` é o `cursor` da página seguinte, ou nulo na última; 422 para limite ou cursor inválido. Nenhuma conversa se repete; uma atualizada entre duas páginas sobe para o topo e não aparece nas páginas seguintes |
| `DELETE /v1/conversas` | 204 e apaga todas as conversas da usuária, sem volta; 204 também se não há nenhuma. Uma pergunta em andamento recebe 404 |
| `GET /v1/conversas/{id}` | 200 com a conversa e `mensagens` em ordem cronológica (`id`, `papel`, `texto`, `criada_em`, `aprovada`, `bloqueada`, `pergunta_id`); 404; 422 se o id não for um UUID |
| `DELETE /v1/conversas/{id}` | 204 e apaga as mensagens, sem volta; 404 se não existe ou já foi apagada |
| `POST /v1/conversas/{id}/mensagens` | corpo `{"pergunta": "..."}` (até 1.000 caracteres, com espaços das pontas removidos ao guardar); 201 com `pergunta` e `resposta`, cada uma com os campos das mensagens acima; 404 (também se a conversa for apagada durante a resposta); 409 com `{"detail": ..., "codigo": ...}`: `ocupada` se já há uma pergunta em andamento (a nova não é gravada) ou `expirada` se ela passou de 60 s e outra tomou o lugar (a pergunta fica no histórico, a resposta é descartada); 422 para pergunta vazia, longa ou com caractere inválido |

A Artemis recebe até 3 trocas anteriores aprovadas da mesma conversa, a lembrança guardada, o id da conversa e a `usuaria_ref`, nunca o e-mail nem o id da usuária. A `usuaria_ref` é um pseudônimo (HMAC do id, com chave derivada de `ARTEMIS_JWT_SEGREDO`) que os agents usam como `user_id` no Langfuse; trocar o segredo troca o pseudônimo. Se os agentes falharem ou passarem de 60 s no total, a resposta é 201 com "Não consegui responder agora, tente de novo" e `aprovada` falso, sem nova tentativa. A trava da conversa expira em 60 s, então uma queda da API não a deixa presa. O contrato com os agentes fica em [contratos/responder.v1.schema.json](contratos/responder.v1.schema.json).

Se o banco recusar, cair ou não responder (5 s para conectar, 10 s por comando), a API responde 503.

As datas saem em UTC (`...Z`). Endereço com barra no fim responde 404, sem redirecionar.

### Currículo (envio por PDF ou foto)

| Rota | O que faz |
|---|---|
| `POST /v1/curriculo/leitura` | `multipart`, campo `arquivo` (PDF, JPEG ou PNG, até 10 MB; PDF até 5 páginas). Devolve `{texto, origem, modelo, trechos}` para conferir; nada é gravado. 413, 415 (tipo ou ilegível), 503 (leitor ocupado ou fora) |
| `PUT /v1/curriculo` | `{texto, origem, modelo, retirar}`. Guarda o texto sem e-mail, telefone, CPF e CEP e sem os trechos de `retirar` (até 20) |
| `GET /v1/curriculo` | O currículo guardado, ou 404 |
| `DELETE /v1/curriculo` | Apaga |

**No chat.** O currículo vale no mesmo chat, sem tipo de conversa:

- Conversa criada quando já há currículo guardado nasce com `usa_curriculo: true`; as anteriores continuam `false`.
- `PATCH /v1/conversas/{id}` com `{"usa_curriculo": true|false}` liga ou desliga (409 ao ligar sem currículo). Não muda a ordem da lista.
- Depois de salvar um currículo enviado pelo clipe, o frontend liga a conversa atual com esse `PATCH`.
- A tela mostra o aviso "usando seu currículo" quando `usa_curriculo` é `true`.
- Apagar o currículo desliga todas as conversas.

O frontend deve mandar em `retirar` os trechos de e-mail, telefone, CPF e CEP que a leitura marcou: o OCR de foto às vezes lê o e-mail de um jeito que a máscara não reconhece inteiro.

Para ler de verdade é preciso o serviço `leitor` do `artemishub_agents` (`ARTEMIS_LEITOR_URL` e `ARTEMIS_LEITOR_TOKEN`), a partir de um clone dele:

```bash
docker build -f leitor.Dockerfile -t artemis-leitor .
docker run --rm -e ARTEMIS_LEITOR_TOKEN=<o mesmo do .env> -p 127.0.0.1:8002:8000 artemis-leitor
```

### Salários & Mercado

Faixa salarial da RAIS 2025 para a tela Salários & Mercado. As rotas exigem sessão e repassam a consulta aos agents (`ARTEMIS_AGENTS_URL`, mesmo token), pelo contrato [contratos/mercado.v1.schema.json](contratos/mercado.v1.schema.json), cópia do que está no `artemishub_agents`. Nada é gravado, e o salário da usuária não passa por aqui: a comparação acontece no app.

| Rota | O que faz |
|---|---|
| `GET /v1/mercado/ocupacoes?termo=` | Até 5 ocupações da CBO parecidas com o termo (2 a 60 caracteres), com a família usada na faixa |
| `GET /v1/mercado/faixa?cbo_familia=&uf=` | P25, mediana e P75 por sexo (`todos`, `feminino`, `masculino`; recorte com menos de 30 vínculos fica nulo), a UF usada (cai para `BR` quando a UF tem poucos vínculos), a fonte e os avisos. 422 para família fora de 4 dígitos ou UF fora da lista; 503 com `Retry-After` se os agents não responderem em 10 s ou responderem fora do contrato |

### Perfil e dados de impacto (onboarding)

| Rota | O que faz |
|---|---|
| `GET /v1/perfil` | O perfil: `situacao` e `areas` (listas), `formacao`, `cargo`, `experiencia`, `uf`, `alvo`, `onboarding` e `atualizado_em`. Sem perfil, tudo nulo ou vazio (nunca 404); `onboarding: null` quer dizer que ela ainda não viu o fluxo |
| `PUT /v1/perfil` | O perfil inteiro (campo ausente vira nulo ou vazio). 422 para código fora da lista, área repetida ou mais de 3, cargo vazio de controle ou acima de 80 caracteres. `onboarding` nunca volta atrás (nulo → `dispensado` → `concluido`): mandar um valor anterior mantém o guardado |
| `DELETE /v1/perfil` | Apaga as respostas e deixa `onboarding: "concluido"`, para o fluxo não voltar |
| `GET /v1/dados-de-impacto` | `{compartilhado, faixa_idade, cor_raca, genero, consentiu_em, consentimento: {versao, texto}}`; a tela mostra o texto vigente |
| `PUT /v1/dados-de-impacto` | `{faixa_idade, cor_raca, genero, consentimento_versao}`. 422 se os três vierem nulos; 409 `consentimento_desatualizado` se a versão não for a vigente (o texto mudou: releia e peça de novo) |
| `DELETE /v1/dados-de-impacto` | Apaga (retira o consentimento) |

Os códigos de cada campo estão no [desenho](docs/superpowers/specs/2026-12-03-perfil-e-dados-de-impacto-design.md) e em `domain/perfil.py` e `domain/impacto.py`. Os dados de impacto (idade, cor ou raça, gênero) ficam numa tabela separada do perfil, com consentimento próprio, e nunca vão para os agents nem para logs ([ADR-016](https://artemishubapp.github.io/artemishub_docs/adr/016-perfil-e-dados-de-impacto/)).

### Rede Artemis

O espaço de troca entre as usuárias: publicação com texto (até 1000 caracteres), tema (`carreira`, `trocas` ou `mentoria`) e uma imagem opcional, mais curtidas, salvas e comentários (até 500 caracteres). Tudo fica no Postgres do backend e é apagado em cascata com a conta. Nada da Rede vai aos agents, ao Langfuse nem aos logs. A autora aparece só pelo apelido (o nome da conta) e pela primeira área do perfil, nunca por e-mail, cargo ou UF.

| Rota | O que faz |
|---|---|
| `GET /v1/rede/publicacoes?tema=&salvas=&busca=&cursor=` | 20 por página, mais recentes primeiro, com `proximo` para a página seguinte. `salvas=true` traz só as salvas por ela (não combina com `tema`: 422). `busca` (até 100 caracteres) procura no texto, sem diferenciar maiúsculas nem acentos (`salario` acha `Salário`, pela extensão `unaccent`), e combina com `tema` ou `salvas`; caractere de controle: 422 |
| `POST /v1/rede/publicacoes` | `multipart/form-data` com `texto`, `tema`, `imagem` (opcional) e `descricao_da_imagem` (opcional, até 300). 422 com `detail` dizendo o campo e o motivo, por exemplo `imagem: tamanho` |
| `DELETE /v1/rede/publicacoes/{id}` | Exclui a dela, com os comentários, curtidas e salvas. A de outra responde 404, igual a não existir |
| `PUT` e `DELETE /v1/rede/publicacoes/{id}/curtida` | `{curtidas, curtida}`; curtir duas vezes conta uma |
| `PUT` e `DELETE /v1/rede/publicacoes/{id}/salva` | `{salva}` |
| `GET` e `POST /v1/rede/publicacoes/{id}/comentarios` | Os comentários, mais antigos primeiro (até 200); comentar com `{"texto": ...}`. Com 200 comentários, a publicação recusa mais um (422, `limite_de_comentarios`) |
| `DELETE /v1/rede/comentarios/{id}` | Exclui o comentário dela; o de outra responde 404 |
| `GET /v1/rede/imagens/{id}` | A imagem, sempre `image/webp`, com `X-Content-Type-Options: nosniff` |

**Imagem.** PNG, JPEG ou WebP, conferidos pelos primeiros bytes (a extensão não vale), até 5 MB e 25 milhões de pixels. O backend aplica a rotação do EXIF, reduz o lado maior para 2000 px e guarda só a imagem recodificada em WebP, sem metadados (GPS, câmera, data). O arquivo enviado é lido só em memória e nunca é guardado. O texto volta como foi escrito: quem mostra escapa o HTML. Moderação, denúncia e bloqueio ainda não existem ([desenho](https://github.com/ArtemisHubApp/artemishub_frontend/blob/staging/docs/superpowers/specs/2026-12-04-rede-artemis-design.md)).

### Plano do Início (RF-16)

| Rota | O que faz |
|---|---|
| `GET /v1/plano` | `{etapas: [{alvo, etapa, estado, atualizado_em}]}`, só as etapas com estado guardado, por alvo e na ordem do roadmap. Etapa ausente vale `nao_iniciada` |
| `PUT /v1/plano/{alvo}/{etapa}` | `{estado}` (`nao_iniciada`, `em_andamento` ou `concluida`); grava e devolve a etapa. 422 para alvo, etapa ou estado fora da lista, etapa de outro alvo ou campo extra |

Etapas por alvo: `valor` = `faixa`, `argumentos`, `treino`; `oportunidade` = `curriculo`, `bolsas`, `candidatura`; `proximo_passo` = `destino`, `caminhos`, `primeiro_passo` (`domain/plano.py` e `CHECK` da migração 0008). Trocar de alvo não apaga o progresso do anterior. Apagar o perfil não apaga as etapas; apagar a conta apaga. Só guarda códigos fechados e a data: nenhum dado pessoal novo.

### Agentes simulados e OpenAPI, para o frontend

Para desenvolver sem o serviço real, ponha no `.env` `ARTEMIS_AGENTS_URL=http://127.0.0.1:8001` e qualquer valor em `ARTEMIS_AGENTS_TOKEN`, e rode em dois terminais:

```bash
uv run --env-file .env python -m ferramentas.agentes_simulados --porta 8001
uv run --env-file .env uvicorn artemis_backend.main:app_de_ambiente --factory
```

Com o serviço real (`artemishub_agents`, API na porta 8011), o `ARTEMIS_AGENTS_TOKEN` precisa ser o mesmo dos agents e ter 16 caracteres ou mais.

O simulador só atende em 127.0.0.1, exige o token e começa toda resposta com "[SIMULADO]". Um trecho na pergunta escolhe o modo: `#lento` (5 s), `#erro` (500), `#bloqueada` e `#escopo`. Fica fora do pacote de produção.

O frontend gera os tipos de [contratos/openapi.json](contratos/openapi.json). Mudou uma rota? Rode `uv run python -m ferramentas.exportar_openapi` e commite o arquivo; um teste confere.

**Extensão `unaccent`.** A migração 0009 faz `CREATE EXTENSION unaccent`, para a busca da Rede ignorar acentos. No Azure Database for PostgreSQL, antes de aplicá-la inclua `UNACCENT` no parâmetro de servidor `azure.extensions` (portal ou `az postgres flexible-server parameter set`); sem isso a migração falha. Confira com `SHOW azure.extensions;`. No Postgres do compose e do CI ela já vem.

Nova migração: `uv run --env-file .env alembic revision --autogenerate -m "<descrição>"` e revise o arquivo gerado.

### Imagem Docker e GHCR

O [Dockerfile](Dockerfile) empacota a API (sem `ferramentas/` nem `tests/`) com `uv sync --locked --no-dev` e usuário não-root `artemis`:

```bash
docker build -t artemis-backend .
docker run --rm --env-file .env -p 8000:8000 artemis-backend
docker run --rm --env-file .env artemis-backend alembic upgrade head
```

No `push` para `main`, pelo workflow `Release` (com tags `X.Y.Z` e `X.Y`) ou por `workflow_dispatch`, [.github/workflows/image.yml](.github/workflows/image.yml) publica `ghcr.io/artemishubapp/artemis-backend` (`linux/amd64`). Em `pull_request`, o workflow apenas valida o build sem publicar.

## 🧪 Testes

`uv run pytest -q`. Os testes sobem um Postgres 16 descartável com testcontainers, então **o Docker precisa estar rodando**. Antes do PR: `uv run ruff check . && uv run ruff format --check . && uv lock --check`.

## 📋 Contribuindo

As tarefas são acompanhadas no [kanban do projeto](https://github.com/orgs/ArtemisHubApp/projects). Ao abrir um PR, inclua `Closes #<número>` na descrição para que a issue seja movida automaticamente.

## 🗂️ Repositórios do projeto

| Repositório | Responsabilidade |
|---|---|
| [artemishub_docs](https://github.com/ArtemisHubApp/artemishub_docs) | Documentação, decisões de arquitetura e kanban do projeto |
| [artemishub_frontend](https://github.com/ArtemisHubApp/artemishub_frontend) | Interface web da plataforma |
| [artemishub_backend](https://github.com/ArtemisHubApp/artemishub_backend) | API, regras de negócio, autenticação e persistência |
| [artemishub_agents](https://github.com/ArtemisHubApp/artemishub_agents) | Sistema multiagentes LLM, multimodalidade e modelos de ML |
| [artemishub_rag](https://github.com/ArtemisHubApp/artemishub_rag) | Base de conhecimento, indexação e recuperação com citações |

## 👩‍💻 Nossa equipe

Desenvolvido pelo **Grupo 11**. Todas somos **AI Builders**, cada uma com uma frente principal de atuação:

<table>
  <tr>
    <td align="center">
      <a href="https://github.com/CamilaSilvaC">
        <img src="https://github.com/CamilaSilvaC.png" width="90" alt="Camila"/><br/>
        <b>Camila</b>
      </a>
      <br/><sub>Engenharia de Dados · DevOps</sub>
    </td>
    <td align="center">
      <a href="https://github.com/AmandaElisa">
        <img src="https://github.com/AmandaElisa.png" width="90" alt="Amanda"/><br/>
        <b>Amanda</b>
      </a>
      <br/><sub>Fullstack</sub>
    </td>
    <td align="center">
      <a href="https://github.com/anajbsouza">
        <img src="https://github.com/anajbsouza.png" width="90" alt="Ana Julia"/><br/>
        <b>Ana Julia</b>
      </a>
      <br/><sub>Ciência de Dados · Engenharia de Dados</sub>
    </td>
    <td align="center">
      <a href="https://github.com/eduardaoliveirazorg-jpg">
        <img src="https://github.com/eduardaoliveirazorg-jpg.png" width="90" alt="Eduarda"/><br/>
        <b>Eduarda</b>
      </a>
      <br/><sub>Ciência de Dados · Arquitetura de Software</sub>
    </td>
  </tr>
</table>

---

<p align="center">
  <i>Artemis — Mais conhecimento, confiança e oportunidades para mulheres em STEM.</i> 💜
</p>

## Coleta de oportunidades

Com Docker Linux em execução, rode da raiz:

```sh
uv run --locked python -m ferramentas.harness_oportunidades
```

A harness constrói a imagem do Airflow, migra um PostgreSQL 16 descartável e
chama a DAG com fixtures de Vagas e Academia. Ela confere dados no banco e
na API e grava `relatorio-oportunidades.json`. A rede de teste da DAG é interna.

O workflow **Oportunidades** agenda a DAG diariamente às 06:00 em
`America/Sao_Paulo` e oferece disparo manual. O modo manual padrão roda a
harness. Para publicação, as migrações 0011, 0012 e 0013 precisam estar aplicadas
e cada fonte autorizada marcada em `config/oportunidades.json`. Defina
`ARTEMIS_PUBLICAR_OPORTUNIDADES=true` como variável do repositório ou da
organização com acesso a este repositório. O `if` do job é avaliado antes de
entrar no environment. O secret `OPORTUNIDADES_DATABASE_URL` fica no environment
`oportunidades` e fornece o acesso do job ao banco; `GITHUB_TOKEN` é repassado
para ampliar a cota das comunidades GitHub. As 43 fontes configuradas (34
Greenhouse, 6 Lever e 3 comunidades no GitHub via adaptador `github_issues`)
estão habilitadas (`"publicada": true`), e a publicação real passa a ocorrer
quando `ARTEMIS_PUBLICAR_OPORTUNIDADES=true` após a aplicação das migrações em
produção. As contagens ficam no resumo da execução. A falha de uma fonte não
desfaz o resultado das demais.

As rotas autenticadas `GET /v1/oportunidades` e `PUT` e `DELETE
/v1/oportunidades/{id}/salva` seguem o OpenAPI. Academia usa `gratuito`
e `formato`. A coleta arquiva pela segunda ausência em snapshots completos,
por expiração temporal configurada em feeds limitados (`expiracao_dias`)
ou pelo encerramento informado, mantendo os vínculos de salvas.

A DAG também consulta os catálogos públicos do Microsoft Learn e do Curso em
Vídeo. Cada fonte publica separadamente. A retirada de um item de uma dessas
listagens não avança contadores de ausência.
O workflow também passa `ARTEMIS_ACADEMIA` com o caminho de
`config/academia.json`. Os dois métodos compartilham a identidade dos cursos
por URL oficial para evitar duplicatas na API.

O [registro de fontes e métricas](docs/fontes-oportunidades.md) descreve Greenhouse, Lever, comunidades GitHub, a investigação e pendências de Gupy, Adzuna e Jooble e a medição de vagas únicas. As migrações 0012 e 0013 agrupam identidades verificáveis (URL canônica e ID no quadro ATS), preferem o link oficial na API e preservam observações e salvas. Enquanto a publicação estiver desabilitada, o agendamento diário valida as fixtures.
