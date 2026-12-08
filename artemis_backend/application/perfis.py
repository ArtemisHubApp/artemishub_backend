"""Perfil estruturado do onboarding (backend#42, primeira entrega da #40)."""

import uuid

from artemis_backend.application.portas import RepositorioPerfis
from artemis_backend.domain.perfil import Perfil


class ServicoPerfis:
    def __init__(self, repositorio: RepositorioPerfis) -> None:
        self._repositorio = repositorio

    async def obter(self, usuaria_id: uuid.UUID) -> Perfil:
        """Sem linha, o perfil vazio: o front lê `onboarding` None como "ainda não viu"."""
        return await self._repositorio.obter(usuaria_id) or Perfil.vazio()

    async def salvar(self, usuaria_id: uuid.UUID, perfil: Perfil) -> Perfil:
        return await self._repositorio.salvar(usuaria_id, perfil)

    async def apagar(self, usuaria_id: uuid.UUID) -> None:
        await self._repositorio.apagar_respostas(usuaria_id)
