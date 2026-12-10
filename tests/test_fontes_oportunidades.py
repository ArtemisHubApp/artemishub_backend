import pytest

from artemis_backend.adapters.greenhouse import FonteGreenhouse
from artemis_backend.adapters.lever import interpretar_lever, interpretar_paginas
from artemis_backend.domain.oportunidades import identidade_url


def test_identidade_preserva_parametro_que_distingue_vaga():
    assert identidade_url("https://example.com/vagas?id=1&utm_source=site#top") == (
        "https://example.com/vagas?id=1"
    )
    assert identidade_url("https://example.com/vagas?id=1") != identidade_url(
        "https://example.com/vagas?id=2"
    )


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


def test_lever_reconhece_pais_estruturado_em_vaga_remota():
    fonte = FonteGreenhouse(chave="fixture", board="fixture", organizacao="Empresa Fictícia")
    itens, lidas, completa = interpretar_lever(
        fonte,
        [
            [
                {
                    "id": "1",
                    "text": "Software Engineer",
                    "country": "BR",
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
    assert item.uf is None and item.cbo is None
