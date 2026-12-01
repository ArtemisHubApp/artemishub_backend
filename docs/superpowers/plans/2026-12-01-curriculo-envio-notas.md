# Notas da execução: envio de currículo (tarefas 1 a 4 de 2026-11-26-curriculo.md)

Diferenças em relação ao plano:

- **Sem `UploadFile` na rota:** ele grava em disco acima de 1 MB. O corpo é lido com limite e fica só em memória (`adapters/arquivo_enviado.py`).
- **Máscara:** e-mail com o "@" mal lido pelo OCR também sai; trecho de `retirar` que contém dado pessoal sai antes da máscara; 11 dígitos sem pontuação são CPF só com dígitos verificadores certos.
- **Migração 0005** cria só `curriculos`. Objetivo, competências e conversa do tipo `curriculo` vêm no PR seguinte, em outra migração.
- Leitor ocupado ou fora: 503 com `Retry-After`.
