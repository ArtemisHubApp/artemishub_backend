# Descoberta diária de cursos da Academia Artemis

S2. A DAG consulta catálogos oficiais a cada execução e persiste cursos com a mesma infraestrutura de snapshots das vagas.

A API do Microsoft Learn fornece trilhas em português. O Curso em Vídeo fornece um catálogo público de cursos gratuitos. Cada adaptador usa um identificador estável e links oficiais. O banco recebe snapshots separados; consultas parciais, vazias ou indisponíveis não arquivam os cursos existentes.

O catálogo curado de 42 cursos e sete fontes é importado na mesma execução, via `ARTEMIS_ACADEMIA`. A API agrupa cursos por URL oficial, mantendo a identidade usada nas salvas. O contrato da Academia segue igual. Santander e SENAI dependem da verificação de um canal de descoberta por oferta. O aviso de idioma depende de metadados do conteúdo e de uma mudança no contrato da página.
