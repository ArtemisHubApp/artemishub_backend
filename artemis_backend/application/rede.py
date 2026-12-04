"""Rede Artemis (backend#47): publicar, listar, curtir, salvar, comentar e excluir o que é dela."""

import asyncio
import uuid
from collections.abc import Callable
from dataclasses import dataclass

from artemis_backend.application.portas import RepositorioRede
from artemis_backend.domain.conversa import PosicaoNaLista
from artemis_backend.domain.rede import (
    MAXIMO_DE_COMENTARIOS,
    POR_PAGINA,
    TAMANHO_DA_PUBLICACAO,
    TAMANHO_DO_COMENTARIO,
    TEMAS,
    Comentario,
    Curtidas,
    ImagemPronta,
    NaoEncontrada,
    Publicacao,
    TemaInvalido,
    normalizar_busca,
    normalizar_descricao,
    normalizar_texto,
)


@dataclass(frozen=True)
class PaginaDePublicacoes:
    publicacoes: list[Publicacao]
    proxima: PosicaoNaLista | None


def posicao(publicacao: Publicacao) -> PosicaoNaLista:
    # O cursor das conversas tem duas datas; aqui as duas são a data da publicação.
    return PosicaoNaLista(publicacao.criada_em, publicacao.criada_em, publicacao.id)


def _existe[T](valor: T | None) -> T:
    if valor is None:
        raise NaoEncontrada
    return valor


class ServicoRede:
    def __init__(
        self, repositorio: RepositorioRede, recodificar: Callable[[bytes], ImagemPronta]
    ) -> None:
        self._repositorio = repositorio
        self._recodificar = recodificar

    async def listar(
        self,
        usuaria_id: uuid.UUID,
        tema: str | None,
        salvas: bool,
        depois_de: PosicaoNaLista | None,
        busca: str | None = None,
    ) -> PaginaDePublicacoes:
        if tema is not None and tema not in TEMAS:
            raise TemaInvalido(tema)
        # Uma a mais só para saber se há próxima página.
        linhas = await self._repositorio.listar(
            usuaria_id, tema, salvas, POR_PAGINA + 1, depois_de, normalizar_busca(busca)
        )
        pagina = linhas[:POR_PAGINA]
        proxima = posicao(pagina[-1]) if len(linhas) > POR_PAGINA else None
        return PaginaDePublicacoes(pagina, proxima)

    async def publicar(
        self,
        usuaria_id: uuid.UUID,
        texto: str,
        tema: str,
        imagem: bytes | None,
        descricao: str | None,
    ) -> Publicacao:
        """Levanta TextoInvalido, TemaInvalido ou ImagemRecusada antes de gravar qualquer coisa."""
        limpo = normalizar_texto(texto, TAMANHO_DA_PUBLICACAO)
        if tema not in TEMAS:
            raise TemaInvalido(tema)
        # Pillow decodifica e reduz a imagem: fora do laço de eventos, para não travar as outras.
        pronta = await asyncio.to_thread(self._recodificar, imagem) if imagem is not None else None
        descricao = normalizar_descricao(descricao) if pronta else None
        return await self._repositorio.criar(
            usuaria_id, uuid.uuid4(), tema, limpo, pronta, descricao
        )

    async def excluir(self, usuaria_id: uuid.UUID, publicacao_id: uuid.UUID) -> None:
        if not await self._repositorio.excluir(usuaria_id, publicacao_id):
            raise NaoEncontrada

    async def curtir(
        self, usuaria_id: uuid.UUID, publicacao_id: uuid.UUID, ligar: bool
    ) -> Curtidas:
        return _existe(await self._repositorio.curtir(usuaria_id, publicacao_id, ligar))

    async def salvar(self, usuaria_id: uuid.UUID, publicacao_id: uuid.UUID, ligar: bool) -> bool:
        return _existe(await self._repositorio.salvar(usuaria_id, publicacao_id, ligar))

    async def comentarios(
        self, usuaria_id: uuid.UUID, publicacao_id: uuid.UUID
    ) -> list[Comentario]:
        return _existe(
            await self._repositorio.comentarios(usuaria_id, publicacao_id, MAXIMO_DE_COMENTARIOS)
        )

    async def comentar(
        self, usuaria_id: uuid.UUID, publicacao_id: uuid.UUID, texto: str
    ) -> Comentario:
        limpo = normalizar_texto(texto, TAMANHO_DO_COMENTARIO)
        return _existe(
            await self._repositorio.comentar(
                usuaria_id, publicacao_id, uuid.uuid4(), limpo, MAXIMO_DE_COMENTARIOS
            )
        )

    async def excluir_comentario(self, usuaria_id: uuid.UUID, comentario_id: uuid.UUID) -> None:
        if not await self._repositorio.excluir_comentario(usuaria_id, comentario_id):
            raise NaoEncontrada

    async def imagem(self, publicacao_id: uuid.UUID) -> bytes:
        return _existe(await self._repositorio.imagem(publicacao_id))
