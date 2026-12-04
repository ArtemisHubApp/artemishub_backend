"""Etapas do roadmap do Início e seus estados (backend#46, RF-16).

Os códigos se repetem nos CHECK da migração 0010; mudou um, mude o outro.
"""

from dataclasses import dataclass
from datetime import datetime

ETAPAS: dict[str, tuple[str, ...]] = {
    "oportunidade": ("curriculo", "bolsas", "candidatura"),
    "valor": ("faixa", "argumentos", "treino"),
    "proximo_passo": ("destino", "caminhos", "primeiro_passo"),
}
ESTADOS = ("nao_iniciada", "em_andamento", "concluida")


class EtapaInvalida(ValueError):
    """Alvo, etapa ou estado fora das listas fechadas."""


def etapa_valida(alvo: str, etapa: str) -> bool:
    return etapa in ETAPAS.get(alvo, ())


@dataclass(frozen=True)
class EtapaGuardada:
    alvo: str
    etapa: str
    estado: str
    atualizado_em: datetime
