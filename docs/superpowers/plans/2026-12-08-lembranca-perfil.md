# Lembrança com o perfil do modelo salarial (backend#53): plano

Tamanho S1, risco R3 (dados pessoais e contrato entre repositórios).

## Contexto

Desde o artemishub_agents#105, os agents devolvem na `lembranca` o perfil usado pelo modelo de faixa salarial: `cbo`, `horas_semanais`, `experiencia_anos` e `escolaridade`. Eles só mandam esses campos com `ARTEMIS_LEMBRANCA_ESTENDIDA=1`, porque o `_Lembranca` do backend usa `extra="forbid"`. Com a chave desligada, a faixa só aparece quando a usuária manda tudo numa mensagem.

## O que muda

1. `_Lembranca` aceita os 4 campos, opcionais, com as validações do contrato: `cbo` com 6 dígitos, `horas_semanais` de 1 a 80, `experiencia_anos` de 0 a 60 (sem NaN nem infinito) e `escolaridade` nas categorias da RAIS. Continua recusando chave desconhecida.
2. `contratos/responder.v1.schema.json` copiado do agents e `SHA256_DO_SCHEMA_DOS_AGENTS` atualizado.
3. Agentes simulados (`ferramentas/agentes_simulados/pedido.py`) aceitam os mesmos campos no pedido.
4. Sem migração: a lembrança já é `jsonb` da conversa.

## Testes (antes do código)

- [x] `test_agentes_http.py`: amostras válidas (todos, alguns, nulos, limites) e inválidas (cbo com 5 ou 7 dígitos, com letra, número; horas 0, 81, texto, booleano; experiência negativa, 61, texto; escolaridade desconhecida) no adaptador e no schema.
- [x] `test_agentes_simulados_recusas.py`: as mesmas regras no simulador e no schema.
- [x] `test_lembranca_com_salario.py`: o perfil é guardado e volta aos agents; perfil não aparece no log.

## Dados pessoais e rollback

O perfil segue a regra do salário informado (#39): só no `jsonb` da conversa e de volta aos agents dessa conversa, some ao apagar a conversa ou a conta, nunca em log nem em erro. Entra no ADR de LGPD (docs#51).

Rollback: desligar `ARTEMIS_LEMBRANCA_ESTENDIDA` nos agents (orchestration#38 e deploy) e depois reverter este PR. As lembranças já guardadas com o perfil continuam sendo enviadas aos agents, cujo pedido sempre aceitou esses campos, e a resposta seguinte, sem eles, substitui a guardada.
