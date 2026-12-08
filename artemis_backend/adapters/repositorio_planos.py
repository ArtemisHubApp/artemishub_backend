import uuid

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from artemis_backend.adapters.tabelas import EtapaDoAlvo as Linha
from artemis_backend.domain.plano import ETAPAS, EtapaGuardada
from artemis_backend.domain.usuaria import TokenInvalido


def _para_dominio(linha: Linha) -> EtapaGuardada:
    return EtapaGuardada(linha.alvo, linha.etapa, linha.estado, linha.atualizado_em)


def _posicao(etapa: EtapaGuardada) -> tuple[str, int]:
    return etapa.alvo, ETAPAS[etapa.alvo].index(etapa.etapa)


class RepositorioPlanosSql:
    """Toda consulta filtra por `usuaria_id`."""

    def __init__(self, sessoes: async_sessionmaker[AsyncSession]) -> None:
        self._sessoes = sessoes

    async def listar(self, usuaria_id: uuid.UUID) -> list[EtapaGuardada]:
        async with self._sessoes() as sessao:
            linhas = await sessao.scalars(select(Linha).where(Linha.usuaria_id == usuaria_id))
            return sorted((_para_dominio(linha) for linha in linhas), key=_posicao)

    async def gravar(
        self, usuaria_id: uuid.UUID, alvo: str, etapa: str, estado: str
    ) -> EtapaGuardada:
        comando = insert(Linha).values(usuaria_id=usuaria_id, alvo=alvo, etapa=etapa, estado=estado)
        comando = comando.on_conflict_do_update(
            index_elements=["usuaria_id", "alvo", "etapa"],
            set_={
                "estado": comando.excluded.estado,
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
