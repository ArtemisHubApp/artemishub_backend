"""Dados de impacto: só com o consentimento vigente; apagar é retirar o consentimento."""

import uuid

from artemis_backend.application.portas import RepositorioDadosDeImpacto
from artemis_backend.domain.impacto import (
    VERSAO_DO_CONSENTIMENTO,
    ConsentimentoDesatualizado,
    DadosDeImpacto,
)


class ServicoDadosDeImpacto:
    def __init__(self, repositorio: RepositorioDadosDeImpacto) -> None:
        self._repositorio = repositorio

    async def obter(self, usuaria_id: uuid.UUID) -> DadosDeImpacto | None:
        return await self._repositorio.obter(usuaria_id)

    async def salvar(
        self,
        usuaria_id: uuid.UUID,
        faixa_idade: str | None,
        cor_raca: str | None,
        genero: str | None,
        versao: str,
    ) -> DadosDeImpacto:
        if versao != VERSAO_DO_CONSENTIMENTO:
            raise ConsentimentoDesatualizado
        return await self._repositorio.salvar(usuaria_id, faixa_idade, cor_raca, genero, versao)

    async def apagar(self, usuaria_id: uuid.UUID) -> None:
        await self._repositorio.apagar(usuaria_id)
