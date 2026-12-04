from typing import Literal

from pydantic import BaseModel, ConfigDict

from artemis_backend.adapters.esquemas_conversas import DataUtc
from artemis_backend.domain import plano as p
from artemis_backend.domain.perfil import ALVOS
from artemis_backend.domain.plano import EtapaGuardada

Alvo = Literal[ALVOS]
Etapa = Literal[tuple(e for etapas in p.ETAPAS.values() for e in etapas)]
Estado = Literal[p.ESTADOS]


class PedidoEtapa(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    estado: Estado


class EtapaSaida(BaseModel):
    alvo: Alvo
    etapa: Etapa
    estado: Estado
    atualizado_em: DataUtc

    @classmethod
    def de(cls, guardada: EtapaGuardada) -> "EtapaSaida":
        return cls(
            alvo=guardada.alvo,
            etapa=guardada.etapa,
            estado=guardada.estado,
            atualizado_em=guardada.atualizado_em,
        )


class PlanoSaida(BaseModel):
    """Só as etapas com linha guardada; as que faltam valem `nao_iniciada`."""

    etapas: list[EtapaSaida]
