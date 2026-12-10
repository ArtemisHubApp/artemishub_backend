# Fontes de oportunidades

Data da conferência 08/12/2026. A leitura da documentação e das páginas de carreira confirma o canal técnico. A autorização ao Artemis para coletar e republicar segue pendente em cada fonte.

| Fonte | Quadro e campos | Pendência |
| --- | --- | --- |
| QuintoAndar | [Greenhouse, quintoandar](https://job-boards.greenhouse.io/quintoandar), campos GH abaixo | Autorização do empregador |
| Wellhub | [Greenhouse, gympass](https://job-boards.greenhouse.io/gympass), campos GH | Autorização do empregador |
| Brex | [Greenhouse, brex](https://job-boards.greenhouse.io/brex), campos GH | Autorização e cobertura STEM no Brasil |
| SumUp | [Greenhouse, sumup](https://job-boards.greenhouse.io/sumup), campos GH | Autorização do empregador |
| VTEX | [Greenhouse, vtex](https://job-boards.greenhouse.io/vtex), campos GH | Autorização do empregador |
| Ebury | [Greenhouse, ebury](https://job-boards.greenhouse.io/ebury), campos GH | Autorização e cobertura STEM no Brasil |
| Datadog | [Greenhouse, datadog](https://job-boards.greenhouse.io/datadog), campos GH | Autorização e cobertura STEM no Brasil |
| CI&T | [Lever, ciandt](https://jobs.lever.co/ciandt), campos LV abaixo | Autorização do empregador e smoke test do JSON |
| Handoff | [Lever, handoff](https://jobs.lever.co/handoff), campos LV | Autorização do empregador e smoke test do JSON |
| Gupy | [Integração de parceiros](https://developers.gupy.io/v2.0/docs/integra%C3%A7%C3%A3o-com-job-boards-parceiros), feed de vagas fornecido ao parceiro | Aprovação, token, URL e amostra do contrato real |
| Comunidades GitHub | [Backend Brasil](https://github.com/backend-br/vagas), número, estado, título, texto e labels da issue. [Paginação REST](https://docs.github.com/en/rest/using-the-rest-api/using-pagination-in-the-rest-api) | Autorização do mantenedor e critério verificável por anúncio para empregador, localidade e link oficial. A licença do repositório não basta para anúncios de terceiros. Frontend Brasil e QA Brasil exigem verificação própria. |
| Adzuna | [Busca oficial](https://developer.adzuna.com/docs/search), ID, título, empresa, data, localização e URL de redirecionamento | Conta, cobertura BR, limite, licença para uso contínuo, atribuição e link original. [Termos](https://developer.adzuna.com/docs/terms_of_service) |
| Jooble | [REST oficial](https://help.jooble.org/en/support/solutions/articles/60001448238), ID, cargo, local, empresa, origem, link, atualização e total | Chave regional BR, condições de republicação e confirmação de link oficial. A documentação traz cota gratuita de 100 requisições diárias por chave regional. |
| Academia | Catálogo curado, tipo, título, organização, link, formato, preço e datas fornecidos pela curadoria | Aprovação do conteúdo para publicação real |

GH usa a [Job Board API](https://docs.greenhouse.io/job-board), com ID do anúncio, cargo, local, URL, texto e `meta.total`. Data de publicação e prazo entram apenas quando efetivamente fornecidos. Data de atualização não equivale a publicação. LV usa a [Postings API](https://github.com/Lever/postings-api), com ID, cargo, texto, categorias de local, modalidade quando presente e `hostedUrl`. Nenhum dos dois fornece CBO com associação demonstrada nos contratos consultados. O coletor usa o texto em memória para afirmações explícitas, sem republicá-lo.

A coleta só avança ausências em snapshots completos. Um vazio com observações ativas gera falha. Quadros limitados por configuração atualizam itens observados e nunca contam ausências. Quedas acentuadas são analisadas pelas contagens e não constituem um limiar automático neste ciclo.

## Medição

- Vagas ativas únicas: `total` de `GET /v1/oportunidades?tipo=vaga` sem outros filtros. Para auditoria no banco, a identidade é `coalesce(canonica_id,id)` e o grupo fica ativo enquanto tiver uma observação não arquivada e elegível por prazo na projeção da API.
- Novas por semana: agrupar pelo mínimo de `primeira` por identidade de vaga e semana em America/Sao_Paulo. A contagem resulta da primeira observação, ainda que a vaga seja arquivada depois.
- Cobertura por UF: comparar os totais da API por UF com o total nacional. Publicar separadamente o número com UF ausente.
- Afirmativas: usar `tipo=vaga&afirmativa=true` e dividir pelo total ativo único. Registrar data de medição e filtros.
- Saúde por fonte: `lidas`, `elegiveis`, `arquivadas`, `duplicadas`, `possiveis_duplicadas`, integridade e falhas no relatório. Contagens das fontes são de observações e não devem ser somadas como vagas únicas.

Os aliases preservam salvas e origem. Para registros anteriores à migração 0012, a deduplicação inicial agrupa URLs originalmente idênticas. A URL de identidade das observações é estável após a primeira gravação. Uma mudança de URL e coincidências de empresa, título e cidade exigem revisão. A ordenação `recentes` usa a data de publicação antes da paginação. A equipe ainda precisa decidir com o frontend se a primeira observação deve participar dessa ordem para registros sem data.

Para investigar o contador de correspondências duvidosas, compare as observações de origens diferentes no PostgreSQL. A consulta abaixo devolve pares para revisão e não altera o catálogo.

```sql
SELECT a.fonte_id, a.id_externo, b.fonte_id, b.id_externo
FROM oportunidades a
JOIN oportunidades b ON a.id < b.id AND a.fonte_id <> b.fonte_id
WHERE NOT a.arquivada AND NOT b.arquivada
  AND a.dados->>'tipo' = 'vaga' AND b.dados->>'tipo' = 'vaga'
  AND coalesce(a.canonica_id, a.id) <> coalesce(b.canonica_id, b.id)
  AND lower(unaccent(a.dados->>'organizacao')) = lower(unaccent(b.dados->>'organizacao'))
  AND lower(unaccent(a.dados->>'titulo')) = lower(unaccent(b.dados->>'titulo'))
  AND lower(unaccent(a.dados->>'cidade')) = lower(unaccent(b.dados->>'cidade'));
```

O filtro usa uma observação ativa que satisfaça todos os critérios e retorna apenas um item por identidade, mesmo quando mais de uma fonte passa. A primeira observação e o vínculo de salva são do grupo. A Academia aceita um arquivo curado vazio como lista completa confirmada pela curadoria. Um quadro ATS inesperadamente vazio passa por revisão.
