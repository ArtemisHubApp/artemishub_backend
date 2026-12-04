from artemis_backend.domain import perfil
from artemis_backend.domain.plano import ESTADOS, ETAPAS, etapa_valida


def test_etapa_do_proprio_alvo_e_valida():
    assert etapa_valida("valor", "faixa")


def test_etapa_de_outro_alvo_e_alvo_desconhecido_sao_invalidos():
    assert not etapa_valida("valor", "bolsas")
    assert not etapa_valida("x", "faixa")


def test_tres_etapas_por_alvo_e_alvos_do_perfil():
    assert set(ETAPAS) == set(perfil.ALVOS)
    assert all(len(etapas) == 3 for etapas in ETAPAS.values())


def test_estados_e_ordem_das_etapas():
    assert ESTADOS == ("nao_iniciada", "em_andamento", "concluida")
    assert ETAPAS["valor"] == ("faixa", "argumentos", "treino")
