import pytest

from artemis_backend.domain.curriculo import (
    ArquivoRecusado,
    TextoInvalido,
    mascarar,
    tipo_do_arquivo,
)


@pytest.mark.parametrize(
    "inicio,tipo",
    [(b"%PDF-1.7\n", "pdf"), (b"\xff\xd8\xff\xe0", "jpeg"), (b"\x89PNG\r\n\x1a\n", "png")],
)
def test_tipo_pelo_conteudo(inicio, tipo):
    assert tipo_do_arquivo(inicio) == tipo


@pytest.mark.parametrize("inicio", [b"PK\x03\x04", b"GIF89a", b"", b"%PD"])
def test_tipo_desconhecido_e_recusado(inicio):
    with pytest.raises(ArquivoRecusado) as erro:
        tipo_do_arquivo(inicio)
    assert erro.value.motivo == "tipo"


@pytest.mark.parametrize(
    "pessoal,substituto",
    [
        ("ana.souza+cv@exemplo.com.br", "[e-mail]"),
        ("(61) 9 9876-5432", "[telefone]"),
        ("+55 61 98765-4321", "[telefone]"),
        ("61987654321", "[telefone]"),
        ("(61) 3333-4444", "[telefone]"),
        ("123.456.789-09", "[CPF]"),
        ("12345678909", "[CPF]"),
        ("70040-010", "[CEP]"),
        ("70040010", "[CEP]"),
        # o OCR de uma foto troca o "@" por letras: ainda é e-mail
        ("anasouzaGexemplo.com.br", "[e-mail]"),
        ("ana.souza(Dexemplo.com", "[e-mail]"),
    ],
)
def test_mascara_obrigatoria(pessoal, substituto):
    assert mascarar(f"Contato: {pessoal} fim", []) == f"Contato: {substituto} fim"


@pytest.mark.parametrize(
    "texto",
    [
        "Estágio 2021-2023, nota 9,5, 40 h semanais",
        "Habilidades: ASP.NET, C#, Node.js",
        "Portfólio em www.exemplo.com e linkedin.com/in/ficticia",
    ],
)
def test_o_que_nao_e_dado_pessoal_fica(texto):
    assert mascarar(texto, []) == texto


def test_retirar_e_escolha_da_usuaria():
    texto = "Ana Souza\nSQN 210 Bloco B\nPython, SQL"
    esperado = "[retirado]\n[retirado]\nPython, SQL"
    assert mascarar(texto, ["Ana Souza", "SQN 210 Bloco B", ""]) == esperado


def test_sem_retirar_nome_fica():
    assert mascarar("Ana Souza\nPython", []) == "Ana Souza\nPython"


@pytest.mark.parametrize("texto", ["", "   \n", "a\x00b", "x" * 30_001])
def test_texto_invalido(texto):
    with pytest.raises(TextoInvalido):
        mascarar(texto, [])


def test_retirar_demais_e_invalido():
    with pytest.raises(TextoInvalido):
        mascarar("texto", ["a"] * 21)


def test_trecho_com_dado_pessoal_sai_inteiro_antes_da_mascara():
    # O leitor marca o e-mail mal lido inteiro; a máscara antes deixaria o começo dele no texto.
    texto = "renata pradoGexemplo.com.br | Python"
    assert mascarar(texto, ["renata pradoGexemplo.com.br"]) == "[retirado] | Python"


def test_trecho_comum_nao_atrapalha_a_mascara_obrigatoria():
    assert mascarar("Fone (61) 99812-3047", ["99812"]) == "Fone [telefone]"
