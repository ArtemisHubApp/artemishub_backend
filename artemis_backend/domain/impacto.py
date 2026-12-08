"""Dados de impacto: opcionais, fora do perfil, nunca enviados aos agents (ADR-016).

Os códigos se repetem nos CHECK da migração 0007; mudou um, mude o outro.
"""

from dataclasses import dataclass
from datetime import datetime

FAIXAS_DE_IDADE = (
    "menos_de_18",
    "de_18_a_24",
    "de_25_a_34",
    "de_35_a_44",
    "de_45_a_54",
    "55_ou_mais",
    "nao_informado",
)
CORES_OU_RACAS = ("branca", "preta", "parda", "amarela", "indigena", "nao_informado")
GENEROS = ("mulher_cis", "mulher_trans", "nao_binaria", "outra", "nao_informado")

# Provisório até o ADR de LGPD (docs#51). Mudou o texto, suba a versão.
VERSAO_DO_CONSENTIMENTO = "2026-12-03"
TEXTO_DO_CONSENTIMENTO = (
    "Autorizo o uso destas respostas, sem meu nome, nas estatísticas de impacto da Artemis. "
    "Elas ficam separadas do meu perfil, não vão para a IA e posso apagá-las quando quiser "
    "em Minha conta."
)


class ConsentimentoDesatualizado(Exception):
    """A tela mostrou outro texto de autorização: ela precisa ler e autorizar de novo."""


@dataclass(frozen=True)
class DadosDeImpacto:
    faixa_idade: str | None
    cor_raca: str | None
    genero: str | None
    consentiu_em: datetime
