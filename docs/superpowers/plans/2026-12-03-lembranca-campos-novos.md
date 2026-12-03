# Lembrança com `pergunta_pendente` e `salario_informado` (backend#39): plano

Issue: [backend#39](https://github.com/ArtemisHubApp/artemishub_backend/issues/39). Tamanho S1, risco R3 (dado pessoal: o salário informado fica no jsonb da conversa). Relacionadas: agents#85 e agents#86 (PRs agents#94 e agents#95), docs#83.

## Contexto

Os agents passam a devolver dois campos opcionais em `lembranca`: `pergunta_pendente` (`cargo`, `uf`, `cargo_uf` ou `null`) e `salario_informado` (número maior que zero ou `null`). Hoje o `_Lembranca` de `artemis_backend/adapters/agentes_http.py` usa `extra="forbid"` e recusaria a resposta. Os agents só enviam os campos com `ARTEMIS_LEMBRANCA_ESTENDIDA` ligada (padrão desligada), então esta mudança é compatível nos dois sentidos e pode ser publicada antes de ligar a variável.

## Critérios de aceite

1. `_Lembranca` aceita os dois campos novos, opcionais (ausentes valem `None`), com as mesmas validações do contrato dos agents (`pergunta_pendente` enum ou nulo; `salario_informado` número `> 0`, sem NaN nem infinito, ou nulo), e continua recusando chave desconhecida.
2. `contratos/responder.v1.schema.json` é a cópia idêntica do schema do `artemishub_agents` (branch `feat/85-abreviacoes-cargo-uf`, arquivo `contratos/responder.v1.schema.json`); o `tests/test_agentes_http.py` confere as mesmas amostras nos dois lados.
3. A lembrança com os campos novos é guardada no jsonb da conversa e devolvida aos agents no pedido seguinte; lembrança antiga, sem os campos, continua válida (nenhuma migração de banco).
4. O salário lembrado não vai para log nem para mensagem de erro do backend; some com a conversa e com a conta (cascade existente; teste).
5. `ferramentas/agentes_simulados` aceita e devolve os campos novos como o contrato v1.
6. `AGENTS.md` do backend ganha a nota do contrato; o PR traz o plano de rollback (desligar `ARTEMIS_LEMBRANCA_ESTENDIDA` nos agents; o backend aceita as duas formas).

### Task 1: aceitar os campos novos no cliente dos agents e no contrato

**Arquivos:** `artemis_backend/adapters/agentes_http.py`, `contratos/responder.v1.schema.json` (cópia), `tests/test_agentes_http.py`, `tests/apoio/contrato.py` (amostras, se precisar), `ferramentas/agentes_simulados/pedido.py` e `resposta.py`, testes dos agentes simulados.

- [ ] Testes primeiro: `test_resposta_com_campos_novos_da_lembranca_e_aceita`, `test_resposta_sem_campos_novos_continua_aceita`, `test_pergunta_pendente_desconhecida_e_recusada`, `test_salario_informado_invalido_e_recusado` (zero, negativo, NaN, infinito, texto, booleano), `test_chave_desconhecida_na_lembranca_continua_recusada`, `test_schema_copiado_e_identico_ao_dos_agents`, `test_agentes_simulados_aceitam_e_devolvem_os_campos_novos`.
- [ ] Implementar com `Field(gt=0, allow_inf_nan=False)` no salário e `Literal` na pendência, mantendo `strict=True` e `extra="forbid"`; copiar o schema; ajustar os agentes simulados.
- [ ] Commit: `feat: lembrança aceita pergunta_pendente e salario_informado dos agents (#39)`.

### Task 2: persistência ponta a ponta, apagar com a conversa e documentação

**Arquivos:** `tests/` (conversas e perguntas), `AGENTS.md`.

- [ ] Testes: `test_lembranca_com_campos_novos_e_guardada_e_reenviada_aos_agents` (agentes simulados registram o pedido seguinte), `test_lembranca_antiga_sem_campos_novos_e_reenviada_igual`, `test_salario_lembrado_some_ao_apagar_a_conversa_e_a_conta`, `test_salario_lembrado_nao_aparece_no_log` (caplog) e `test_salario_lembrado_nao_aparece_no_erro_422_nem_500`.
- [ ] Documentar em `AGENTS.md` (contrato com os agents e a lembrança com salário, retenção igual à da conversa); ajustar o que falta para o conjunto passar.
- [ ] Commit: `test: lembrança com salário é guardada, reenviada e apagada com a conversa (#39)`.
