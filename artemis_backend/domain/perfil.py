"""Perfil estruturado da usuária: esquema fechado, sem sexo, raça nem origem (backend#40).

Os códigos se repetem nos CHECK da migração 0007; mudou um, mude o outro.
"""

import unicodedata
from dataclasses import dataclass
from datetime import datetime

SITUACOES = ("estudo", "clt", "autonoma_pj", "estagio", "procurando", "empreendedora", "transicao")
FORMACOES = (
    "medio",
    "tecnico",
    "graduacao_andamento",
    "graduacao",
    "especializacao",
    "mestrado",
    "doutorado",
)
AREAS = (
    "software",
    "dados_ia",
    "infra_seguranca",
    "produto_design",
    "engenharias",
    "ciencias",
    "saude_bio",
    "descobrindo",
)
EXPERIENCIAS = ("nenhuma", "menos_de_1", "de_1_a_3", "de_3_a_6", "de_6_a_10", "mais_de_10")
UFS = (
    *"AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split(),
    "EX",
)
ALVOS = ("oportunidade", "valor", "proximo_passo")
# Na ordem em que avançam: o onboarding nunca volta para trás.
ESTADOS_DO_ONBOARDING = ("dispensado", "concluido")
MAXIMO_DE_AREAS = 3
TAMANHO_DO_CARGO = 80


def normalizar_cargo(texto: str | None) -> str | None:
    """Junta espaços; vazio vira None. Recusa controle, formatação invisível e mais de 80."""
    if texto is None:
        return None
    if any(unicodedata.category(c) in {"Cc", "Cf"} for c in texto):
        raise ValueError("cargo com caractere de controle")
    limpo = " ".join(texto.split())
    if not limpo:
        return None
    if len(limpo) > TAMANHO_DO_CARGO:
        raise ValueError(f"cargo com mais de {TAMANHO_DO_CARGO} caracteres")
    return limpo


def _ordem(estado: str | None) -> int:
    return 0 if estado is None else ESTADOS_DO_ONBOARDING.index(estado) + 1


def mais_avancado(guardado: str | None, enviado: str | None) -> str | None:
    return guardado if _ordem(guardado) >= _ordem(enviado) else enviado


@dataclass(frozen=True)
class Perfil:
    situacao: tuple[str, ...]
    formacao: str | None
    areas: tuple[str, ...]
    cargo: str | None
    experiencia: str | None
    uf: str | None
    alvo: str | None
    onboarding: str | None
    atualizado_em: datetime | None = None

    @classmethod
    def vazio(cls, onboarding: str | None = None) -> "Perfil":
        return cls((), None, (), None, None, None, None, onboarding)
