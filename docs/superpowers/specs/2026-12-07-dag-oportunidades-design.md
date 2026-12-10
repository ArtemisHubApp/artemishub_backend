# DAG de oportunidades

Rastreabilidade em ArtemisHubApp/artemishub_backend#4, com contexto de orquestração em ArtemisHubApp/artemishub_rag#25. Tamanho S3, risco R3. As telas de Vagas e Academia usam a proposta mais recente da backend#4, com `formato` e autenticação obrigatória.

A DAG fina chama o importador do backend, que é dono do catálogo, da API e das migrações. O GitHub Actions inicia uma instância efêmera do Airflow às 06:00 em America/Sao_Paulo ou por disparo manual. Um scheduler permanente implicaria novo serviço. O ciclo DVC usado pelas tabelas da RAIS não preservaria, sozinho, a identidade ligada às vagas salvas. A mudança de saída e frequência requer registro na documentação de arquitetura.

Cada fonte tem chave estável, organização, configuração de elegibilidade e autorização independente. Greenhouse usa a API pública de Job Board quando a fonte estiver aprovada. Vagas elegíveis são STEM e abertas a candidaturas no Brasil. Afirmativas exigem texto explícito indicando que a vaga se destina a mulheres. Sinais desconhecidos ficam sem classificação; datas, CBO, cidade, UF, modelo e nível só entram quando sustentados pela fonte. Links externos passam por validação HTTPS.

Cada snapshot completo é validado antes da gravação. Por fonte, uma transação serializa atualizações, preserva identidade, primeira observação e salvas, atualiza a última observação, e avança o contador de ausência para IDs não observados. A segunda ausência completa arquiva. Encerramentos explícitos arquivam de imediato. Uma execução repetida com a mesma chave de snapshot não consome uma segunda ausência. Falha ou payload incompleto não avança o estado. Fontes independentes continuam mesmo quando outra falha. O importador aceita itens curados da Academia pelo mesmo contrato normalizado.

A API lista o catálogo ativo e mantém operação de remoção de salvas arquivadas. A harness usa banco descartável, Alembic, execução efetiva da DAG, API em memória e relatório de contagens. QuintoAndar e Wellhub começam desabilitados para coleta real até comprovação de autorização de coleta e republicação.

## Ampliação no mesmo ciclo

A observação de cada fonte mantém o par fonte e ID externo. Vagas com o mesmo link oficial canônico compartilham a identidade pública mais antiga. Uma fonte ativa mantém a oportunidade visível mesmo quando outra a encerra. A API aceita os IDs de aliases já emitidos e considera as salvas de todo o grupo. Similaridade por organização, título e cidade sinaliza revisão, mas não agrupa.

Greenhouse fornece o total do quadro. Lever usa páginas de tamanho fixo até uma página curta ou vazia; repetição de IDs e fim ausente invalidam o snapshot. Uma fonte com teto declarado pode atualizar observações recebidas sem avançar ausências. Zero lido após vagas ativas exige investigação, salvo confirmação explícita pelo canal. Catálogo curado segue separado. Os quadros e a Lever permanecem desabilitados até autorização por fonte.

Em recentes, o backend conserva a ordem por publicação da backend#4, com nulos no fim e desempate antes da paginação. A decisão de adotar a primeira observação também nessa ordem é conjunta com o frontend. CBO só entra quando fornecido com associação confiável.

## Revisão da backend#51

Busca rejeita caracteres de controle antes do SQL, preserva busca sem distinção de acento e trata %, _ e ! literalmente. Greenhouse trata content nulo ou ausente como texto vazio; o título continua elegível como evidência afirmativa. A suíte padrão cobre filtros, salvas por usuária, prazos, paginação e recusa de vagas no importador curado.

A backend#4 define recentes pela publicação e não define o PUT para prazo expirado. Até decisão conjunta, recentes conserva datas nulas no fim e ID como desempate. A listagem oculta vencidos e o PUT aceita um item vencido ainda ativo. DELETE é idempotente, inclusive para salvas arquivadas.

A variável ARTEMIS_PUBLICAR_OPORTUNIDADES deve estar no repositório ou na organização com acesso ao repositório, pois o if do job precede o environment. O secret OPORTUNIDADES_DATABASE_URL pertence ao environment oportunidades.

## Expansão do catálogo e reforço de deduplicação

O GitHub Actions permanece como único agendador da coleta real (`0 6 * * *` com `timezone: America/Sao_Paulo`), com disparo manual executando o Airflow efêmero. A opção A para vagas afirmativas é preservada: todas as vagas STEM elegíveis no Brasil entram no catálogo, marcando `afirmativa=true` apenas diante de evidência textual explícita para mulheres.

A união automática entre observações ocorre apenas por identidade verificável: mesma URL oficial canônica (`chave_url`) ou mesmo identificador no contexto do quadro do empregador (`chave_quadro`, como `greenhouse:<board>:<id>` e `lever:<board>:<id>`). `identidade_url` remove apenas parâmetros de rastreamento conhecidos (`utm_*`, `gh_src`, `lever-via`, `lever-source`, `lever-origin`, `fbclid`, `gclid`, `msclkid`, `mc_cid`, `mc_eid`), normaliza porta `:443` e preserva parâmetros de identidade (`gh_jid`, `id`, `job_id`). Na projeção da API, o catálogo prefere a observação com link oficial direto do empregador (`oficial=true`), preservando o `id` público mais antigo, `vista_pela_primeira_vez_em` e as `salvas`. Mudanças de URL dentro da mesma observação `(fonte_id, id_externo)` preservam identidade e salvas, atualizam `url`/`chave_url`/`chave_quadro` e incrementam `links_alterados` para revisão. Coincidências de `(organizacao, titulo, cidade)` entre fontes distintas continuam apenas sinalizadas (`possiveis_duplicadas`), sem agrupamento automático.

O encerramento em uma fonte nunca oculta a vaga se outra observação válida do mesmo grupo continuar ativa. Ausências só avançam em coletas completas (`completa=True`). Fontes com feed limitado (`teto` declarado ou paginação parcial) nunca incrementam `ausencias` e exigem política explícita de expiração (`expiracao_dias`), arquivando apenas observações não vistas cuja `ultima <= observada_em - expiracao_dias`.

O catálogo passa a contar com 43 fontes configuradas em `config/oportunidades.json`, todas com `publicada=false` até autorização: 34 quadros Greenhouse, 6 quadros Lever e 3 comunidades brasileiras no GitHub via novo adaptador `github_issues` (`backend-br/vagas`, `frontendbr/vagas` e `datascience-br/vagas`, com `oficial=false`, `teto=100` e `expiracao_dias=30`, filtrando issues abertas não-PR e não-stale com link HTTPS de candidatura fora do GitHub, empregador identificável e elegibilidade Brasil + STEM). Os mapeamentos de cidades/UFs brasileiras, termos STEM e níveis (`estagiario`, `entry-level`, `plena`, `staff`/`principal`) são ampliados de forma conservadora sem atribuir UF ou cidade em entradas ambíguas. A Academia curada, o contrato OpenAPI vigente e as decisões ainda abertas sobre `ordem=recentes` e `PUT` de vaga com prazo vencido são preservados integralmente.
