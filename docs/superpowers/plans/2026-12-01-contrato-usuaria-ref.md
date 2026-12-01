# Contrato responder v1 com `usuaria_ref` (artemishub_backend#34)

**Spec e plano completos:** no `artemishub_agents`, `docs/superpowers/specs/2026-12-01-api-responder-design.md` e `docs/superpowers/plans/2026-12-01-api-responder.md` (Tarefa 5). Risco R3 (dado pessoal pseudonimizado e consentimento).

## O que muda aqui

- `domain/rastreio.py`: `referencia_para_rastreio(usuaria_id, segredo)`, HMAC-SHA256 com chave derivada de `ARTEMIS_JWT_SEGREDO`.
- `usuaria_ref` no pedido aos agents; `trace_id` pode vir nulo.
- `contratos/responder.v1.schema.json` igual ao dos agents; agentes simulados atualizados.
- Consentimento ganha a frase sobre o código no Langfuse.
- Nenhuma rota, campo ou código de erro da API pública muda.

## Critérios de aceite

- Mesma usuária, mesmo `usuaria_ref`; id e e-mail nunca saem do backend.
- Testes de contrato passando nos dois lados; `contratos/openapi.json` sem mudança.

## Rollback

Reverter o PR. Não há migração nem mudança de banco. Reverter só este lado é seguro: os agents tratam `usuaria_ref` como opcional.
