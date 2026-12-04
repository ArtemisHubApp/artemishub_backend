import uuid

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from artemis_backend.adapters.tabelas import DadosDeImpacto as Linha
from artemis_backend.domain.impacto import DadosDeImpacto
from artemis_backend.domain.usuaria import TokenInvalido


def _para_dominio(linha: Linha) -> DadosDeImpacto:
    return DadosDeImpacto(linha.faixa_idade, linha.cor_raca, linha.genero, linha.consentiu_em)


class RepositorioDadosDeImpactoSql:
    """Uma linha por usuária; toda consulta filtra por `usuaria_id`."""

    def __init__(self, sessoes: async_sessionmaker[AsyncSession]) -> None:
        self._sessoes = sessoes

    async def obter(self, usuaria_id: uuid.UUID) -> DadosDeImpacto | None:
        async with self._sessoes() as sessao:
            linha = await sessao.scalar(select(Linha).where(Linha.usuaria_id == usuaria_id))
        return _para_dominio(linha) if linha else None

    async def salvar(
        self,
        usuaria_id: uuid.UUID,
        faixa_idade: str | None,
        cor_raca: str | None,
        genero: str | None,
        versao: str,
    ) -> DadosDeImpacto:
        valores = {
            "faixa_idade": faixa_idade,
            "cor_raca": cor_raca,
            "genero": genero,
            "consentimento_versao": versao,
        }
        comando = (
            insert(Linha)
            .values(usuaria_id=usuaria_id, **valores)
            .on_conflict_do_update(
                index_elements=["usuaria_id"], set_={**valores, "consentiu_em": func.now()}
            )
            .returning(Linha)
        )
        try:
            async with self._sessoes() as sessao:
                linha = await sessao.scalar(comando)
                await sessao.commit()
        except IntegrityError:
            raise TokenInvalido from None
        return _para_dominio(linha)

    async def apagar(self, usuaria_id: uuid.UUID) -> None:
        async with self._sessoes() as sessao:
            await sessao.execute(delete(Linha).where(Linha.usuaria_id == usuaria_id))
            await sessao.commit()
