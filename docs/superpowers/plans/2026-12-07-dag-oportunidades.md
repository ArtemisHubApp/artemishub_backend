# Plano de implementação da DAG de oportunidades

**Para agentes:** executar com test-driven-development e verification-before-completion. As alterações ficam na worktree da backend#4; registro em commit depende de autorização explícita.

**Objetivo:** publicar oportunidades em PostgreSQL e verificar a DAG, o banco e o contrato com uma harness local.

- [ ] Escrever testes de integração e de coleta. Confirmar falha inicial com `uv run pytest -q tests/test_oportunidades.py`.
- [ ] Implementar normalização e validação da Greenhouse e do catálogo curado. Cobrir elegibilidade, evidência de ação afirmativa, URL e campos ausentes.
- [ ] Criar migração 0011 e persistência por fonte e ID externo. Cobrir snapshot repetido, atualização, ausência, encerramento e salvas.
- [ ] Publicar rotas autenticadas e exportar OpenAPI. Cobrir filtros repetíveis, preço e formato, salvas por usuária e ordenação/paginação.
- [ ] Adicionar DAG fina, disparo efêmero agendado/manual e comando de harness com fixtures. Conferir banco e API após cada cenário e registrar contagens e falhas.
- [ ] Executar pytest, Ruff, conferência do lock e harness. Revisar o diff e manter a publicação real desabilitada sem autorização da fonte.

## Foco da revisão

Payload vazio ou parcial, reexecução de snapshot, isolamento por fonte e por usuária, preservação de identidade, ausência de dados inventados e disparos concorrentes.

## Ampliação

- [ ] Cobrir normalização conservadora da URL, páginas repetidas ou ausentes, teto e vazio inesperado.
- [ ] Adicionar Lever e ampliar o registro de fontes Greenhouse em modo desabilitado.
- [ ] Migrar identidade de URL, agrupar no catálogo e preservar salvas por alias.
- [ ] Exercitar os cenários na harness e conferir ordenação antes de paginar.
- [ ] Registrar permissões, métricas, checks e textos dos dois PRs.

## Revisão da backend#51

- [x] Cobrir e corrigir busca com controle e content nulo ou ausente no Greenhouse.
- [x] Incluir cobertura no CI padrão para filtros, isolamento, PUT, DELETE e importação curada.
- [x] Registrar o contrato vigente e as decisões pendentes de recentes e de PUT com prazo vencido.
- [x] Distinguir variável do repositório ou organização do secret do environment.
- [ ] Validar o workflow no GitHub Actions após autorização para publicar.

## Expansão do catálogo

- [ ] Escrever testes de regressão antes da implementação (URL tracking vs. identidade, `chave_quadro`, preferência por link oficial, mudança de link, vagas legítimas com título igual, encerramento parcial entre fontes, paginação Lever e GitHub Issues, feed limitado com `expiracao_dias`, vazio inesperado, extração de cidade/UF e validação do `config/oportunidades.json`).
- [ ] Atualizar `domain/oportunidades.py`, criar migração `0013` (`chave_quadro` e `oficial`), atualizar `oportunidades_sql.py` e `rotas_oportunidades.py` preservando OpenAPI, Academia curada e decisões abertas.
- [ ] Ampliar `greenhouse.py`, atualizar `lever.py` (`createdAt`), implementar `github_vagas.py` e integrar em `coletar_oportunidades.py` e `config/oportunidades.json` (43 fontes com `publicada: false`).
- [ ] Atualizar `docs/fontes-oportunidades.md`, `README.md` e os docs no PR `artemishub_docs#99` com a matriz de fontes, comparativo Antes vs. Depois e avaliação de Gupy, Adzuna, Jooble e comunidades.
- [ ] Expandir `tests/test_harness_oportunidades.py` e executar suíte, Ruff, `uv lock --check`, `git diff --check` e harness completa com Airflow, PostgreSQL e API.
