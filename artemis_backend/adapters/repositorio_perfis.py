import uuid

from sqlalchemy import case, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.sql.elements import ColumnElement

from artemis_backend.adapters.tabelas import Perfil as Linha
from artemis_backend.domain.perfil import Perfil
from artemis_backend.domain.usuaria import TokenInvalido


def _para_dominio(linha: Linha) -> Perfil:
    return Perfil(
        situacao=tuple(linha.situacao),
        formacao=linha.formacao,
        areas=tuple(linha.areas),
        cargo=linha.cargo,
        experiencia=linha.experiencia,
        uf=linha.uf,
        alvo=linha.alvo,
        onboarding=linha.onboarding,
        atualizado_em=linha.atualizado_em,
    )


def _ordem(coluna: ColumnElement) -> ColumnElement:
    return case((coluna == "concluido", 2), (coluna == "dispensado", 1), else_=0)


def _mais_avancado(guardado: ColumnElement, enviado: ColumnElement) -> ColumnElement:
    """A regra de `domain.perfil.mais_avancado` no próprio upsert: duas abas não fazem regredir."""
    return case((_ordem(enviado) > _ordem(guardado), enviado), else_=guardado)


class RepositorioPerfisSql:
    """Um perfil por usuária; toda consulta filtra por `usuaria_id`."""

    def __init__(self, sessoes: async_sessionmaker[AsyncSession]) -> None:
        self._sessoes = sessoes

    async def obter(self, usuaria_id: uuid.UUID) -> Perfil | None:
        async with self._sessoes() as sessao:
            linha = await sessao.scalar(select(Linha).where(Linha.usuaria_id == usuaria_id))
        return _para_dominio(linha) if linha else None

    async def _gravar(self, usuaria_id: uuid.UUID, valores: dict) -> Perfil:
        comando = insert(Linha).values(usuaria_id=usuaria_id, **valores)
        respostas = {k: v for k, v in valores.items() if k != "onboarding"}
        comando = comando.on_conflict_do_update(
            index_elements=["usuaria_id"],
            set_={
                **respostas,
                "onboarding": _mais_avancado(Linha.onboarding, comando.excluded.onboarding),
                "atualizado_em": comando.excluded.atualizado_em,
            },
        ).returning(Linha)
        try:
            async with self._sessoes() as sessao:
                linha = await sessao.scalar(comando)
                await sessao.commit()
        except IntegrityError:
            # Só a FK falha aqui (o resto já foi validado): a conta foi apagada no meio.
            raise TokenInvalido from None
        return _para_dominio(linha)

    async def salvar(self, usuaria_id: uuid.UUID, perfil: Perfil) -> Perfil:
        return await self._gravar(
            usuaria_id,
            {
                "situacao": list(perfil.situacao),
                "formacao": perfil.formacao,
                "areas": list(perfil.areas),
                "cargo": perfil.cargo,
                "experiencia": perfil.experiencia,
                "uf": perfil.uf,
                "alvo": perfil.alvo,
                "onboarding": perfil.onboarding,
            },
        )

    async def apagar_respostas(self, usuaria_id: uuid.UUID) -> None:
        await self._gravar(usuaria_id, {**_RESPOSTAS_VAZIAS, "onboarding": "concluido"})


_RESPOSTAS_VAZIAS = {
    "situacao": [],
    "formacao": None,
    "areas": [],
    "cargo": None,
    "experiencia": None,
    "uf": None,
    "alvo": None,
}
