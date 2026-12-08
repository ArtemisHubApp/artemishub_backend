import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from artemis_backend.adapters.tabelas import (
    coletas_de_oportunidades as coletas,
)
from artemis_backend.adapters.tabelas import (
    oportunidades,
)
from artemis_backend.adapters.tabelas import (
    oportunidades_salvas as salvas,
)
from artemis_backend.domain.oportunidades import Item


class CatalogoSql:
    def __init__(self, sessoes: async_sessionmaker[AsyncSession]):
        self.sessoes = sessoes

    async def publicar(
        self,
        fonte_id: str,
        fonte: str,
        observada_em: datetime,
        snapshot: str,
        itens: list[Item],
        encerrados: set[str],
    ) -> dict[str, int]:
        ids = {item.id_externo for item in itens}
        if len(ids) != len(itens) or ids & encerrados:
            raise ValueError("IDs inconsistentes no snapshot")
        contagem = {"novas": 0, "atualizadas": 0, "arquivadas": 0, "repetida": 0}
        async with self.sessoes.begin() as sessao:
            await sessao.execute(
                sa.select(
                    sa.func.pg_advisory_xact_lock(
                        sa.func.hashtextextended("oportunidades:" + fonte_id, 0)
                    )
                )
            )
            anterior = await sessao.scalar(
                sa.select(sa.func.max(coletas.c.observada_em)).where(coletas.c.fonte_id == fonte_id)
            )
            if anterior is not None and anterior > observada_em:
                contagem["repetida"] = 1
                return contagem
            recibo = insert(coletas).values(
                fonte_id=fonte_id, snapshot=snapshot, observada_em=observada_em
            )
            gravado = await sessao.scalar(
                recibo.on_conflict_do_nothing().returning(coletas.c.snapshot)
            )
            if gravado is None:
                contagem["repetida"] = 1
                return contagem
            existentes = set(
                await sessao.scalars(
                    sa.select(oportunidades.c.id_externo).where(
                        oportunidades.c.fonte_id == fonte_id, oportunidades.c.id_externo.in_(ids)
                    )
                )
            )
            for item in itens:
                dados = item.model_dump(mode="json", exclude={"id_externo"})
                comando = insert(oportunidades).values(
                    id=uuid.uuid4(),
                    fonte_id=fonte_id,
                    id_externo=item.id_externo,
                    fonte=fonte,
                    dados=dados,
                    primeira=observada_em,
                    ultima=observada_em,
                    ausencias=0,
                    arquivada=False,
                )
                await sessao.execute(
                    comando.on_conflict_do_update(
                        index_elements=["fonte_id", "id_externo"],
                        set_=dict(
                            fonte=fonte,
                            dados=dados,
                            ultima=observada_em,
                            ausencias=0,
                            arquivada=False,
                        ),
                    )
                )
            contagem["novas"] = len(ids - existentes)
            contagem["atualizadas"] = len(existentes)
            da_fonte = oportunidades.c.fonte_id == fonte_id
            ativas = sa.update(oportunidades).where(da_fonte, ~oportunidades.c.arquivada)
            fechado = await sessao.execute(
                ativas.where(oportunidades.c.id_externo.in_(encerrados)).values(
                    arquivada=True, ultima=observada_em
                )
            )
            ausente = await sessao.execute(
                ativas.where(oportunidades.c.id_externo.not_in(ids | encerrados))
                .values(
                    ausencias=oportunidades.c.ausencias + 1,
                    arquivada=oportunidades.c.ausencias >= 1,
                )
                .returning(oportunidades.c.arquivada)
            )
            contagem["arquivadas"] = fechado.rowcount + sum(ausente.scalars())
        return contagem

    async def salvar(self, usuaria_id: uuid.UUID, id_: uuid.UUID, salvar: bool) -> bool:
        async with self.sessoes.begin() as sessao:
            if not salvar:
                await sessao.execute(
                    sa.delete(salvas).where(
                        salvas.c.usuaria_id == usuaria_id,
                        salvas.c.oportunidade_id == id_,
                    )
                )
                return True
            alvo = await sessao.scalar(
                sa.select(oportunidades.c.id)
                .where(
                    oportunidades.c.id == id_,
                    ~oportunidades.c.arquivada,
                )
                .with_for_update()
            )
            if alvo is None:
                return False
            await sessao.execute(
                insert(salvas)
                .values(
                    usuaria_id=usuaria_id,
                    oportunidade_id=id_,
                )
                .on_conflict_do_nothing()
            )
            return True
