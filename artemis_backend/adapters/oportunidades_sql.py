import uuid
from datetime import datetime, timedelta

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
from artemis_backend.domain.oportunidades import Item, identidade_quadro, identidade_url


class SnapshotVazio(ValueError):
    """O quadro vazio precisa de confirmação quando ainda há registros ativos."""


def identidade(tabela):
    return sa.func.coalesce(tabela.c.canonica_id, tabela.c.id)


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
        *,
        completa: bool = True,
        lidas: int | None = None,
        adaptador: str | None = None,
        board: str | None = None,
        oficial: bool = True,
        expiracao_dias: int | None = None,
    ) -> dict[str, int]:
        ids = {item.id_externo for item in itens}
        if len(ids) != len(itens) or ids & encerrados:
            raise ValueError("IDs inconsistentes no snapshot")
        contagem = dict(
            novas=0,
            atualizadas=0,
            arquivadas=0,
            expiradas=0,
            repetida=0,
            duplicadas=0,
            possiveis_duplicadas=0,
            links_alterados=0,
        )
        async with self.sessoes.begin() as sessao:
            await sessao.execute(
                sa.select(
                    sa.func.pg_advisory_xact_lock(
                        sa.func.hashtextextended("oportunidades:identidades", 0)
                    )
                )
            )
            anterior = await sessao.scalar(
                sa.select(sa.func.max(coletas.c.observada_em)).where(coletas.c.fonte_id == fonte_id)
            )
            if anterior is not None and anterior > observada_em:
                contagem["repetida"] = 1
                return contagem
            if lidas == 0 and await sessao.scalar(
                sa.select(
                    sa.exists().where(
                        oportunidades.c.fonte_id == fonte_id,
                        ~oportunidades.c.arquivada,
                    )
                )
            ):
                raise SnapshotVazio("Snapshot vazio enquanto há itens ativos")
            recibo = insert(coletas).values(
                fonte_id=fonte_id, snapshot=snapshot, observada_em=observada_em
            )
            gravado = await sessao.scalar(
                recibo.on_conflict_do_nothing().returning(coletas.c.snapshot)
            )
            if gravado is None:
                contagem["repetida"] = 1
                return contagem
            existentes = dict(
                (
                    await sessao.execute(
                        sa.select(oportunidades.c.id_externo, oportunidades.c.chave_url).where(
                            oportunidades.c.fonte_id == fonte_id,
                            oportunidades.c.id_externo.in_(ids),
                        )
                    )
                ).all()
            )
            for item in itens:
                dados = item.model_dump(mode="json", exclude={"id_externo"})
                chave = identidade_url(item.url) if item.tipo in {"vaga", "curso"} else None
                quadro_chave = (
                    identidade_quadro(
                        item.url,
                        adaptador=adaptador,
                        board=board,
                        id_externo=item.id_externo,
                    )
                    if item.tipo == "vaga"
                    else None
                )
                canonica = None
                if item.id_externo not in existentes:
                    criterios = []
                    if chave is not None:
                        criterios.append(oportunidades.c.chave_url == chave)
                    if quadro_chave is not None:
                        criterios.append(oportunidades.c.chave_quadro == quadro_chave)
                    if criterios:
                        canonica = await sessao.scalar(
                            sa.select(identidade(oportunidades))
                            .where(
                                sa.or_(*criterios),
                                oportunidades.c.dados["tipo"].as_string() == item.tipo,
                            )
                            .order_by(oportunidades.c.primeira, oportunidades.c.id)
                            .limit(1)
                        )
                    contagem["duplicadas"] += int(canonica is not None)
                    if canonica is None and item.tipo == "vaga" and item.cidade:
                        fingerprint = [
                            sa.func.lower(
                                sa.func.unaccent(oportunidades.c.dados[campo].as_string())
                            )
                            == sa.func.lower(sa.func.unaccent(valor))
                            for campo, valor in (
                                ("organizacao", item.organizacao),
                                ("titulo", item.titulo),
                                ("cidade", item.cidade),
                            )
                        ]
                        if await sessao.scalar(
                            sa.select(
                                sa.exists().where(
                                    *fingerprint,
                                    oportunidades.c.dados["tipo"].as_string() == "vaga",
                                    ~oportunidades.c.arquivada,
                                    oportunidades.c.fonte_id != fonte_id,
                                )
                            )
                        ):
                            contagem["possiveis_duplicadas"] += 1
                elif (
                    chave is not None
                    and existentes[item.id_externo] is not None
                    and chave != existentes[item.id_externo]
                ):
                    contagem["links_alterados"] += 1
                comando = insert(oportunidades).values(
                    chave_url=chave,
                    chave_quadro=quadro_chave,
                    canonica_id=canonica,
                    id=uuid.uuid4(),
                    fonte_id=fonte_id,
                    id_externo=item.id_externo,
                    fonte=fonte,
                    oficial=oficial,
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
                            oficial=oficial,
                            chave_url=chave,
                            chave_quadro=quadro_chave,
                            dados=dados,
                            ultima=observada_em,
                            ausencias=0,
                            arquivada=False,
                        ),
                    )
                )
            contagem["novas"] = len(ids - existentes.keys())
            contagem["atualizadas"] = len(existentes)
            da_fonte = oportunidades.c.fonte_id == fonte_id
            ativas = sa.update(oportunidades).where(da_fonte, ~oportunidades.c.arquivada)
            fechado = await sessao.execute(
                ativas.where(oportunidades.c.id_externo.in_(encerrados)).values(
                    arquivada=True, ultima=observada_em
                )
            )
            contagem["arquivadas"] = fechado.rowcount
            if completa:
                ausente = await sessao.execute(
                    ativas.where(oportunidades.c.id_externo.not_in(ids | encerrados))
                    .values(
                        ausencias=oportunidades.c.ausencias + 1,
                        arquivada=oportunidades.c.ausencias >= 1,
                    )
                    .returning(oportunidades.c.arquivada)
                )
                contagem["arquivadas"] += sum(ausente.scalars())
            elif expiracao_dias is not None:
                limite = observada_em - timedelta(days=expiracao_dias)
                expirado = await sessao.execute(
                    ativas.where(
                        oportunidades.c.id_externo.not_in(ids | encerrados),
                        oportunidades.c.ultima <= limite,
                    ).values(arquivada=True)
                )
                contagem["expiradas"] = expirado.rowcount
                contagem["arquivadas"] += expirado.rowcount
        return contagem

    async def salvar(self, usuaria_id: uuid.UUID, id_: uuid.UUID, salvar: bool) -> bool:
        async with self.sessoes.begin() as sessao:
            canonica = await sessao.scalar(
                sa.select(identidade(oportunidades)).where(
                    oportunidades.c.id == id_,
                )
            )
            if canonica is None:
                return not salvar
            grupo = sa.select(oportunidades.c.id).where(identidade(oportunidades) == canonica)
            if not salvar:
                await sessao.execute(
                    sa.delete(salvas).where(
                        salvas.c.usuaria_id == usuaria_id,
                        salvas.c.oportunidade_id.in_(grupo),
                    )
                )
                return True
            alvo = await sessao.scalar(
                sa.select(oportunidades.c.id)
                .where(
                    identidade(oportunidades) == canonica,
                    ~oportunidades.c.arquivada,
                )
                .limit(1)
                .with_for_update()
            )
            if alvo is None:
                return False
            await sessao.execute(
                insert(salvas)
                .values(
                    usuaria_id=usuaria_id,
                    oportunidade_id=canonica,
                )
                .on_conflict_do_nothing()
            )
            return True
