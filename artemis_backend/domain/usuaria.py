import re
import unicodedata
import uuid
from dataclasses import dataclass
from datetime import datetime

SENHA_MINIMA = 8
SENHA_MAXIMA = 128
NOME_MAXIMO = 40
_JUNTADORES = "\u200c\u200d"
# Parecem espaço mas não são: braille em branco e preenchimentos do hangul.
_PREENCHIMENTOS = "\u2800\u3164\u115f\u1160\uffa0"
_EMAIL_MAXIMO = 254
_FORMATO_EMAIL = re.compile(r"[^\s@\x00]+@[^\s@\x00]+\.[^\s@\x00]+")

# A equipe revisa o texto no ADR de LGPD.
CONSENTIMENTO = (
    "Guardamos suas conversas para você consultar depois. O texto das suas perguntas é "
    "enviado ao Google Gemini, para gerar a resposta. Para acompanhar a qualidade, o "
    "Langfuse recebe suas perguntas, as respostas da Artemis, informações tiradas delas "
    "(como ocupação e estado), o identificador da conversa e um código que identifica sua "
    "conta sem o seu e-mail. O nome com que você quer ser chamada poderá ser enviado aos "
    "dois, para a Artemis chamar você por ele. No plano gratuito do Gemini, o Google pode "
    "usar o texto enviado para melhorar os produtos dele. Você pode apagar conversas e a "
    "conta quando quiser; os registros no Langfuse permanecem. Se você enviar um currículo, "
    "guardamos só o texto que você conferir, sem e-mail, telefone, CPF e CEP; o arquivo é "
    "descartado na hora. Ele vem ligado nas conversas novas: o texto pode ir ao Google Gemini e "
    "ao Langfuse a cada pergunta, até você desligar na conversa ou apagar o currículo."
)


class EmailInvalido(ValueError):
    pass


class NomeInvalido(ValueError):
    pass


class SenhaInvalida(ValueError):
    pass


class ConsentimentoAusente(ValueError):
    pass


class EmailJaCadastrado(Exception):
    pass


class CredenciaisInvalidas(Exception):
    pass


class TokenInvalido(Exception):
    pass


@dataclass(frozen=True)
class Usuaria:
    id: uuid.UUID
    nome: str
    email: str
    senha_hash: str
    consentiu_em: datetime


def normalizar_email(email: str) -> str:
    """Tira espaços das pontas e põe em minúsculas; recusa o que não parece e-mail."""
    normalizado = email.strip().lower()
    if len(normalizado) > _EMAIL_MAXIMO or not _FORMATO_EMAIL.fullmatch(normalizado):
        raise EmailInvalido("E-mail inválido")
    try:
        normalizado.encode("utf-8")
    except UnicodeEncodeError:
        # Surrogate solto: não vira UTF-8, então o banco nem o log conseguiriam tratá-lo.
        raise EmailInvalido("E-mail inválido") from None
    return normalizado


def normalizar_nome(nome: str) -> str:
    """Tira espaços das pontas, reduz os repetidos a um; recusa vazio, longo ou com controle."""
    if any(_e_invisivel(letra) for letra in nome):
        raise NomeInvalido("Nome inválido")
    normalizado = " ".join(unicodedata.normalize("NFC", nome).split())
    # Exige algo que se vê: letra, número ou símbolo (marca solta não conta).
    if not 1 <= len(normalizado) <= NOME_MAXIMO or not any(
        unicodedata.category(letra)[0] in "LNS" for letra in normalizado
    ):
        raise NomeInvalido("Nome inválido")
    return normalizado


def _e_invisivel(letra: str) -> bool:
    categoria = unicodedata.category(letra)
    if categoria in ("Cc", "Cs"):  # controle (inclusive NUL); surrogate, que não vira UTF-8
        return True
    if categoria == "Cf":  # formatação: só ZWNJ e ZWJ têm uso em nomes e emojis
        return letra not in _JUNTADORES
    return letra in _PREENCHIMENTOS


def validar_senha(senha: str) -> None:
    if not SENHA_MINIMA <= len(senha) <= SENHA_MAXIMA:
        raise SenhaInvalida(f"A senha deve ter de {SENHA_MINIMA} a {SENHA_MAXIMA} caracteres")
