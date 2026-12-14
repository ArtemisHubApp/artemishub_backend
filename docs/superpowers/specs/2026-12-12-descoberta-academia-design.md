# Descoberta diária de programas, projetos e eventos

S2. Consultar fontes oficiais na execução diária de Oportunidades para encontrar candidatos além do catálogo curado. Começar pelo calendário do Google Summer of Code, a listagem de projetos do Zooniverse e o calendário FOSDEM Fringe. A edição do FOSDEM acompanha o ano da última edição curada.

A descoberta informa categoria e link no resumo da execução. O catálogo curado define o que já é conhecido. O coletor compara URLs e, no calendário do Google, usa também o identificador da edição. Um candidato pode reaparecer diariamente até ser avaliado. A aprovação de preço, disponibilidade e formato ocorre na curadoria.

Cada fonte tem tempo limite independente. Uma falha gera diagnóstico no resumo e a publicação de vagas e do catálogo curado prossegue. Consultas externas são puladas quando a harness usa fixtures.

## Falhas e critérios de aceite

- Catálogo ilegível ou inválido gera falha na curadoria. Nesse caso, a descoberta recebe uma lista vazia, sem aproveitar cursos coletados por outros adaptadores.
- Uma falha inesperada na descoberta fica no diagnóstico informativo. O código de saída continua refletindo eventuais falhas das fontes de publicação.
- O relatório é emitido mesmo com falhas simultâneas da curadoria e da descoberta. O motor de banco é encerrado no fim.
- A gratuidade da ICPC refere-se à inscrição para mulheres, conforme a fonte. A regra consta no título e a documentação informa a cobrança geral.
- O campo de prazo guarda a data oficial de inscrição. Eventos sem prazo continuam sujeitos à revisão da curadoria após o término. Ocultação automática requer a data de encerramento para manter eventos de vários dias visíveis até o fim.
