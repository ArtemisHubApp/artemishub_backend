"""Estado das etapas do roadmap do alvo (backend#46, RF-16)."""

import uuid

from artemis_backend.application.portas import RepositorioPlanos
from artemis_backend.domain.plano import ESTADOS, EtapaGuardada, EtapaInvalida, etapa_valida


class ServicoPlanos:
    def __init__(self, repositorio: RepositorioPlanos) -> None:
        self._repositorio = repositorio

    async def obter(self, usuaria_id: uuid.UUID) -> list[EtapaGuardada]:
        """Só as etapas com linha; as que faltam valem `nao_iniciada` para quem lê."""
        return await self._repositorio.listar(usuaria_id)

    async def mudar(
        self, usuaria_id: uuid.UUID, alvo: str, etapa: str, estado: str
    ) -> EtapaGuardada:
        if not etapa_valida(alvo, etapa) or estado not in ESTADOS:
            raise EtapaInvalida
        return await self._repositorio.gravar(usuaria_id, alvo, etapa, estado)
