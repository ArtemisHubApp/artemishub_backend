import pytest

from artemis_backend.domain.rede import (
    TAMANHO_DA_DESCRICAO,
    TAMANHO_DA_PUBLICACAO,
    TAMANHO_DO_COMENTARIO,
    TEMAS,
    TextoInvalido,
    normalizar_descricao,
    normalizar_texto,
)


def test_temas_e_limites():
    assert TEMAS == ("carreira", "trocas", "mentoria")
    assert (TAMANHO_DA_PUBLICACAO, TAMANHO_DO_COMENTARIO, TAMANHO_DA_DESCRICAO) == (1000, 500, 300)


def test_tira_espacos_em_volta_e_mantem_quebras_internas():
    assert normalizar_texto("  oi\nvocê  ", 1000) == "oi\nvocê"


def test_aceita_exatamente_o_limite():
    assert normalizar_texto("a" * 1000, 1000) == "a" * 1000


@pytest.mark.parametrize("texto", ["", "   ", "\n\n", "a" * 1001, "oi\x07", "oi​"])
def test_recusa_vazio_longo_e_controle(texto):
    with pytest.raises(TextoInvalido):
        normalizar_texto(texto, 1000)


def test_descricao_vazia_vira_none():
    assert normalizar_descricao(None) is None
    assert normalizar_descricao("  ") is None
    assert normalizar_descricao(" Gráfico de barras ") == "Gráfico de barras"


def test_descricao_longa_e_recusada():
    with pytest.raises(TextoInvalido):
        normalizar_descricao("a" * 301)


def test_area_e_o_rotulo_da_primeira_area_com_rotulo():
    from artemis_backend.domain.rede import rotulo_da_area

    assert rotulo_da_area(["dados_ia", "software"]) == "Dados e IA"
    assert rotulo_da_area(["descobrindo", "software"]) == "Desenvolvimento de software"
    assert rotulo_da_area(["descobrindo"]) is None
    assert rotulo_da_area([]) is None
