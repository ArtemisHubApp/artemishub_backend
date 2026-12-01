"""Currículo: tipo real do arquivo, limites e a máscara obrigatória de dados pessoais."""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

TipoDeArquivo = Literal["pdf", "jpeg", "png"]
Origem = Literal["pdf_texto", "pdf_escaneado", "foto"]
Categoria = Literal["email", "telefone", "cpf", "cep", "nome", "endereco"]

TAMANHO_MAXIMO = 10 * 1024 * 1024
TEXTO_MAXIMO = 30_000
RETIRAR_MAXIMO = 20
MODELO_MAXIMO = 100

_ASSINATURAS: tuple[tuple[bytes, TipoDeArquivo], ...] = (
    (b"%PDF-", "pdf"),
    (b"\xff\xd8\xff", "jpeg"),
    (b"\x89PNG\r\n\x1a\n", "png"),
)

_EMAIL = re.compile(r"[^\s@<>()]+@[^\s@<>()]+\.[^\s@<>().,;]+")
# O OCR de foto troca o "@" por letras ou símbolos ("anaGexemplo.com.br"): uma palavra colada que
# termina em ".com" ou ".com.br" também sai. Endereço com "www." ou com caminho fica.
_EMAIL_MAL_LIDO = re.compile(
    r"(?<![\w./@-])(?!www\.)[\w.+()©®-]{4,}\.(?i:com)(?:\.(?i:br))?(?![\w/@]|\.\w)"
)
_CPF = re.compile(r"(?<!\d)\d{3}\.?\d{3}\.?\d{3}-?\d{2}(?!\d)")
_TELEFONE = re.compile(r"(?<![\d])(?:\+?55\s?)?\(?\d{2}\)?\s?(?:9\s?)?\d{4}[-\s]?\d{4}(?!\d)")
_CEP = re.compile(r"(?<!\d)\d{5}-?\d{3}(?!\d)")


def _cpf_valido(digitos: str) -> bool:
    d = [int(c) for c in digitos]
    return len(set(d)) > 1 and all(
        sum(d[i] * (n + 1 - i) for i in range(n)) * 10 % 11 % 10 == d[n] for n in (9, 10)
    )


def _mascara_de_cpf(achado: re.Match) -> str:
    # 11 dígitos sem pontuação são CPF ou celular com DDD: os dígitos verificadores decidem, e o
    # que não é CPF segue para a máscara de telefone.
    texto = achado.group()
    return "[CPF]" if not texto.isdigit() or _cpf_valido(texto) else texto


# CPF antes do telefone: 11 dígitos casam com os dois.
_MASCARAS = (
    (_EMAIL, "[e-mail]"),
    (_EMAIL_MAL_LIDO, "[e-mail]"),
    (_CPF, _mascara_de_cpf),
    (_TELEFONE, "[telefone]"),
    (_CEP, "[CEP]"),
)


class ArquivoRecusado(ValueError):
    def __init__(self, motivo: Literal["tipo", "tamanho"]) -> None:
        super().__init__(motivo)
        self.motivo = motivo


class TextoInvalido(ValueError):
    pass


class CurriculoInexistente(Exception):
    pass


@dataclass(frozen=True)
class TrechoPessoal:
    categoria: Categoria
    texto: str


@dataclass(frozen=True)
class LeituraDeCurriculo:
    texto: str
    origem: Origem
    modelo: str
    trechos: tuple[TrechoPessoal, ...]


@dataclass(frozen=True)
class Curriculo:
    texto: str
    origem: Origem
    modelo: str
    atualizado_em: datetime


def tipo_do_arquivo(inicio: bytes) -> TipoDeArquivo:
    """Pelo conteúdo: extensão e `Content-Type` são escolha de quem envia."""
    for assinatura, tipo in _ASSINATURAS:
        if inicio.startswith(assinatura):
            return tipo
    raise ArquivoRecusado("tipo")


def _conferir_texto(texto: str) -> None:
    if not texto.strip() or "\x00" in texto or len(texto) > TEXTO_MAXIMO:
        raise TextoInvalido("texto vazio, longo demais ou com caractere inválido")


def _tem_dado_pessoal(trecho: str) -> bool:
    return any(padrao.sub(substituto, trecho) != trecho for padrao, substituto in _MASCARAS)


def _retirar(texto: str, trechos: Sequence[str]) -> str:
    for trecho in trechos:
        texto = texto.replace(trecho, "[retirado]")
    return texto


def mascarar(texto: str, retirar: Sequence[str]) -> str:
    """E-mail, telefone, CPF e CEP saem sempre; `retirar` é o que a usuária escolheu tirar."""
    _conferir_texto(texto)
    if len(retirar) > RETIRAR_MAXIMO:
        raise TextoInvalido("trechos demais para retirar")
    # Um trecho que contém dado pessoal (o e-mail mal lido que o leitor marcou) sai antes e inteiro;
    # os outros saem depois, para não quebrar um telefone ou CPF antes de a máscara o reconhecer.
    escolhidos = sorted((t for t in retirar if t.strip()), key=len, reverse=True)
    com_dado = [t for t in escolhidos if _tem_dado_pessoal(t)]
    texto = _retirar(texto, com_dado)
    for padrao, substituto in _MASCARAS:
        texto = padrao.sub(substituto, texto)
    texto = _retirar(texto, [t for t in escolhidos if t not in com_dado])
    _conferir_texto(texto)
    return texto
