import uuid

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from artemis_backend.adapters.tabelas import Conversa as LinhaConversa
from artemis_backend.adapters.tabelas import Curriculo as Linha
from artemis_backend.domain.curriculo import Curriculo, Origem


def _para_dominio(linha: Linha) -> Curriculo:
    return Curriculo(linha.texto, linha.origem, linha.modelo, linha.atualizado_em)


class RepositorioCurriculosSql:
    """Um currículo por usuária; toda consulta filtra por `usuaria_id`."""

    def __init__(self, sessoes: async_sessionmaker[AsyncSession]) -> None:
        self._sessoes = sessoes

    async def obter(self, usuaria_id: uuid.UUID) -> Curriculo | None:
        async with self._sessoes() as sessao:
            linha = await sessao.scalar(select(Linha).where(Linha.usuaria_id == usuaria_id))
        return _para_dominio(linha) if linha else None

    async def salvar(
        self, usuaria_id: uuid.UUID, texto: str, origem: Origem, modelo: str
    ) -> Curriculo:
        valores = {"texto": texto, "origem": origem, "modelo": modelo}
        comando = (
            insert(Linha)
            .values(usuaria_id=usuaria_id, **valores)
            .on_conflict_do_update(
                index_elements=["usuaria_id"], set_={**valores, "atualizado_em": func.now()}
            )
            .returning(Linha)
        )
        async with self._sessoes() as sessao:
            linha = await sessao.scalar(comando)
            await sessao.commit()
        return _para_dominio(linha)

    async def apagar(self, usuaria_id: uuid.UUID) -> bool:
        comando = delete(Linha).where(Linha.usuaria_id == usuaria_id).returning(Linha.usuaria_id)
        desligar = (
            update(LinhaConversa)
            .where(LinhaConversa.usuaria_id == usuaria_id, LinhaConversa.usa_curriculo)
            .values(usa_curriculo=False)
        )
        async with self._sessoes() as sessao, sessao.begin():
            apagado = await sessao.scalar(comando)
            await sessao.execute(desligar)
        return apagado is not None
