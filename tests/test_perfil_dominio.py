import pytest

from artemis_backend.domain.perfil import (
    AREAS,
    UFS,
    Perfil,
    mais_avancado,
    normalizar_cargo,
)


@pytest.mark.parametrize(
    "entrada,esperado",
    [
        (None, None),
        ("", None),
        ("   ", None),
        ("  analista   de  dados ", "analista de dados"),
        ("é" * 80, "é" * 80),
    ],
)
def test_normalizar_cargo(entrada, esperado):
    assert normalizar_cargo(entrada) == esperado


@pytest.mark.parametrize("entrada", ["é" * 81, "a\nb", "a\x00", "a​b"])
def test_normalizar_cargo_recusa(entrada):
    with pytest.raises(ValueError):
        normalizar_cargo(entrada)


@pytest.mark.parametrize(
    "guardado,enviado,esperado",
    [
        (None, None, None),
        (None, "dispensado", "dispensado"),
        ("dispensado", None, "dispensado"),
        ("dispensado", "concluido", "concluido"),
        ("concluido", "dispensado", "concluido"),
        ("concluido", None, "concluido"),
        ("concluido", "concluido", "concluido"),
    ],
)
def test_onboarding_nunca_volta(guardado, enviado, esperado):
    assert mais_avancado(guardado, enviado) == esperado


def test_listas_do_desenho():
    assert AREAS == (
        "software",
        "dados_ia",
        "infra_seguranca",
        "produto_design",
        "engenharias",
        "ciencias",
        "saude_bio",
        "descobrindo",
    )
    assert len(UFS) == 28 and UFS[-1] == "EX"


def test_perfil_vazio():
    vazio = Perfil.vazio()
    assert vazio.situacao == () and vazio.areas == () and vazio.onboarding is None
