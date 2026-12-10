import uuid
from datetime import date
from typing import Annotated, Literal
from unicodedata import category

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator

from artemis_backend.adapters.autenticacao import Usuaria
from artemis_backend.adapters.esquemas_de_erro import Erro, erros
from artemis_backend.adapters.oportunidades_sql import CatalogoSql, identidade
from artemis_backend.adapters.tabelas import oportunidades
from artemis_backend.adapters.tabelas import oportunidades_salvas as salvas
from artemis_backend.domain.oportunidades import DadosOportunidade, Formato, Modelo, Nivel, Tipo

TAMANHO = 50
roteador = APIRouter(prefix="/v1/oportunidades", tags=["oportunidades"])


class OportunidadeSaida(DadosOportunidade):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: uuid.UUID
    fonte: str
    vista_pela_primeira_vez_em: date
    salva: bool


class CatalogoSaida(BaseModel):
    oportunidades: list[OportunidadeSaida]
    proximo: str | None
    total: int


class Filtros(BaseModel):
    tipo: list[Tipo] = Field(default_factory=list)
    busca: str | None = Field(default=None, max_length=150)
    uf: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    modelo: list[Modelo] = Field(default_factory=list)
    nivel: list[Nivel] = Field(default_factory=list)
    formato: list[Formato] = Field(default_factory=list)
    afirmativa: bool | None = None
    gratuito: bool | None = None
    salvas: bool | None = None
    ordem: Literal["prazo", "recentes"] = "prazo"
    cursor: str | None = Field(default=None, pattern=r"^[0-9]{1,9}$")

    @field_validator("busca")
    @classmethod
    def validar_busca(cls, busca: str | None) -> str | None:
        if busca is not None and any(category(c) == "Cc" for c in busca):
            raise ValueError("A busca contém caracteres de controle")
        return busca


def _catalogo(request: Request) -> CatalogoSql:
    return request.app.state.oportunidades


Catalogo = Annotated[CatalogoSql, Depends(_catalogo)]


@roteador.get("", response_model=CatalogoSaida, responses=erros(401, 422, 503))
async def listar(usuaria_id: Usuaria, catalogo: Catalogo, filtros: Annotated[Filtros, Query()]):
    hoje = sa.cast(sa.cast(sa.func.timezone("America/Sao_Paulo", sa.func.now()), sa.Date), sa.Text)
    chave = identidade(oportunidades)
    tabela = sa.select(
        oportunidades.c.dados,
        oportunidades.c.fonte,
        oportunidades.c.oficial,
        oportunidades.c.arquivada,
        oportunidades.c.canonica_id,
        oportunidades.c.primeira.label("primeira_da_fonte"),
        oportunidades.c.id.label("id_da_fonte"),
        chave.label("id"),
        sa.func.min(oportunidades.c.primeira).over(partition_by=chave).label("primeira"),
    ).subquery()
    salva = sa.exists(
        sa.select(1)
        .select_from(
            salvas.join(
                oportunidades,
                oportunidades.c.id == salvas.c.oportunidade_id,
            )
        )
        .where(identidade(oportunidades) == tabela.c.id, salvas.c.usuaria_id == usuaria_id)
    )
    dados = tabela.c.dados
    prazo = dados["inscricoes_ate"].as_string()
    primeira = sa.cast(
        sa.cast(sa.func.timezone("America/Sao_Paulo", tabela.c.primeira), sa.Date), sa.Text
    )
    preferencia = sa.func.row_number().over(
        partition_by=tabela.c.id,
        order_by=(
            tabela.c.oficial.desc(),
            tabela.c.canonica_id.is_not(None),
            tabela.c.primeira_da_fonte,
            tabela.c.id_da_fonte,
        ),
    )
    consulta = sa.select(
        tabela.c.id,
        tabela.c.dados,
        tabela.c.fonte,
        primeira.label("primeira_local"),
        salva.label("salva"),
        preferencia.label("preferencia"),
    ).where(~tabela.c.arquivada, sa.or_(prazo.is_(None), prazo >= hoje))
    for campo in ("tipo", "modelo", "nivel", "formato"):
        if valores := getattr(filtros, campo):
            consulta = consulta.where(dados[campo].as_string().in_(valores))
    for campo in ("afirmativa", "gratuito"):
        valor = getattr(filtros, campo)
        if valor is not None:
            consulta = consulta.where(dados[campo].as_boolean() == valor)
    if filtros.uf:
        consulta = consulta.where(dados["uf"].as_string() == filtros.uf)
    if filtros.salvas is not None:
        consulta = consulta.where(salva if filtros.salvas else ~salva)
    if filtros.busca and (busca := filtros.busca.strip()):
        busca = busca.replace("!", "!!").replace("%", "!%").replace("_", "!_")
        consulta = consulta.where(
            sa.or_(
                *(
                    sa.func.unaccent(dados[campo].as_string()).icontains(
                        sa.func.unaccent(sa.literal(busca)), escape="!"
                    )
                    for campo in ("titulo", "organizacao")
                )
            )
        )
    escolhidas = consulta.subquery()
    consulta = sa.select(escolhidas).where(escolhidas.c.preferencia == 1)
    publicada = escolhidas.c.dados["publicada_em"].as_string()
    prazo = escolhidas.c.dados["inscricoes_ate"].as_string()
    ordem = (publicada.desc().nulls_last(),)
    if filtros.ordem == "prazo":
        ordem = (
            prazo.asc().nulls_last(),
            sa.func.coalesce(publicada, escolhidas.c.primeira_local).desc(),
        )
    posicao = int(filtros.cursor or 0)
    async with catalogo.sessoes() as sessao:
        total = await sessao.scalar(sa.select(sa.func.count()).select_from(consulta.subquery()))
        linhas = await sessao.execute(
            consulta.order_by(*ordem, escolhidas.c.id).offset(posicao).limit(TAMANHO)
        )
        itens = [
            OportunidadeSaida(
                **linha.dados,
                id=linha.id,
                fonte=linha.fonte,
                vista_pela_primeira_vez_em=linha.primeira_local,
                salva=linha.salva,
            )
            for linha in linhas
        ]
    proximo = posicao + len(itens)
    return CatalogoSaida(
        oportunidades=itens, total=total, proximo=str(proximo) if proximo < total else None
    )


@roteador.put(
    "/{id}/salva",
    status_code=204,
    responses={
        **erros(401, 403, 422, 503),
        404: {"model": Erro, "description": "Oportunidade não encontrada"},
    },
)
async def salvar(id: uuid.UUID, usuaria_id: Usuaria, catalogo: Catalogo) -> Response:
    if not await catalogo.salvar(usuaria_id, id, True):
        raise HTTPException(404, "oportunidade_inexistente")
    return Response(status_code=204)


@roteador.delete("/{id}/salva", status_code=204, responses=erros(401, 403, 422, 503))
async def remover(id: uuid.UUID, usuaria_id: Usuaria, catalogo: Catalogo) -> Response:
    await catalogo.salvar(usuaria_id, id, False)
    return Response(status_code=204)
