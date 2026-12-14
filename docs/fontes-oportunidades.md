# Fontes de oportunidades

Data da conferência: 10/12/2026. Todas as 43 fontes externas configuradas em `config/oportunidades.json` (34 Greenhouse, 6 Lever e 3 comunidades GitHub) estão habilitadas com `"publicada": true`, com `GITHUB_TOKEN` repassado pelo workflow `oportunidades.yml` para as comunidades GitHub. Gupy, Adzuna e Jooble permanecem fora da configuração aguardando acesso/termos. A Academia consulta fontes públicas e importa a curadoria na mesma execução da DAG.

## Matriz completa de fontes configuradas

Legenda de contratos e limites:

- **Campos GH (`greenhouse`):** `id`, `title`, `absolute_url`, `location.name`, `content` (nulo ou HTML), `first_published`, `application_deadline`, `internal_job_id`, `status`, `meta.total` (`GET https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true`). Sem CBO e frequentemente sem `application_deadline`.
- **Campos LV (`lever`):** `id`, `text`, `hostedUrl`, `categories.location`, `categories.allLocations`, `country`, `workplaceType`, `descriptionPlain`, `createdAt` (`GET https://api.lever.co/v0/postings/{board}?mode=json&skip={n}&limit=100`). Paginação limitada a 100 itens por página; sem CBO nem `application_deadline`.
- **Campos GI (`github_issues`):** `number`, `state`, `title`, `body`, `created_at`, `labels`, `pull_request` (`GET https://api.github.com/repos/{repositorio}/issues?state=open&per_page=100&page={p}`). Sujeito a cota REST sem token (~60 req/h por IP; 5.000 req/h com `GITHUB_TOKEN`), `teto=100` e `expiracao_dias=30` (feed limitado; nunca avança `ausencias`). Sem CBO nem `application_deadline`.

| Chave | Empresa / Canal | Setor / Foco | Adaptador e Identificador | URL oficial | Endpoint | Vagas elegíveis BR observadas (10/12/2026) | Expiração / Limites | Situação de autorização |
|---|---|---|---|---|---|---|---|---|
| `quintoandar` | QuintoAndar | PropTech | GH `quintoandar` | [job-boards.greenhouse.io/quintoandar](https://job-boards.greenhouse.io/quintoandar) | `.../boards/quintoandar/jobs?content=true` | 20 de 90 | Snapshot completo; 2ª ausência arquiva | Habilitada (quadro público) |
| `wellhub` | Wellhub | Wellness / HRTech | GH `gympass` | [job-boards.greenhouse.io/gympass](https://job-boards.greenhouse.io/gympass) | `.../boards/gympass/jobs?content=true` | 15 de 79 | Snapshot completo; 2ª ausência arquiva | Habilitada (quadro público) |
| `brex` | Brex | Fintech | GH `brex` | [job-boards.greenhouse.io/brex](https://job-boards.greenhouse.io/brex) | `.../boards/brex/jobs?content=true` | 7 de 271 | Snapshot completo; 2ª ausência arquiva | Habilitada (quadro público) |
| `sumup` | SumUp | Fintech | GH `sumup` | [job-boards.greenhouse.io/sumup](https://job-boards.greenhouse.io/sumup) | `.../boards/sumup/jobs?content=true` | 4 de 348 | Snapshot completo; 2ª ausência arquiva | Habilitada (quadro público) |
| `vtex` | VTEX | E-commerce / SaaS | GH `vtex` | [job-boards.greenhouse.io/vtex](https://job-boards.greenhouse.io/vtex) | `.../boards/vtex/jobs?content=true` | 10 de 29 | Snapshot completo; 2ª ausência arquiva | Habilitada (quadro público) |
| `ebury` | Ebury | Fintech | GH `ebury` | [job-boards.greenhouse.io/ebury](https://job-boards.greenhouse.io/ebury) | `.../boards/ebury/jobs?content=true` | 2 de 178 | Snapshot completo; 2ª ausência arquiva | Habilitada (quadro público) |
| `datadog` | Datadog | Observability / Cloud | GH `datadog` | [job-boards.greenhouse.io/datadog](https://job-boards.greenhouse.io/datadog) | `.../boards/datadog/jobs?content=true` | 3 de 387 | Snapshot completo; 2ª ausência arquiva | Habilitada (quadro público) |
| `inter` | Banco Inter | Banco / Fintech | GH `inter` | [boards.greenhouse.io/inter](https://boards.greenhouse.io/inter) | `.../boards/inter/jobs?content=true` | 41 de 82 | Snapshot completo; URLs trazem `?gh_jid=` | Habilitada (quadro público) |
| `c6bank` | C6 Bank | Banco / Fintech | GH `c6bank` | [job-boards.greenhouse.io/c6bank](https://job-boards.greenhouse.io/c6bank) | `.../boards/c6bank/jobs?content=true` | 30 de 171 | Snapshot completo; 2ª ausência arquiva | Habilitada (quadro público) |
| `abinbev` | AB InBev | Indústria / Bebidas | GH `abinbev` | [job-boards.greenhouse.io/abinbev](https://job-boards.greenhouse.io/abinbev) | `.../boards/abinbev/jobs?content=true` | 21 de 46 | Snapshot completo; 2ª ausência arquiva | Habilitada (quadro público) |
| `clara` | Clara | Fintech B2B | GH `clara` | [job-boards.greenhouse.io/clara](https://job-boards.greenhouse.io/clara) | `.../boards/clara/jobs?content=true` | 13 de 124 | Snapshot completo; locais multi-país LATAM | Habilitada (quadro público) |
| `ifood` | iFood | FoodTech / Logística | GH `ifoodcarreiras` | [job-boards.greenhouse.io/ifoodcarreiras](https://job-boards.greenhouse.io/ifoodcarreiras) | `.../boards/ifoodcarreiras/jobs?content=true` | 16 de 76 (inclui 1 afirmativa explícita) | Snapshot completo; 2ª afirmativa sem `"Brasil"` no local fica fora | Habilitada (quadro público) |
| `sezzle` | Sezzle | Fintech / Pagamentos | GH `sezzle` | [job-boards.greenhouse.io/sezzle](https://job-boards.greenhouse.io/sezzle) | `.../boards/sezzle/jobs?content=true` | 14 de 165 | Snapshot completo; 2ª ausência arquiva | Habilitada (quadro público) |
| `agibank` | Agibank | Banco / Fintech | GH `agibank` | [job-boards.greenhouse.io/agibank](https://job-boards.greenhouse.io/agibank) | `.../boards/agibank/jobs?content=true` | 9 de 105 | Snapshot completo; vagas multi-estado ficam sem UF | Habilitada (quadro público) |
| `xpinc` | XP Inc. | Investimentos / Fintech | GH `xpinc` | [job-boards.greenhouse.io/xpinc](https://job-boards.greenhouse.io/xpinc) | `.../boards/xpinc/jobs?content=true` | 8 de 107 | Snapshot completo; 2ª ausência arquiva | Habilitada (quadro público) |
| `ebanx` | EBANX | Pagamentos | GH `ebanx` | [job-boards.greenhouse.io/ebanx](https://job-boards.greenhouse.io/ebanx) | `.../boards/ebanx/jobs?content=true` | 5 de 43 | Snapshot completo; Curitiba e São Paulo | Habilitada (quadro público) |
| `databricks` | Databricks | Dados / IA / Cloud | GH `databricks` | [job-boards.greenhouse.io/databricks](https://job-boards.greenhouse.io/databricks) | `.../boards/databricks/jobs?content=true` | 6 de 819 | Snapshot completo; URL própria com `?gh_jid=` | Habilitada (quadro público) |
| `airbnb` | Airbnb | Turismo / Marketplace | GH `airbnb` | [job-boards.greenhouse.io/airbnb](https://job-boards.greenhouse.io/airbnb) | `.../boards/airbnb/jobs?content=true` | 6 de 184 | Snapshot completo; 2ª ausência arquiva | Habilitada (quadro público) |
| `knowbe4` | KnowBe4 | Cibersegurança | GH `knowbe4` | [job-boards.greenhouse.io/knowbe4](https://job-boards.greenhouse.io/knowbe4) | `.../boards/knowbe4/jobs?content=true` | 5 de 62 | Snapshot completo; 2ª ausência arquiva | Habilitada (quadro público) |
| `stone` | Stone | Pagamentos / Fintech | GH `stone` | [job-boards.greenhouse.io/stone](https://job-boards.greenhouse.io/stone) | `.../boards/stone/jobs?content=true` | 4 de 186 | Snapshot completo; 2ª ausência arquiva | Habilitada (quadro público) |
| `braze` | Braze | MarTech / SaaS | GH `braze` | [job-boards.greenhouse.io/braze](https://job-boards.greenhouse.io/braze) | `.../boards/braze/jobs?content=true` | 2 de 377 | Snapshot completo; 2ª ausência arquiva | Habilitada (quadro público) |
| `netskope` | Netskope | Cibersegurança | GH `netskope` | [job-boards.greenhouse.io/netskope](https://job-boards.greenhouse.io/netskope) | `.../boards/netskope/jobs?content=true` | 4 de 138 | Snapshot completo; 2ª ausência arquiva | Habilitada (quadro público) |
| `wildlifestudios` | Wildlife Studios | Games | GH `wildlifestudios` | [job-boards.greenhouse.io/wildlifestudios](https://job-boards.greenhouse.io/wildlifestudios) | `.../boards/wildlifestudios/jobs?content=true` | 2 de 12 | Snapshot completo; 2ª ausência arquiva | Habilitada (quadro público) |
| `adyen` | Adyen | Pagamentos | GH `adyen` | [job-boards.greenhouse.io/adyen](https://job-boards.greenhouse.io/adyen) | `.../boards/adyen/jobs?content=true` | 2 de 236 | Snapshot completo; São José dos Campos e SP | Habilitada (quadro público) |
| `epicgames` | Epic Games | Games / 3D | GH `epicgames` | [job-boards.greenhouse.io/epicgames](https://job-boards.greenhouse.io/epicgames) | `.../boards/epicgames/jobs?content=true` | 2 de 112 | Snapshot completo; Porto Alegre (RS) | Habilitada (quadro público) |
| `jusbrasil` | Jusbrasil | LegalTech | GH `jusbrasil` | [job-boards.greenhouse.io/jusbrasil](https://job-boards.greenhouse.io/jusbrasil) | `.../boards/jusbrasil/jobs?content=true` | 2 de 18 | Snapshot completo; BH / Salvador / SP | Habilitada (quadro público) |
| `chainguard` | Chainguard | Cibersegurança | GH `chainguard` | [job-boards.greenhouse.io/chainguard](https://job-boards.greenhouse.io/chainguard) | `.../boards/chainguard/jobs?content=true` | 2 de 100 | Snapshot completo; 2ª ausência arquiva | Habilitada (quadro público) |
| `mongodb` | MongoDB | Banco de Dados / Cloud | GH `mongodb` | [job-boards.greenhouse.io/mongodb](https://job-boards.greenhouse.io/mongodb) | `.../boards/mongodb/jobs?content=true` | 2 de 443 | Snapshot completo; URL própria com `?gh_jid=` | Habilitada (quadro público) |
| `elastic` | Elastic | Busca / Segurança / Cloud | GH `elastic` | [job-boards.greenhouse.io/elastic](https://job-boards.greenhouse.io/elastic) | `.../boards/elastic/jobs?content=true` | 2 de 343 | Snapshot completo; URL própria com `?gh_jid=` | Habilitada (quadro público) |
| `stripe` | Stripe | Pagamentos / Infra | GH `stripe` | [job-boards.greenhouse.io/stripe](https://job-boards.greenhouse.io/stripe) | `.../boards/stripe/jobs?content=true` | 2 de 735 | Snapshot completo; URL própria com `?gh_jid=` | Habilitada (quadro público) |
| `coinbase` | Coinbase | Cripto / Fintech | GH `coinbase` | [job-boards.greenhouse.io/coinbase](https://job-boards.greenhouse.io/coinbase) | `.../boards/coinbase/jobs?content=true` | 2 de 253 | Snapshot completo; 2ª ausência arquiva | Habilitada (quadro público) |
| `arcoeducacao` | Arco Educação | EdTech | GH `arcoeducacao` | [job-boards.greenhouse.io/arcoeducacao](https://job-boards.greenhouse.io/arcoeducacao) | `.../boards/arcoeducacao/jobs?content=true` | 1 de 24 | Snapshot completo; 2ª ausência arquiva | Habilitada (quadro público) |
| `incognia` | Incognia | Cibersegurança / Identidade | GH `incognia` | [job-boards.greenhouse.io/incognia](https://job-boards.greenhouse.io/incognia) | `.../boards/incognia/jobs?content=true` | 1 de 4 | Snapshot completo; 2ª ausência arquiva | Habilitada (quadro público) |
| `twilio` | Twilio | Comunicação / Cloud | GH `twilio` | [job-boards.greenhouse.io/twilio](https://job-boards.greenhouse.io/twilio) | `.../boards/twilio/jobs?content=true` | 1 de 107 | Snapshot completo; 2ª ausência arquiva | Habilitada (quadro público) |
| `ciandt` | CI&T | Consultoria / Engenharia | LV `ciandt` | [jobs.lever.co/ciandt](https://jobs.lever.co/ciandt) | `.../postings/ciandt?mode=json&skip=...&limit=100` | 42 de 90 | Paginação completa; `createdAt` preenche `publicada_em` | Habilitada (quadro público) |
| `handoff` | Handoff | SaaS / Construção | LV `handoff` | [jobs.lever.co/handoff](https://jobs.lever.co/handoff) | `.../postings/handoff?mode=json&skip=...&limit=100` | 6 de 14 | Paginação completa; `createdAt` preenche `publicada_em` | Habilitada (quadro público) |
| `swile` | Swile | Benefícios / HRTech | LV `swile` | [jobs.lever.co/swile](https://jobs.lever.co/swile) | `.../postings/swile?mode=json&skip=...&limit=100` | 5 de 22 | Paginação completa | Habilitada (quadro público) |
| `flash` | Flash | Benefícios / HRTech | LV `flashapp` | [jobs.lever.co/flashapp](https://jobs.lever.co/flashapp) | `.../postings/flashapp?mode=json&skip=...&limit=100` | 3 de 13 | Paginação completa | Habilitada (quadro público) |
| `neon` | Neon | Banco Digital | LV `neon` | [jobs.lever.co/neon](https://jobs.lever.co/neon) | `.../postings/neon?mode=json&skip=...&limit=100` | 2 de 7 | Paginação completa | Habilitada (quadro público) |
| `fanatee` | Fanatee | Games | LV `fanatee` | [jobs.lever.co/fanatee](https://jobs.lever.co/fanatee) | `.../postings/fanatee?mode=json&skip=...&limit=100` | 1 de 7 | Paginação completa | Habilitada (quadro público) |
| `backend-br` | Backend Brasil | Comunidade Backend | GI `backend-br/vagas` | [github.com/backend-br/vagas](https://github.com/backend-br/vagas) | `.../repos/backend-br/vagas/issues?state=open&per_page=100` | 4 de 37 | Feed limitado (`teto=100`, `expiracao_dias=30`); descarta stale, sem link e >30d | Habilitada (repositório público com GITHUB_TOKEN) |
| `frontend-br` | Frontend Brasil | Comunidade Frontend | GI `frontendbr/vagas` | [github.com/frontendbr/vagas](https://github.com/frontendbr/vagas) | `.../repos/frontendbr/vagas/issues?state=open&per_page=100` | 3 de 11 | Feed limitado (`teto=100`, `expiracao_dias=30`) | Habilitada (repositório público com GITHUB_TOKEN) |
| `datascience-br` | Data Science Brasil | Comunidade Dados / IA | GI `datascience-br/vagas` | [github.com/datascience-br/vagas](https://github.com/datascience-br/vagas) | `.../repos/datascience-br/vagas/issues?state=open&per_page=100` | 4 de 36 | Feed limitado (`teto=100`, `expiracao_dias=30`); 2 duplicadas com `backend-br` | Habilitada (repositório público com GITHUB_TOKEN) |

## Outros canais investigados e bloqueios concretos

| Canal | Evidência técnica verificada | Cobertura adicional vs. quadros diretos | Bloqueio / Pendência | Decisão neste ciclo |
|---|---|---|---|---|
| **Gupy** | [Integração de parceiros](https://developers.gupy.io/v2.0/docs/integra%C3%A7%C3%A3o-com-job-boards-parceiros) exige cadastro de job board parceiro e feed/token concedido pela Gupy; a API pública v1 corporativa exige token por empresa contratante. | **Dado indisponível** sem token/feed de parceiro. Estimativa qualitativa: alta cobertura no Brasil em empresas nacionais (bancos, varejo, indústria, saúde), mas não mensurável sem amostra autenticada. | Aprovação comercial/técnica da Gupy como job board parceiro, token e URL do feed real. | Sem adaptador especulativo; permanece fora de `config/oportunidades.json`. |
| **Adzuna** | [Search API](https://developer.adzuna.com/docs/search) (`GET /v1/api/jobs/br/search/{page}` com `app_id` e `app_key`) retorna `id`, `title`, `description`, `redirect_url`, `created`, `company.display_name`, `location.area` e `category`. [Termos](https://developer.adzuna.com/docs/terms_of_service) restringem uso comercial/institucional contínuo a avaliação de 14 dias sem licença paga. | **Dado indisponível** neste ambiente (sem `app_id`/`app_key`). | Credenciais (`app_id`/`app_key`), validação da licença para uso contínuo após 14 dias, obrigações de atribuição e verificação se `redirect_url` pode ser exibido no lugar de link direto do empregador. | Sem adaptador ativado até obtenção de credenciais e aprovação jurídica/licença. |
| **Jooble** | [REST API](https://help.jooble.org/en/support/solutions/articles/60001448238) (`POST https://br.jooble.org/api/{key}`) retorna `totalCount` e `jobs[]` (`id`, `title`, `location`, `snippet`, `salary`, `source`, `type`, `link`, `company`, `updated`). Cota gratuita documentada de 100 requisições/dia por chave regional. | **Dado indisponível** neste ambiente (sem chave regional BR). | Chave regional específica para o Brasil, revisão de termos de republicação, verificação se `link` aponta para o anúncio original ou intermediário e impacto da cota de 100 req/dia na paginação. | Sem adaptador ativado até emissão de chave regional e validação dos termos. |
| **Comunidades GitHub** | `backend-br/vagas`, `frontendbr/vagas` e `datascience-br/vagas` têm issues ativas em dez/2026. Outras comunidades (`qa-brasil/vagas` com 2 issues, `react-brasil/vagas` sem licença declarada, `phpdevbr/vagas` e `CocoaHeadsBrasil/vagas` com maioria antiga/stale; `pythonbrasil/vagas`, `devops-br/vagas` e `golang-br/vagas` retornaram HTTP 404). | **Observado:** +9 vagas únicas (11 elegíveis, 2 duplicadas entre `backend-br` e `datascience-br`), acrescentando júnior (+2), estágio (+1) e Pernambuco (+1). | Licença MIT no repositório; monitoramento de cota REST com `GITHUB_TOKEN` repassado pelo workflow. | Adaptador `github_issues` implementado e testado por contrato/fixture, com as 3 comunidades ativas configuradas com `publicada=true`. |
| **Academia Artemis** | Microsoft Learn (API JSON, trilhas pt-br) e Curso em Vídeo (catálogo público), além de `config/academia.json` com 42 cursos, 5 programas, 5 projetos e 4 eventos. | Contagens separadas por fonte. | A coleta externa incompleta não arquiva cursos. A API agrupa cursos pela URL oficial. | Santander e SENAI seguem candidatos até verificar ofertas individuais. |

## Comparativo Antes vs. Depois (medição ao vivo em 10/12/2026)

> **Distinção metodológica:** Os números abaixo são **contagens observadas** diretamente pelas chamadas de leitura às APIs públicas em **10/12/2026** com os próprios adaptadores do backend (sem publicação no banco de produção). Valores de **Gupy**, **Adzuna** e **Jooble** permanecem como **dado indisponível** por ausência de credenciais/aprovação.
> - **Comparação sob os mesmos filtros (regras atuais):** **109 → 334 vagas únicas** (**+206%**, sendo 109 → 325 apenas nos 40 quadros ATS diretos e +9 vagas únicas nas 3 comunidades GitHub).
> - **Comparação incluindo a mudança de regras (regras anteriores → regras atuais):** **95 → 334 vagas únicas** (**+252%**, ou 95 → 325 apenas nos 40 quadros ATS diretos).
> - A contagem de vagas **afirmativas** reflete apenas a opção A (evidência textual explícita para mulheres no título ou conteúdo com elegibilidade Brasil confirmada; na iFood foi observada 1 segunda vaga afirmativa com `location="Remoto"` sem menção ao Brasil, propositalmente não contabilizada para evitar falsos positivos globais).

| Métrica | Antes (9 quadros, regras anteriores) | Base (9 quadros, regras atuais) | Depois ATS (40 quadros diretos, regras atuais) | Depois Completo (40 ATS + 3 GitHub, regras atuais) |
|---|---:|---:|---:|---:|
| **Observações elegíveis lidas** | 95 | 109 | 325 | 336 |
| **Vagas únicas após deduplicação** | **95** | **109** | **325** (+198% vs. base; +242% c/ regras) | **334** (+206% vs. base; +252% c/ regras) |
| **Duplicadas mescladas por identidade** | 0 | 0 | 0 | 2 (`backend-br` ∩ `datascience-br`) |
| **Afirmativas explícitas (opção A)** | 0 | 0 | 1 (`ifood`) | 1 (`ifood`) |
| **Área — Engenharia de Software** | 41 | 43 | 154 | 159 |
| **Área — Dados / IA** | 32 | 40 | 103 | 107 |
| **Área — Infra / Cloud / SRE** | 13 | 16 | 33 | 33 |
| **Área — Segurança** | 3 | 4 | 17 | 17 |
| **Área — Mobile** | 1 | 1 | 9 | 9 |
| **Área — QA / Testes** | 1 | 1 | 5 | 5 |
| **Área — Frontend** | 4 | 4 | 4 | 4 |
| **UF — SP** | 21 | 27 | 126 | 128 |
| **UF — MG** | 0 | 0 | 22 | 23 |
| **UF — PR** | 0 | 0 | 8 | 8 |
| **UF — SC** | 1 | 1 | 4 | 4 |
| **UF — PE** | 0 | 0 | 3 | 4 |
| **UF — RS** | 0 | 0 | 2 | 2 |
| **UF — Ausente (remoto BR / multi-UF)** | 73 | 81 | 160 | 165 |
| **Nível — Estágio** | 0 | 2 | 2 | 3 |
| **Nível — Júnior** | 0 | 0 | 3 | 5 |
| **Nível — Pleno** | 1 | 1 | 8 | 10 |
| **Nível — Sênior** | 51 | 68 | 175 | 177 |
| **Nível — Ausente** | 43 | 38 | 137 | 139 |

## Regras de identidade, expiração e medição

- **União automática verificável:** apenas por `chave_url` (URL canônica sem `utm_*`, `gh_src`, `lever-via`, `lever-source`, `lever-origin`, `fbclid`, `gclid`, `msclkid`, `mc_cid`, `mc_eid`, preservando parâmetros de identidade como `gh_jid`, `id`, `job_id`) ou `chave_quadro` (`greenhouse:<board>:<id>`, `lever:<board>:<id>`).
- **Preferência por link oficial:** quando uma comunidade (`oficial=false`) e um quadro direto (`oficial=true`) compartilham o mesmo grupo canônico, o catálogo mantém o `id` público mais antigo, `vista_pela_primeira_vez_em` e `salva`, mas projeta `url` e `fonte` da observação oficial ativa.
- **Mudança de link na mesma observação:** preserva `id`, `primeira` e `salva`, atualiza `url`/`chave_url`/`chave_quadro` e incrementa `links_alterados` no relatório para auditoria.
- **Sobrevivência entre fontes e feeds limitados:** o encerramento em uma fonte não oculta a oportunidade enquanto outra observação do grupo estiver ativa. `ausencias` só avança em coletas completas (`completa=true`). Feeds limitados (`teto` configurado ou `github_issues`) exigem `expiracao_dias` e só arquivam observações não vistas quando `ultima <= observada_em - expiracao_dias`.
- **Decisões preservadas:** contrato OpenAPI vigente, ordenação `ordem=recentes` (com datas nulas no fim e desempate por `id`) e comportamento atual de `PUT /v1/oportunidades/{id}/salva` para vaga com `inscricoes_ate` vencida enquanto ativa.

Para investigar o contador de correspondências duvidosas (`possiveis_duplicadas`), compare as observações de origens diferentes no PostgreSQL:

```sql
SELECT a.fonte_id, a.id_externo, b.fonte_id, b.id_externo
FROM oportunidades a
JOIN oportunidades b ON a.id < b.id AND a.fonte_id <> b.fonte_id
WHERE NOT a.arquivada AND NOT b.arquivada
  AND a.dados->>'tipo' = 'vaga' AND b.dados->>'tipo' = 'vaga'
  AND coalesce(a.canonica_id, a.id) <> coalesce(b.canonica_id, b.id)
  AND lower(unaccent(a.dados->>'organizacao')) = lower(unaccent(b.dados->>'organizacao'))
  AND lower(unaccent(a.dados->>'titulo')) = lower(unaccent(b.dados->>'titulo'))
  AND lower(unaccent(a.dados->>'cidade')) = lower(unaccent(b.dados->>'cidade'));
```


## Curadoria de programas, projetos e eventos

Conferência em 12/12/2026. As ofertas abaixo entram no catálogo versionado da Academia.

| Tipo | Fonte | Participação |
| --- | --- | --- |
| Programa | [IBM SkillsBuild](https://skillsbuild.org/pt-br/adult-learners) | Cadastro para formação gratuita de pessoas adultas. |
| Programa | [GitHub Education](https://education.github.com/pack/) | Benefícios para estudantes que comprovem elegibilidade. |
| Programa | [Google Summer of Code](https://developers.google.com/open-source/gsoc/timeline#2027_timeline) | Candidaturas de participantes previstas para 15 a 30 de março de 2027. |
| Projeto | [OpenStreetMap](https://www.openstreetmap.org/fixthemap) | Edição voluntária de dados do mapa. |
| Projeto | [Wikidata](https://www.wikidata.org/wiki/Wikidata:Contribute) | Contribuição voluntária à base de dados aberta. |
| Projeto | [Galaxy Zoo](https://www.zooniverse.org/projects/zooniverse/galaxy-zoo) | Classificação de imagens astronômicas no Zooniverse. |
| Evento | [Brazilian ICPC Summer School](https://maratona.ic.unicamp.br/MaratonaVerao2027/registration.html) | 18 a 30 de janeiro em Campinas. Pré-inscrição e seleção exigidas. Há cobrança geral e isenção para mulheres. |
| Evento | [FOSDEM](https://fosdem.org/2027/) | 30 e 31 de janeiro em Bruxelas. Entrada gratuita, sem inscrição. |
| Programa | [IBM SkillsBuild para universitários](https://skillsbuild.org/pt-br/university/students) | Formação online gratuita para estudantes universitários. |
| Programa | [GitHub Education para docentes](https://github.com/education/teachers) | Ferramentas de ensino gratuitas para docentes elegíveis. |
| Projeto | [Planet Hunters TESS](https://www.zooniverse.org/projects/nora-dot-eisner/planet-hunters-tess) | Classificação de curvas de luz para procurar exoplanetas no Zooniverse. |
| Projeto | [WikiProject Medicine](https://www.wikidata.org/wiki/Wikidata:WikiProject_Medicine) | Curadoria colaborativa de dados de saúde no Wikidata. |
| Evento | [CentOS Connect](https://www.centos.org/events/connect/) | 28 e 29 de janeiro. Evento gratuito em Bruxelas com transmissão pública. |
| Evento | [FOSDEM PGDay](https://2027.fosdempgday.org/registration/) | 28 e 29 de janeiro, presencial em Bruxelas e com inscrição paga. |

Os dois eventos adicionais foram encontrados no [calendário FOSDEM Fringe](https://fosdem.org/2027/fringe/).

Datas de inscrição são informadas somente quando publicadas pelo ofertante.
A curadoria revisa eventos após a edição e remove as entradas encerradas.
