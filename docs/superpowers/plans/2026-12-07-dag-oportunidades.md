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
