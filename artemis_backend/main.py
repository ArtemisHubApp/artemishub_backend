from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import partial

from fastapi import FastAPI
from pydantic import BaseModel

from artemis_backend.adapters.agentes_http import AgentesHttp
from artemis_backend.adapters.banco import criar_fabrica_de_sessoes, criar_motor
from artemis_backend.adapters.erros import ProtegeErros
from artemis_backend.adapters.imagem_da_rede import recodificar
from artemis_backend.adapters.leitor_http import LeitorHttp
from artemis_backend.adapters.mercado_http import MercadoHttp
from artemis_backend.adapters.oportunidades_sql import CatalogoSql
from artemis_backend.adapters.repositorio_contas import RepositorioContasSql
from artemis_backend.adapters.repositorio_conversas import RepositorioConversasSql
from artemis_backend.adapters.repositorio_curriculos import RepositorioCurriculosSql
from artemis_backend.adapters.repositorio_impacto import RepositorioDadosDeImpactoSql
from artemis_backend.adapters.repositorio_perfis import RepositorioPerfisSql
from artemis_backend.adapters.repositorio_perguntas import RepositorioPerguntasSql
from artemis_backend.adapters.repositorio_planos import RepositorioPlanosSql
from artemis_backend.adapters.repositorio_rede import RepositorioRedeSql
from artemis_backend.adapters.rotas_auth import roteador as rotas_auth
from artemis_backend.adapters.rotas_conta import roteador as rotas_conta
from artemis_backend.adapters.rotas_conversas import roteador as rotas_conversas
from artemis_backend.adapters.rotas_curriculo import roteador as rotas_curriculo
from artemis_backend.adapters.rotas_impacto import roteador as rotas_impacto
from artemis_backend.adapters.rotas_mercado import roteador as rotas_mercado
from artemis_backend.adapters.rotas_oportunidades import roteador as rotas_oportunidades
from artemis_backend.adapters.rotas_perfil import roteador as rotas_perfil
from artemis_backend.adapters.rotas_perguntas import roteador as rotas_perguntas
from artemis_backend.adapters.rotas_plano import roteador as rotas_plano
from artemis_backend.adapters.rotas_rede import roteador as rotas_rede
from artemis_backend.adapters.seguranca import EmissorJwt, HasherArgon2, RelogioDoSistema
from artemis_backend.adapters.sem_cache import SemCache
from artemis_backend.adapters.validacao import responder_422_sem_eco
from artemis_backend.application.contas import ServicoContas
from artemis_backend.application.conversas import ServicoConversas
from artemis_backend.application.curriculos import ServicoCurriculos
from artemis_backend.application.impacto import ServicoDadosDeImpacto
from artemis_backend.application.perfis import ServicoPerfis
from artemis_backend.application.perguntar import ServicoPerguntas
from artemis_backend.application.planos import ServicoPlanos
from artemis_backend.application.portas import Agentes, Leitor, Mercado
from artemis_backend.application.rede import ServicoRede
from artemis_backend.config import Config
from artemis_backend.domain.rastreio import referencia_para_rastreio


class Saude(BaseModel):
    status: str


def criar_app(
    config: Config,
    agentes: Agentes | None = None,
    leitor: Leitor | None = None,
    mercado: Mercado | None = None,
) -> FastAPI:
    """Sem `agentes`, `leitor` ou `mercado`, usa (e fecha ao desligar) o cliente HTTP do serviço."""
    proprios = AgentesHttp(config.agents_url, config.agents_token) if agentes is None else None
    proprio_leitor = LeitorHttp(config.leitor_url, config.leitor_token) if leitor is None else None
    proprio_mercado = (
        MercadoHttp(config.agents_url, config.agents_token) if mercado is None else None
    )

    @asynccontextmanager
    async def ciclo_de_vida(_: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            if proprios is not None:
                await proprios.fechar()
            if proprio_leitor is not None:
                await proprio_leitor.fechar()
            if proprio_mercado is not None:
                await proprio_mercado.fechar()

    app = FastAPI(title="Artemis API", lifespan=ciclo_de_vida, redirect_slashes=False)
    app.state.config = config
    responder_422_sem_eco(app)

    # O motor só conecta no primeiro uso, então criar o app não exige o banco no ar.
    app.state.motor = criar_motor(config.database_url)
    sessoes = criar_fabrica_de_sessoes(app.state.motor)
    relogio = RelogioDoSistema()
    app.state.contas = ServicoContas(
        repositorio=RepositorioContasSql(sessoes),
        hasher=HasherArgon2(),
        emissor=EmissorJwt(config.jwt_segredo, relogio),
        relogio=relogio,
    )
    app.state.agentes = agentes or proprios
    app.state.conversas = ServicoConversas(RepositorioConversasSql(sessoes))
    app.state.perguntas = ServicoPerguntas(
        RepositorioPerguntasSql(sessoes),
        app.state.agentes,
        partial(referencia_para_rastreio, segredo=config.jwt_segredo),
    )
    app.state.curriculos = ServicoCurriculos(
        RepositorioCurriculosSql(sessoes), leitor or proprio_leitor
    )
    app.state.perfis = ServicoPerfis(RepositorioPerfisSql(sessoes))
    app.state.planos = ServicoPlanos(RepositorioPlanosSql(sessoes))
    app.state.impacto = ServicoDadosDeImpacto(RepositorioDadosDeImpactoSql(sessoes))
    app.state.mercado = mercado or proprio_mercado
    app.state.rede = ServicoRede(RepositorioRedeSql(sessoes), recodificar)
    app.include_router(rotas_auth)
    app.include_router(rotas_curriculo)
    app.include_router(rotas_conversas)
    app.include_router(rotas_perguntas)
    app.include_router(rotas_conta)
    app.include_router(rotas_perfil)
    app.state.oportunidades = CatalogoSql(sessoes)
    app.include_router(rotas_oportunidades)
    app.include_router(rotas_plano)
    app.include_router(rotas_impacto)
    app.include_router(rotas_mercado)
    app.include_router(rotas_rede)
    app.add_middleware(ProtegeErros)
    # Por último para ficar por fora e alcançar as respostas do ProtegeErros.
    app.add_middleware(SemCache)

    @app.get("/health")
    async def saude() -> Saude:
        return Saude(status="ok")

    return app


def app_de_ambiente() -> FastAPI:
    """Entrada para `uvicorn --factory`: lê a configuração do ambiente."""
    return criar_app(Config.de_ambiente())
