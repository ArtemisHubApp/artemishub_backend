"""Envio, conferência e guarda do currículo. O arquivo só passa pela memória."""

import uuid
from collections.abc import Sequence

from artemis_backend.application.portas import Leitor, RepositorioCurriculos
from artemis_backend.domain.curriculo import (
    Curriculo,
    CurriculoInexistente,
    LeituraDeCurriculo,
    Origem,
    mascarar,
    tipo_do_arquivo,
)


class ServicoCurriculos:
    def __init__(self, repositorio: RepositorioCurriculos, leitor: Leitor) -> None:
        self._repositorio = repositorio
        self._leitor = leitor

    async def ler(self, conteudo: bytes) -> LeituraDeCurriculo:
        """Nada é guardado: a usuária confere o texto antes."""
        return await self._leitor.ler(conteudo, tipo_do_arquivo(conteudo[:8]))

    async def salvar(
        self,
        usuaria_id: uuid.UUID,
        texto: str,
        origem: Origem,
        modelo: str,
        retirar: Sequence[str],
    ) -> Curriculo:
        return await self._repositorio.salvar(usuaria_id, mascarar(texto, retirar), origem, modelo)

    async def obter(self, usuaria_id: uuid.UUID) -> Curriculo:
        curriculo = await self._repositorio.obter(usuaria_id)
        if curriculo is None:
            raise CurriculoInexistente
        return curriculo

    async def apagar(self, usuaria_id: uuid.UUID) -> None:
        if not await self._repositorio.apagar(usuaria_id):
            raise CurriculoInexistente
