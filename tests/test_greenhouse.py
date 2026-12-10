import pytest
from pydantic import ValidationError

from artemis_backend.adapters.greenhouse import FonteGreenhouse, interpretar

FONTE = FonteGreenhouse(chave="fixture", board="fixture", organizacao="Empresa Fictícia")


def vaga(**campos):
    return {
        "id": 1,
        "title": "Engenheira de software",
        "content": "",
        "absolute_url": "https://example.com/vaga",
        "location": {"name": "Remoto, Brasil"},
        **campos,
    }


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("<p>Vaga exclusiva para mulheres.</p>", True),
        ("Esta não é uma vaga exclusiva para mulheres.", False),
        ("Vaga para mulheres e homens.", False),
        ("Women are encouraged to apply.", False),
    ],
)
def test_afirmativa_exige_evidencia_explicita(texto, esperado):
    itens, _, _ = interpretar(FONTE, {"jobs": [vaga(content=texto)], "meta": {"total": 1}})
    assert itens[0].afirmativa is esperado


def test_preserva_datas_da_fonte_e_campos_ausentes():
    dados = vaga(first_published="2026-12-01T20:30:00Z", application_deadline="2026-12-10")
    itens, _, _ = interpretar(FONTE, {"jobs": [dados], "meta": {"total": 1}})
    (item,) = itens
    assert str(item.publicada_em) == "2026-12-01"
    assert str(item.inscricoes_ate) == "2026-12-10"
    assert item.cbo is None and item.uf is None and item.cidade is None


@pytest.mark.parametrize(
    "url",
    ["http://example.com", "https://example.com@invalid.test", "https://example.com\t", "https://"],
)
def test_link_invalido_invalida_snapshot(url):
    with pytest.raises(ValidationError):
        interpretar(FONTE, {"jobs": [vaga(absolute_url=url)], "meta": {"total": 1}})


@pytest.mark.parametrize("total", [0, 2])
def test_total_incompativel_invalida_snapshot(total):
    with pytest.raises(ValueError, match="incompleto"):
        interpretar(FONTE, {"jobs": [vaga()], "meta": {"total": total}})


def test_quadro_aceita_content_nulo_e_ausente():
    nula = vaga(content=None, title="Vaga exclusiva para mulheres: Engenheira de software")
    ausente = vaga(id=2)
    del ausente["content"]
    itens, _, ids = interpretar(FONTE, {"jobs": [nula, ausente], "meta": {"total": 2}})
    assert ids == {"1", "2"}
    assert [item.afirmativa for item in itens] == [True, False]


@pytest.mark.parametrize(
    ("local", "cidade_esperada", "uf_esperada"),
    [
        ("Americana, São Paulo, Brazil", "Americana", "SP"),
        ("Campinas, SP; Brasil", "Campinas", "SP"),
        ("Sorriso, São Paulo, Brazil", None, "SP"),
        ("Belo Horizonte, MG; Curitiba, PR", None, None),
        ("Curitiba or São Paulo | Hybrid", None, None),
        ("Curitiba | Hybrid", "Curitiba", "PR"),
        ("Brazil (Remote)", None, None),
    ],
)
def test_extrai_cidade_e_uf_sem_falso_positivo(local, cidade_esperada, uf_esperada):
    itens, _, _ = interpretar(
        FONTE, {"jobs": [vaga(location={"name": local})], "meta": {"total": 1}}
    )
    (item,) = itens
    assert (item.cidade, item.uf) == (cidade_esperada, uf_esperada)


@pytest.mark.parametrize(
    ("titulo", "nivel_esperado"),
    [
        ("Estágio em Engenharia de Dados", "estagio"),
        ("Data Intern - Brasil", "estagio"),
        ("Desenvolvedora Backend Júnior", "junior"),
        ("Engenheira de Software Plena", "pleno"),
        ("Staff Backend Software Engineer", "senior"),
    ],
)
def test_reconhece_novos_cargos_stem_e_niveis(titulo, nivel_esperado):
    itens, _, _ = interpretar(FONTE, {"jobs": [vaga(title=titulo)], "meta": {"total": 1}})
    (item,) = itens
    assert item.nivel == nivel_esperado
