"""Rede Artemis no Postgres (backend#47). Nada daqui vai aos agents, ao Langfuse nem aos logs."""

import uuid
from dataclasses import astuple

from sqlalchemy import Select, delete, exists, func, select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from artemis_backend.adapters.tabelas import (
    ComentarioDaRede,
    CurtidaDaRede,
    ImagemDaRede,
    Perfil,
    SalvaDaRede,
    Usuaria,
)
from artemis_backend.adapters.tabelas import (
    Publicacao as LinhaPublicacao,
)
from artemis_backend.domain.conversa import PosicaoNaLista
from artemis_backend.domain.rede import (
    COM_ACENTO,
    SEM_ACENTO,
    Autora,
    Comentario,
    Curtidas,
    ImagemPronta,
    LimiteDeComentarios,
    Publicacao,
    rotulo_da_area,
)
from artemis_backend.domain.usuaria import TokenInvalido

_ORDEM = (LinhaPublicacao.criada_em, LinhaPublicacao.id)


def _total(tabela: type, publicacao_id) -> object:
    return (
        select(func.count())
        .select_from(tabela)
        .where(tabela.publicacao_id == publicacao_id)
        .scalar_subquery()
    )


def _dela(tabela: type, usuaria_id: uuid.UUID) -> object:
    return exists().where(
        tabela.publicacao_id == LinhaPublicacao.id, tabela.usuaria_id == usuaria_id
    )


def _consulta(usuaria_id: uuid.UUID) -> Select:
    """Publicações com autora (apelido e áreas, nunca e-mail), imagem e contagens."""
    return (
        select(
            LinhaPublicacao,
            Usuaria.nome,
            Perfil.areas,
            ImagemDaRede.publicacao_id.is_not(None).label("tem_imagem"),
            ImagemDaRede.descricao,
            _total(CurtidaDaRede, LinhaPublicacao.id).label("curtidas"),
            _dela(CurtidaDaRede, usuaria_id).label("curtida"),
            _dela(SalvaDaRede, usuaria_id).label("salva"),
            _total(ComentarioDaRede, LinhaPublicacao.id).label("comentarios"),
        )
        .join(Usuaria, Usuaria.id == LinhaPublicacao.usuaria_id)
        .outerjoin(Perfil, Perfil.usuaria_id == LinhaPublicacao.usuaria_id)
        .outerjoin(ImagemDaRede, ImagemDaRede.publicacao_id == LinhaPublicacao.id)
    )


def _autora(nome: str, areas: list[str] | None) -> Autora:
    return Autora(nome, rotulo_da_area(areas or []))


def _publicacao(linha, usuaria_id: uuid.UUID) -> Publicacao:
    p = linha[0]
    return Publicacao(
        id=p.id,
        autora=_autora(linha.nome, linha.areas),
        tema=p.tema,
        texto=p.texto,
        tem_imagem=linha.tem_imagem,
        descricao_da_imagem=linha.descricao,
        criada_em=p.criada_em,
        curtidas=linha.curtidas,
        curtida=linha.curtida,
        salva=linha.salva,
        comentarios=linha.comentarios,
        minha=p.usuaria_id == usuaria_id,
    )


def _literal(busca: str) -> str:
    """% e _ que ela digitou são letras, não curingas do LIKE."""
    return busca.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class RepositorioRedeSql:
    def __init__(self, sessoes: async_sessionmaker[AsyncSession]) -> None:
        self._sessoes = sessoes

    async def _uma(self, sessao: AsyncSession, usuaria_id: uuid.UUID, publicacao_id: uuid.UUID):
        linha = (
            await sessao.execute(_consulta(usuaria_id).where(LinhaPublicacao.id == publicacao_id))
        ).first()
        return _publicacao(linha, usuaria_id) if linha else None

    async def listar(
        self,
        usuaria_id: uuid.UUID,
        tema: str | None,
        salvas: bool,
        limite: int,
        depois_de: PosicaoNaLista | None,
        busca: str | None = None,
    ) -> list[Publicacao]:
        consulta = _consulta(usuaria_id).order_by(*(c.desc() for c in _ORDEM)).limit(limite)
        if tema is not None:
            consulta = consulta.where(LinhaPublicacao.tema == tema)
        if salvas:
            consulta = consulta.where(_dela(SalvaDaRede, usuaria_id))
        if busca is not None:
            # `busca` já vem sem acento e em minúsculas; o texto passa pela mesma troca.
            sem_acento = func.lower(func.translate(LinhaPublicacao.texto, COM_ACENTO, SEM_ACENTO))
            consulta = consulta.where(sem_acento.like(f"%{_literal(busca)}%", escape="\\"))
        if depois_de is not None:
            _, criada_em, id_ = astuple(depois_de)
            consulta = consulta.where(tuple_(*_ORDEM) < (criada_em, id_))
        async with self._sessoes() as sessao:
            return [_publicacao(linha, usuaria_id) for linha in await sessao.execute(consulta)]

    async def criar(
        self,
        usuaria_id: uuid.UUID,
        publicacao_id: uuid.UUID,
        tema: str,
        texto: str,
        imagem: ImagemPronta | None,
        descricao: str | None,
    ) -> Publicacao:
        try:
            async with self._sessoes() as sessao:
                sessao.add(
                    LinhaPublicacao(id=publicacao_id, usuaria_id=usuaria_id, tema=tema, texto=texto)
                )
                await sessao.flush()
                if imagem is not None:
                    sessao.add(
                        ImagemDaRede(
                            publicacao_id=publicacao_id,
                            conteudo=imagem.conteudo,
                            descricao=descricao,
                            largura=imagem.largura,
                            altura=imagem.altura,
                        )
                    )
                await sessao.commit()
                criada = await self._uma(sessao, usuaria_id, publicacao_id)
        except IntegrityError:
            # Só a FK falha aqui (o resto já foi validado): a conta foi apagada no meio.
            raise TokenInvalido from None
        assert criada is not None
        return criada

    async def excluir(self, usuaria_id: uuid.UUID, publicacao_id: uuid.UUID) -> bool:
        async with self._sessoes() as sessao:
            resultado = await sessao.execute(
                delete(LinhaPublicacao).where(
                    LinhaPublicacao.id == publicacao_id, LinhaPublicacao.usuaria_id == usuaria_id
                )
            )
            await sessao.commit()
        return resultado.rowcount > 0

    async def _marcar(
        self, sessao: AsyncSession, tabela: type, usuaria_id, publicacao_id, ligar: bool
    ) -> bool:
        """Liga ou desliga a marca; False se a publicação não existe."""
        if not await sessao.scalar(select(exists().where(LinhaPublicacao.id == publicacao_id))):
            return False
        if ligar:
            await sessao.execute(
                insert(tabela)
                .values(publicacao_id=publicacao_id, usuaria_id=usuaria_id)
                .on_conflict_do_nothing()
            )
        else:
            await sessao.execute(
                delete(tabela).where(
                    tabela.publicacao_id == publicacao_id, tabela.usuaria_id == usuaria_id
                )
            )
        return True

    async def curtir(
        self, usuaria_id: uuid.UUID, publicacao_id: uuid.UUID, ligar: bool
    ) -> Curtidas | None:
        try:
            async with self._sessoes() as sessao:
                if not await self._marcar(sessao, CurtidaDaRede, usuaria_id, publicacao_id, ligar):
                    return None
                await sessao.commit()
                total = await sessao.scalar(select(_total(CurtidaDaRede, publicacao_id)))
        except IntegrityError:
            # A publicação ou a conta sumiu entre a conferência e a marca.
            return None
        return Curtidas(total or 0, ligar)

    async def salvar(
        self, usuaria_id: uuid.UUID, publicacao_id: uuid.UUID, ligar: bool
    ) -> bool | None:
        try:
            async with self._sessoes() as sessao:
                if not await self._marcar(sessao, SalvaDaRede, usuaria_id, publicacao_id, ligar):
                    return None
                await sessao.commit()
        except IntegrityError:
            return None
        return ligar

    async def comentarios(
        self, usuaria_id: uuid.UUID, publicacao_id: uuid.UUID, limite: int
    ) -> list[Comentario] | None:
        consulta = (
            select(ComentarioDaRede, Usuaria.nome, Perfil.areas)
            .join(Usuaria, Usuaria.id == ComentarioDaRede.usuaria_id)
            .outerjoin(Perfil, Perfil.usuaria_id == ComentarioDaRede.usuaria_id)
            .where(ComentarioDaRede.publicacao_id == publicacao_id)
            .order_by(ComentarioDaRede.criado_em, ComentarioDaRede.id)
            .limit(limite)
        )
        async with self._sessoes() as sessao:
            if not await sessao.scalar(select(exists().where(LinhaPublicacao.id == publicacao_id))):
                return None
            linhas = (await sessao.execute(consulta)).all()
        return [
            Comentario(
                id=c.id,
                autora=_autora(nome, areas),
                texto=c.texto,
                criado_em=c.criado_em,
                meu=c.usuaria_id == usuaria_id,
            )
            for c, nome, areas in linhas
        ]

    async def comentar(
        self,
        usuaria_id: uuid.UUID,
        publicacao_id: uuid.UUID,
        comentario_id: uuid.UUID,
        texto: str,
        limite: int,
    ) -> Comentario | None:
        """Levanta LimiteDeComentarios com `limite` já gravados (sem travar a corrida)."""
        try:
            async with self._sessoes() as sessao:
                if not await sessao.scalar(
                    select(exists().where(LinhaPublicacao.id == publicacao_id))
                ):
                    return None
                total = await sessao.scalar(
                    select(func.count()).where(ComentarioDaRede.publicacao_id == publicacao_id)
                )
                if (total or 0) >= limite:
                    raise LimiteDeComentarios
                linha = ComentarioDaRede(
                    id=comentario_id,
                    publicacao_id=publicacao_id,
                    usuaria_id=usuaria_id,
                    texto=texto,
                )
                sessao.add(linha)
                await sessao.commit()
                criado_em, nome, areas = (
                    await sessao.execute(
                        select(ComentarioDaRede.criado_em, Usuaria.nome, Perfil.areas)
                        .join(Usuaria, Usuaria.id == ComentarioDaRede.usuaria_id)
                        .outerjoin(Perfil, Perfil.usuaria_id == Usuaria.id)
                        .where(ComentarioDaRede.id == comentario_id)
                    )
                ).one()
                return Comentario(comentario_id, _autora(nome, areas), texto, criado_em, True)
        except IntegrityError:
            # A publicação foi excluída no meio (ou a conta): como se não existisse.
            return None

    async def excluir_comentario(self, usuaria_id: uuid.UUID, comentario_id: uuid.UUID) -> bool:
        async with self._sessoes() as sessao:
            resultado = await sessao.execute(
                delete(ComentarioDaRede).where(
                    ComentarioDaRede.id == comentario_id, ComentarioDaRede.usuaria_id == usuaria_id
                )
            )
            await sessao.commit()
        return resultado.rowcount > 0

    async def imagem(self, publicacao_id: uuid.UUID) -> bytes | None:
        async with self._sessoes() as sessao:
            return await sessao.scalar(
                select(ImagemDaRede.conteudo).where(ImagemDaRede.publicacao_id == publicacao_id)
            )
