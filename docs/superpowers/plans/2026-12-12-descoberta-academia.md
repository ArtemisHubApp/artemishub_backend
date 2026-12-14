# Plano de descoberta diária da Academia

- Extrair links de projetos, eventos e edições do programa a partir das páginas oficiais.
- Comparar com o catálogo curado e registrar candidatos no relatório existente.
- Simular links repetidos, eventos passados e falhas parciais. Conferir os formatos com HTML recebido das fontes reais.

## Validação da revisão

1. Usar um catálogo inválido no coletor real com fontes externas simuladas. Confirmar relatório de falha e ausência de itens curados na descoberta.
2. Simular falha inesperada na descoberta no mesmo cenário. Confirmar que o resumo informa o erro por classe e que o motor encerra.
3. Conferir o filtro de gratuidade da ICPC contra a isenção oficial para mulheres. Preservar os campos de data sem fabricar prazos.
4. Rodar Ruff, os testes do backend e a harness do workflow com publicação desabilitada.
