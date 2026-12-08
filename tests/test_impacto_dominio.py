from artemis_backend.domain.impacto import (
    CORES_OU_RACAS,
    FAIXAS_DE_IDADE,
    GENEROS,
    TEXTO_DO_CONSENTIMENTO,
    VERSAO_DO_CONSENTIMENTO,
)


def test_listas_do_desenho():
    assert FAIXAS_DE_IDADE == (
        "menos_de_18",
        "de_18_a_24",
        "de_25_a_34",
        "de_35_a_44",
        "de_45_a_54",
        "55_ou_mais",
        "nao_informado",
    )
    assert CORES_OU_RACAS == ("branca", "preta", "parda", "amarela", "indigena", "nao_informado")
    assert GENEROS == ("mulher_cis", "mulher_trans", "nao_binaria", "outra", "nao_informado")


def test_consentimento_versionado():
    assert VERSAO_DO_CONSENTIMENTO == "2026-12-03"
    assert TEXTO_DO_CONSENTIMENTO.startswith("Autorizo o uso destas respostas, sem meu nome")
