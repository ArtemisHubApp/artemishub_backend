# Diagnóstico do banco de Oportunidades

S1/R3. Verificar a conectividade do runner e o esquema do banco de produção antes da primeira publicação.

No workflow Oportunidades, acione `testar_banco` manualmente. O job usa o environment oportunidades, o mesmo secret da publicação e consultas em transação somente leitura. Confirme que o job publicar foi pulado e que o diagnóstico passou antes de ativar a variável de publicação.
