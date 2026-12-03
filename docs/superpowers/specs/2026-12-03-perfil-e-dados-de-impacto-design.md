# Design: perfil da usuária e dados de impacto (onboarding)

**Issue:** artemishub_backend#42, primeira entrega da artemishub_backend#40 (S2, risco R3). Tela: artemishub_frontend#23, com desenho em `artemishub_frontend/docs/superpowers/specs/2026-12-03-onboarding-design.md`. ADR-016: artemishub_docs#86. Retenção e texto final do consentimento: artemishub_docs#51.
**Data:** 03/12/2026. **Estado:** aprovado pela Amanda em 03/12/2026.

## Por que

O onboarding coleta o momento da usuária para as recomendações. A backend#40 já definiu como esse dado deve viver: **perfil estruturado, esquema fechado e pequeno, dono único no backend, sem sexo, raça nem origem**. Esta entrega cria o perfil e as rotas; enviá-lo aos agents fica para a segunda entrega da #40.

O onboarding também tem uma tela extra, opcional, para medir quem a plataforma alcança: faixa de idade, cor ou raça e identidade de gênero. Cor ou raça é dado sensível (art. 11 da LGPD) e o relatório de vieses pede que nada disso chegue à IA (RNF-14). Por isso esses dados ficam **fora do perfil**, numa tabela própria, com consentimento específico.

## Objetivos

1. Tabela `perfis` (uma linha por usuária) e `GET`, `PUT`, `DELETE /v1/perfil`.
2. Tabela `dados_de_impacto` (uma linha por usuária) e `GET`, `PUT`, `DELETE /v1/dados-de-impacto`, com a versão e a data do consentimento.
3. Tudo filtrado por `usuaria_id` na mesma consulta e apagado em cascata com a conta.
4. Nenhum dado de impacto chega aos agents, a logs, ao Langfuse ou a mensagens de erro.

## Fora do escopo

- Perfil no contrato `responder.v1` e uso pelo orquestrador (segunda entrega da #40).
- Código CBO do cargo (a #40 decide como ligar o texto ao código).
- Rota ou relatório agregado dos dados de impacto. A consulta agregada, quando existir, segue o ADR-016 (só contagens com pelo menos 5 pessoas por grupo).
- Mesclagem com a lembrança da conversa.

## Anti-objetivos

- Sexo, raça, origem, idade ou gênero como campo do perfil.
- Dado de impacto gravado sem consentimento, ou mantido depois de ela retirá-lo.
- Qualquer consulta que leia perfil ou dado de impacto sem filtrar por `usuaria_id`.
- Valores do perfil ou de impacto em log, em `detail` de erro ou na resposta 422 (o `input` já é removido em `main.py`; os testes conferem também aqui).

## Abordagens

| Abordagem | Troca | Escolha |
|---|---|---|
| **Perfil = a #40** (tabela com colunas tipadas e `CHECK` por código) | esquema fechado validado no banco e no domínio; migração a cada campo novo | **escolhida** |
| Perfil em `jsonb` | campo novo sem migração, mas o esquema fechado vira só convenção | descartada: a #40 pede esquema fechado |
| Dados de impacto como colunas do perfil | uma tabela só, mas mistura dado sensível com o que irá aos agents | descartada (anti-objetivo) |

## Esquema

`perfis`:

| Coluna | Tipo | Valores |
|---|---|---|
| `usuaria_id` | uuid, PK, FK `usuarias` com `ON DELETE CASCADE` | |
| `situacao` | `text[]`, não nulo, padrão `{}` | sem repetição, subconjunto de `estudo`, `clt`, `autonoma_pj`, `estagio`, `procurando`, `empreendedora`, `transicao` |
| `formacao` | text, nulo | `medio`, `tecnico`, `graduacao_andamento`, `graduacao`, `especializacao`, `mestrado`, `doutorado` |
| `areas` | `text[]`, não nulo, padrão `{}` | até 3, sem repetição, de `software`, `dados_ia`, `infra_seguranca`, `produto_design`, `engenharias`, `ciencias`, `saude_bio`, `descobrindo` |
| `cargo` | text, nulo | 1 a 80 caracteres depois de `strip` e de juntar espaços; sem quebra de linha nem caractere de controle; vazio vira nulo |
| `experiencia` | text, nulo | `nenhuma`, `menos_de_1`, `de_1_a_3`, `de_3_a_6`, `de_6_a_10`, `mais_de_10` |
| `uf` | text, nulo | as 27 siglas e `EX` (fora do Brasil) |
| `alvo` | text, nulo | `oportunidade`, `valor`, `proximo_passo` |
| `onboarding` | text, nulo | `concluido`, `dispensado` |
| `atualizado_em` | timestamptz | |

`dados_de_impacto`:

| Coluna | Tipo | Valores |
|---|---|---|
| `usuaria_id` | uuid, PK, FK com cascata | |
| `faixa_idade` | text, nulo | `menos_de_18`, `de_18_a_24`, `de_25_a_34`, `de_35_a_44`, `de_45_a_54`, `55_ou_mais`, `nao_informado` |
| `cor_raca` | text, nulo | `branca`, `preta`, `parda`, `amarela`, `indigena`, `nao_informado` |
| `genero` | text, nulo | `mulher_cis`, `mulher_trans`, `nao_binaria`, `outra`, `nao_informado` |
| `consentimento_versao` | text, não nulo | a versão vigente em `domain/impacto.py` |
| `consentiu_em` | timestamptz, não nulo | |

Os códigos vivem em `domain/perfil.py` e `domain/impacto.py` (`Literal`/`frozenset`); a migração gera os `CHECK` a partir das mesmas listas copiadas, e um teste confere que migração e domínio batem. Nulo quer dizer "não respondeu"; `nao_informado` quer dizer "preferiu não informar".

## Rotas

Todas com `usuaria_atual` (401 sem sessão; checagem de `Origin` nos métodos que escrevem), `response_model` e `responses=erros(...)`, no padrão do `AGENTS.md`.

- `GET /v1/perfil` → 200 `PerfilSaida` (todos os campos; sem linha, tudo nulo ou vazio). Nunca 404: o front lê `onboarding: null` como "não viu ainda".
- `PUT /v1/perfil` com `PedidoPerfil` (o perfil inteiro; campo ausente vira nulo ou vazio) → 200 `PerfilSaida`. `onboarding` nunca volta atrás: a ordem é nulo, `dispensado`, `concluido`, e o `PUT` grava o maior entre o guardado e o enviado (enviar nulo, o mesmo valor ou um anterior mantém o guardado, sem erro). Assim o front pode mandar o perfil inteiro em toda gravação. 422 para código fora da lista, área repetida ou mais de 3, cargo inválido. Grava com `INSERT … ON CONFLICT DO UPDATE`.
- `DELETE /v1/perfil` → 204. Apaga as respostas e deixa a linha só com `onboarding = 'concluido'`, para nem o fluxo nem o cartão de retomar voltarem. Idempotente.
- `GET /v1/dados-de-impacto` → 200 `DadosDeImpactoSaida` com `compartilhado` (bool), os três campos (nulos se não compartilhou), `consentiu_em` e `consentimento: {versao, texto}` vigente, que a tela mostra.
- `PUT /v1/dados-de-impacto` com `{faixa_idade, cor_raca, genero, consentimento_versao}` → 200. 409 `ErroDeConflito` com `codigo: "consentimento_desatualizado"` se a versão não for a vigente (o texto mudou: a tela relê e pede a autorização de novo); 422 se os três vierem nulos ou com código fora da lista. Grava `consentiu_em = now()`.
- `DELETE /v1/dados-de-impacto` → 204, apaga a linha (retirar o consentimento). Idempotente.

O texto do consentimento, provisório até a docs#51: "Autorizo o uso destas respostas, sem meu nome, nas estatísticas de impacto da Artemis. Elas ficam separadas do meu perfil, não vão para a IA e posso apagá-las quando quiser em Minha conta." Versão `2026-12-03`.

## Camadas

- `domain/perfil.py` e `domain/impacto.py`: códigos, `normalizar_cargo`, regras de transição do `onboarding`, `Perfil` e `DadosDeImpacto` (dataclasses), versão e texto do consentimento.
- `application/perfis.py` (`ServicoPerfis`) e `application/impacto.py` (`ServicoDadosDeImpacto`), com portas novas em `application/portas.py`.
- `adapters/repositorio_perfis.py`, `adapters/repositorio_impacto.py`, `adapters/esquemas_perfil.py`, `adapters/rotas_perfil.py`, linhas em `adapters/tabelas.py`, migração `0007_perfil_e_impacto.py`.
- Montagem em `main.py`, como `curriculos`.
- `application/perguntar.py` e `adapters/agentes_http.py` **não importam** nada de impacto; um teste confere pelos imports.

## Testes

- Domínio: cada lista, cargo (vazio, espaços, 81 caracteres, quebra de linha, controle), transições do `onboarding`.
- Rotas: 401; origem errada no `PUT` e no `DELETE`; `GET` sem linha; `PUT` e `GET`; 422 por código, repetição, quatro áreas; `DELETE` mantém `onboarding`; isolamento entre duas usuárias; cascata ao excluir a conta; 422 sem repetir o valor enviado; versão de consentimento antiga.
- Privacidade: com `caplog` e o log do Postgres (`tests/test_log_do_postgres.py`), nenhum valor de impacto aparece; o pedido aos `AgentesFake` não leva campos de impacto; teste de imports.
- `tests/test_openapi.py` com o `contratos/openapi.json` exportado.

## Docs

README (rotas), `AGENTS.md` (regras do perfil e dos dados de impacto), ADR-016 no artemishub_docs e a seção do perfil em `docs/arquitetura/backend.md`.
