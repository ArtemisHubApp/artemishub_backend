import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import TypeAdapter, ValidationError

from artemis_backend.adapters.github_vagas import (
    extrair_organizacao,
    extrair_url_candidatura,
    interpretar_github,
)
from artemis_backend.adapters.github_vagas import (
    interpretar_paginas as interpretar_paginas_github,
)
from artemis_backend.adapters.greenhouse import FonteGreenhouse
from artemis_backend.adapters.lever import interpretar_lever, interpretar_paginas
from artemis_backend.domain.oportunidades import identidade_quadro, identidade_url


def test_identidade_preserva_parametro_que_distingue_vaga():
    assert identidade_url("https://example.com:443/vagas?id=1&utm_source=site&fbclid=x#top") == (
        "https://example.com/vagas?id=1"
    )
    assert identidade_url("https://example.com/vagas?gh_jid=10&gh_src=ref&gclid=1") == (
        "https://example.com/vagas?gh_jid=10"
    )
    assert identidade_url("https://example.com/vagas?id=1") != identidade_url(
        "https://example.com/vagas?id=2"
    )


def test_identidade_quadro_reconhece_greenhouse_e_lever():
    assert (
        identidade_quadro("https://job-boards.greenhouse.io/inter/jobs/123?gh_src=x")
        == "greenhouse:inter:123"
    )
    assert (
        identidade_quadro(
            "https://databricks.com/company/careers/open-positions/job?gh_jid=123",
            adaptador="greenhouse",
            board="databricks",
            id_externo="123",
        )
        == "greenhouse:databricks:123"
    )
    assert identidade_quadro("https://jobs.lever.co/ciandt/abc-123/apply") == "lever:ciandt:abc-123"
    assert identidade_quadro("https://example.com/vaga/123") is None


def test_paginacao_lever_recusa_pagina_ausente():
    with pytest.raises(ValueError, match="incompleta"):
        interpretar_paginas([[{"id": "x"}]], limite=1)


def test_teto_atingido_nao_e_snapshot_completo():
    assert interpretar_paginas([[{"id": "x"}]], limite=1, teto=1) == ([{"id": "x"}], False)


def test_paginacao_lever_recusa_repeticao_e_aceita_pagina_terminal():
    primeira = [{"id": "x"}]
    with pytest.raises(ValueError, match="repetida"):
        interpretar_paginas([primeira, primeira], limite=1)
    assert interpretar_paginas([primeira, []], limite=1) == (primeira, True)


def test_lever_reconhece_pais_estruturado_e_created_at():
    fonte = FonteGreenhouse(chave="fixture", board="fixture", organizacao="Empresa Fictícia")
    itens, lidas, completa = interpretar_lever(
        fonte,
        [
            [
                {
                    "id": "1",
                    "text": "Software Engineer",
                    "country": "BR",
                    "createdAt": 1796169600000,  # 2026-12-02T00:00:00Z
                    "hostedUrl": "https://example.com/vaga/1",
                    "categories": {"location": "Remote"},
                    "descriptionPlain": "",
                }
            ]
        ],
    )
    assert lidas == 1 and completa
    (item,) = itens
    assert item.id_externo == "1" and item.modelo == "remoto"
    assert str(item.publicada_em) == "2026-12-02"
    assert item.uf is None and item.cbo is None


def test_fonte_exige_expiracao_para_feed_limitado_e_config_real_desabilitado():
    with pytest.raises(ValidationError):
        FonteGreenhouse(chave="x", board="x", organizacao="X", teto=50)
    with pytest.raises(ValidationError):
        FonteGreenhouse(
            chave="gh",
            organizacao="Comunidade",
            adaptador="github_issues",
            repositorio="backend-br/vagas",
        )
    fontes = TypeAdapter(list[FonteGreenhouse]).validate_json(
        Path("config/oportunidades.json").read_bytes()
    )
    assert len(fontes) >= 40
    assert all(not fonte.publicada for fonte in fontes)
    assert len({fonte.chave for fonte in fontes}) == len(fontes)


def test_paginacao_github_recusa_incompleta_e_repetida():
    with pytest.raises(ValueError, match="incompleta"):
        interpretar_paginas_github([[{"number": 1}]], limite=1)
    primeira = [{"number": 1}]
    with pytest.raises(ValueError, match="repetida"):
        interpretar_paginas_github([primeira, primeira], limite=1)
    assert interpretar_paginas_github([primeira, []], limite=1) == (primeira, True)


def test_github_extrai_link_oficial_e_descarta_lixo_ou_estrangeira():
    assert extrair_organizacao("[Remoto] Pessoa Desenvolvedora Python na Empresa Alfa") == (
        "Empresa Alfa"
    )
    assert (
        extrair_url_candidatura(
            "Site: https://example.com e candidatura: https://job-boards.greenhouse.io/inter/jobs/99"
        )
        == "https://job-boards.greenhouse.io/inter/jobs/99"
    )
    fonte = FonteGreenhouse(
        chave="backend-br",
        organizacao="Backend Brasil",
        adaptador="github_issues",
        repositorio="backend-br/vagas",
        teto=100,
        expiracao_dias=30,
    )
    agora = datetime(2026, 12, 10, tzinfo=UTC)
    issues = [
        {
            "number": 100,
            "state": "open",
            "title": "[Recife - PE] Desenvolvedora Backend Python na Empresa Alfa",
            "body": "Vaga exclusiva para mulheres. Inscreva-se em https://example.com/vagas/100",
            "created_at": "2026-12-08T12:00:00Z",
            "labels": [{"name": "Pleno"}, {"name": "Remoto"}],
        },
        {
            "number": 101,
            "state": "open",
            "title": "[Cidade do México, México] Senior Software Engineer na Empresa Beta",
            "body": "https://example.com/jobs/101",
            "created_at": "2026-12-08T12:00:00Z",
            "labels": [],
        },
        {
            "number": 102,
            "state": "open",
            "title": "[Remoto] Software Engineer na Empresa Gama",
            "body": "Envie CV por e-mail apenas.",
            "created_at": "2026-12-08T12:00:00Z",
            "labels": [],
        },
        {
            "number": 103,
            "state": "open",
            "title": "[São Paulo] Software Engineer na Empresa Delta",
            "body": "https://example.com/jobs/103",
            "created_at": "2026-09-01T12:00:00Z",
            "labels": [],
        },
        {
            "number": 104,
            "state": "open",
            "title": "[Remoto] Software Engineer na Empresa Épsilon",
            "body": "https://example.com/jobs/104",
            "created_at": "2026-12-08T12:00:00Z",
            "labels": [{"name": "Stale"}],
        },
    ]
    itens, lidas, completa = interpretar_github(fonte, [issues], observada_em=agora)
    assert lidas == 5 and not completa
    (item,) = itens
    assert item.id_externo == "100"
    assert item.organizacao == "Empresa Alfa"
    assert item.cidade == "Recife" and item.uf == "PE"
    assert item.nivel == "pleno"
    assert item.afirmativa is True
    assert str(item.publicada_em) == "2026-12-08"
    assert json.loads(item.model_dump_json())["url"] == "https://example.com/vagas/100"
