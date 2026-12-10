import asyncio
import re
import uuid
from datetime import UTC, datetime

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import create_async_engine

from artemis_backend.adapters.tabelas import (
    Base,
    ComentarioDaRede,
    Conversa,
    CurtidaDaRede,
    Mensagem,
    Publicacao,
    SalvaDaRede,
    Usuaria,
)
from tests.apoio.banco import config_alembic


async def nomes_de_tabelas(url: str) -> set[str]:
    motor = create_async_engine(url)
    async with motor.connect() as conexao:
        nomes = await conexao.run_sync(lambda c: set(inspect(c).get_table_names()))
    await motor.dispose()
    return nomes - {"alembic_version"}


async def diferencas_entre_migracao_e_modelos(url: str) -> list:
    motor = create_async_engine(url)
    async with motor.connect() as conexao:

        def comparar(c):
            contexto = MigrationContext.configure(c, opts={"compare_type": True})
            return compare_metadata(contexto, Base.metadata)

        diferencas = await conexao.run_sync(comparar)
    await motor.dispose()
    return diferencas


async def test_migracao_sobe_desce_e_bate_com_os_modelos(criar_banco_vazio):
    url = await criar_banco_vazio()
    alembic = config_alembic(url)

    await asyncio.to_thread(command.upgrade, alembic, "head")
    assert await nomes_de_tabelas(url) == {
        "usuarias",
        "conversas",
        "mensagens",
        "curriculos",
        "perfis",
        "dados_de_impacto",
        "publicacoes",
        "imagens_da_rede",
        "comentarios_da_rede",
        "curtidas_da_rede",
        "salvas_da_rede",
        "etapas_do_alvo",
        "oportunidades",
        "oportunidades_salvas",
        "coletas_de_oportunidades",
    }

    await asyncio.to_thread(command.downgrade, alembic, "base")
    assert await nomes_de_tabelas(url) == set()

    await asyncio.to_thread(command.upgrade, alembic, "head")
    assert await diferencas_entre_migracao_e_modelos(url) == []


def nova_usuaria(email: str = "ana@example.com") -> Usuaria:
    return Usuaria(
        id=uuid.uuid4(),
        nome="Ana Souza",
        email=email,
        senha_hash="hash",
        consentiu_em=datetime.now(UTC),
    )


async def test_apagar_usuaria_apaga_conversas_e_mensagens(banco):
    usuaria = nova_usuaria()
    conversa = Conversa(id=uuid.uuid4(), usuaria_id=usuaria.id)
    pergunta = Mensagem(id=uuid.uuid4(), conversa_id=conversa.id, papel="usuaria", texto="oi")
    resposta = Mensagem(
        id=uuid.uuid4(),
        conversa_id=conversa.id,
        papel="artemis",
        texto="olá",
        pergunta_id=pergunta.id,
    )
    banco.add(usuaria)
    await banco.flush()
    banco.add(conversa)
    await banco.flush()
    banco.add(pergunta)
    await banco.flush()
    banco.add(resposta)
    await banco.commit()

    await banco.delete(usuaria)
    await banco.commit()

    for modelo in (Usuaria, Conversa, Mensagem):
        assert await banco.scalar(select(func.count()).select_from(modelo)) == 0


async def test_papel_invalido_e_recusado(banco):
    usuaria = nova_usuaria()
    conversa = Conversa(id=uuid.uuid4(), usuaria_id=usuaria.id)
    banco.add(usuaria)
    await banco.flush()
    banco.add(conversa)
    await banco.flush()
    banco.add(Mensagem(id=uuid.uuid4(), conversa_id=conversa.id, papel="robo", texto="x"))
    with pytest.raises(IntegrityError, match="papel"):
        await banco.flush()


async def test_email_repetido_e_recusado(banco):
    banco.add(nova_usuaria("maria@example.com"))
    await banco.flush()
    banco.add(nova_usuaria("maria@example.com"))
    with pytest.raises(IntegrityError, match="email"):
        await banco.flush()


async def test_indice_de_conversas_por_usuaria_e_data_existe(banco):
    resultado = await banco.execute(
        text("SELECT indexdef FROM pg_indexes WHERE tablename = 'conversas'")
    )
    definicoes = [linha[0] for linha in resultado]
    assert any("(usuaria_id, atualizada_em)" in d for d in definicoes)


async def test_indice_de_mensagens_por_conversa_existe(banco):
    resultado = await banco.execute(
        text("SELECT indexdef FROM pg_indexes WHERE tablename = 'mensagens'")
    )
    definicoes = [linha[0] for linha in resultado]
    assert any("(conversa_id)" in d for d in definicoes)


async def test_mensagens_tem_indice_em_pergunta_id(criar_banco_vazio):
    url = await criar_banco_vazio()
    await asyncio.to_thread(command.upgrade, config_alembic(url), "head")
    motor = create_async_engine(url)
    async with motor.connect() as conexao:
        indices = await conexao.run_sync(lambda c: inspect(c).get_indexes("mensagens"))
    await motor.dispose()
    assert any(
        i["name"] == "ix_mensagens_pergunta_id" and i["column_names"] == ["pergunta_id"]
        for i in indices
    )


async def colunas_de_usuarias(url: str) -> set[str]:
    motor = create_async_engine(url)
    async with motor.connect() as conexao:
        colunas = await conexao.run_sync(
            lambda c: {coluna["name"] for coluna in inspect(c).get_columns("usuarias")}
        )
    await motor.dispose()
    return colunas


async def test_migracao_do_nome_da_nome_provisorio_as_contas_existentes(criar_banco_vazio):
    url = await criar_banco_vazio()
    alembic = config_alembic(url)
    await asyncio.to_thread(command.upgrade, alembic, "0003")
    motor = create_async_engine(url)
    async with motor.begin() as conexao:
        await conexao.execute(
            text(
                "INSERT INTO usuarias (id, email, senha_hash, consentiu_em) "
                "VALUES (gen_random_uuid(), 'antiga@example.com', 'hash', now())"
            )
        )

    await asyncio.to_thread(command.upgrade, alembic, "head")

    async with motor.connect() as conexao:
        assert (await conexao.execute(text("SELECT nome FROM usuarias"))).scalar_one() == "Usuária"
        with pytest.raises(IntegrityError):
            await conexao.execute(
                text(
                    "INSERT INTO usuarias (id, email, senha_hash, consentiu_em) "
                    "VALUES (gen_random_uuid(), 'sem-nome@example.com', 'hash', now())"
                )
            )
    await motor.dispose()

    await asyncio.to_thread(command.downgrade, alembic, "0003")
    assert "nome" not in await colunas_de_usuarias(url)


async def checks_da_tabela(url: str, tabela: str) -> str:
    motor = create_async_engine(url)
    async with motor.connect() as conexao:
        linhas = await conexao.execute(
            text(
                "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
                "WHERE conrelid = CAST(:t AS regclass) AND contype = 'c'"
            ),
            {"t": tabela},
        )
        definicoes = " ".join(linha[0] for linha in linhas)
    await motor.dispose()
    return definicoes


async def test_checks_do_perfil_e_do_impacto_batem_com_o_dominio(criar_banco_vazio):
    from artemis_backend.domain import impacto, perfil

    url = await criar_banco_vazio()
    await asyncio.to_thread(command.upgrade, config_alembic(url), "head")
    checks_perfil = await checks_da_tabela(url, "perfis")
    checks_impacto = await checks_da_tabela(url, "dados_de_impacto")
    literais = set(re.findall(r"'([^']+)'", checks_perfil))
    esperados = {
        *perfil.SITUACOES,
        *perfil.FORMACOES,
        *perfil.AREAS,
        *perfil.EXPERIENCIAS,
        *perfil.UFS,
        *perfil.ALVOS,
        *perfil.ESTADOS_DO_ONBOARDING,
    }
    assert esperados <= literais
    assert literais - esperados <= {"{}"}
    literais_impacto = set(re.findall(r"'([^']+)'", checks_impacto))
    assert literais_impacto == {*impacto.FAIXAS_DE_IDADE, *impacto.CORES_OU_RACAS, *impacto.GENEROS}


async def test_checks_da_rede_batem_com_o_dominio(criar_banco_vazio):
    from artemis_backend.domain import rede

    url = await criar_banco_vazio()
    await asyncio.to_thread(command.upgrade, config_alembic(url), "head")
    checks = await checks_da_tabela(url, "publicacoes")
    assert set(re.findall(r"'([^']+)'", checks)) == set(rede.TEMAS)
    assert str(rede.TAMANHO_DA_PUBLICACAO) in checks
    assert str(rede.TAMANHO_DO_COMENTARIO) in await checks_da_tabela(url, "comentarios_da_rede")
    assert str(rede.TAMANHO_DA_DESCRICAO) in await checks_da_tabela(url, "imagens_da_rede")


async def test_apagar_usuaria_apaga_o_que_ela_fez_na_rede(banco):
    ana = nova_usuaria()
    bia = nova_usuaria("bia@example.com")
    banco.add_all([ana, bia])
    await banco.flush()
    da_ana = Publicacao(id=uuid.uuid4(), usuaria_id=ana.id, tema="carreira", texto="oi")
    da_bia = Publicacao(id=uuid.uuid4(), usuaria_id=bia.id, tema="trocas", texto="olá")
    banco.add_all([da_ana, da_bia])
    await banco.flush()
    banco.add_all(
        [
            ComentarioDaRede(
                id=uuid.uuid4(), publicacao_id=da_bia.id, usuaria_id=ana.id, texto="boa"
            ),
            CurtidaDaRede(publicacao_id=da_bia.id, usuaria_id=ana.id),
            SalvaDaRede(publicacao_id=da_bia.id, usuaria_id=ana.id),
            CurtidaDaRede(publicacao_id=da_ana.id, usuaria_id=bia.id),
        ]
    )
    await banco.commit()

    await banco.delete(ana)
    await banco.commit()

    assert await banco.scalar(select(Publicacao.id)) == da_bia.id
    for modelo in (ComentarioDaRede, CurtidaDaRede, SalvaDaRede):
        assert await banco.scalar(select(func.count()).select_from(modelo)) == 0


async def test_tema_fora_da_lista_e_recusado_pelo_banco(banco):
    ana = nova_usuaria()
    banco.add(ana)
    await banco.flush()
    banco.add(Publicacao(id=uuid.uuid4(), usuaria_id=ana.id, tema="vagas", texto="oi"))
    with pytest.raises(IntegrityError):
        await banco.commit()


async def test_checks_do_plano_batem_com_o_dominio(criar_banco_vazio):
    from artemis_backend.domain import plano

    url = await criar_banco_vazio()
    await asyncio.to_thread(command.upgrade, config_alembic(url), "head")
    checks = await checks_da_tabela(url, "etapas_do_alvo")
    literais = set(re.findall(r"'([^']+)'", checks))
    esperados = {
        *plano.ESTADOS,
        *plano.ETAPAS,
        *(e for etapas in plano.ETAPAS.values() for e in etapas),
    }
    assert literais == esperados


async def test_etapa_de_outro_alvo_e_recusada_pelo_banco(banco):
    from artemis_backend.adapters.tabelas import EtapaDoAlvo

    usuaria = nova_usuaria()
    banco.add(usuaria)
    await banco.commit()
    banco.add(EtapaDoAlvo(usuaria_id=usuaria.id, alvo="valor", etapa="bolsas", estado="concluida"))
    with pytest.raises(IntegrityError):
        await banco.commit()


async def test_apagar_usuaria_apaga_as_etapas(banco):
    from artemis_backend.adapters.tabelas import EtapaDoAlvo

    usuaria = nova_usuaria()
    banco.add(usuaria)
    await banco.commit()
    banco.add(EtapaDoAlvo(usuaria_id=usuaria.id, alvo="valor", etapa="faixa", estado="concluida"))
    await banco.commit()

    await banco.delete(usuaria)
    await banco.commit()

    assert await banco.scalar(select(func.count()).select_from(EtapaDoAlvo)) == 0


async def test_migracao_0012_para_0013_preserva_vaga_salva(criar_banco_vazio):
    url = await criar_banco_vazio()
    alembic = config_alembic(url)
    await asyncio.to_thread(command.upgrade, alembic, "0012")
    motor = create_async_engine(url)
    usuaria_id = uuid.uuid4()
    vaga_id = uuid.uuid4()
    primeira = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)
    dados = (
        '{"tipo": "vaga", "titulo": "Engenheira de Software", "organizacao": "Empresa Alfa", '
        '"url": "https://example.com/vagas/salva-0012", "afirmativa": false, "gratuito": false}'
    )
    async with motor.begin() as conexao:
        await conexao.execute(
            text(
                "INSERT INTO usuarias (id, nome, email, senha_hash, consentiu_em) "
                "VALUES (:id, 'Ana', 'salva0012@example.com', 'hash', now())"
            ),
            {"id": usuaria_id},
        )
        await conexao.execute(
            text(
                "INSERT INTO oportunidades "
                "(id, chave_url, canonica_id, fonte_id, id_externo, fonte, dados, primeira, "
                "ultima, ausencias, arquivada) "
                "VALUES (:id, :chave_url, NULL, 'alfa', '12', 'Empresa Alfa', "
                "CAST(:dados AS jsonb), :primeira, :primeira, 0, false)"
            ),
            {
                "id": vaga_id,
                "chave_url": "https://example.com/vagas/salva-0012",
                "dados": dados,
                "primeira": primeira,
            },
        )
        await conexao.execute(
            text("INSERT INTO oportunidades_salvas (usuaria_id, oportunidade_id) VALUES (:u, :o)"),
            {"u": usuaria_id, "o": vaga_id},
        )

    await asyncio.to_thread(command.upgrade, alembic, "head")

    async with motor.connect() as conexao:
        colunas = await conexao.run_sync(
            lambda c: {col["name"] for col in inspect(c).get_columns("oportunidades")}
        )
        indices = await conexao.run_sync(lambda c: inspect(c).get_indexes("oportunidades"))
        linha = (
            await conexao.execute(
                text(
                    "SELECT id, chave_url, chave_quadro, oficial, primeira "
                    "FROM oportunidades WHERE id = :id"
                ),
                {"id": vaga_id},
            )
        ).one()
        salva = (
            await conexao.execute(
                text(
                    "SELECT usuaria_id, oportunidade_id "
                    "FROM oportunidades_salvas WHERE oportunidade_id = :id"
                ),
                {"id": vaga_id},
            )
        ).one()

    assert {"chave_quadro", "oficial"} <= colunas
    assert any(i["name"] == "ix_oportunidades_chave_quadro" for i in indices)
    assert linha.id == vaga_id
    assert linha.chave_url == "https://example.com/vagas/salva-0012"
    assert linha.chave_quadro is None
    assert linha.oficial is True
    assert linha.primeira == primeira
    assert (salva.usuaria_id, salva.oportunidade_id) == (usuaria_id, vaga_id)

    await asyncio.to_thread(command.downgrade, alembic, "0012")
    async with motor.connect() as conexao:
        colunas_pos_downgrade = await conexao.run_sync(
            lambda c: {col["name"] for col in inspect(c).get_columns("oportunidades")}
        )
        salva_pos_downgrade = (
            await conexao.execute(
                text(
                    "SELECT count(*) FROM oportunidades_salvas "
                    "WHERE usuaria_id = :u AND oportunidade_id = :o"
                ),
                {"u": usuaria_id, "o": vaga_id},
            )
        ).scalar_one()
    assert "chave_quadro" not in colunas_pos_downgrade
    assert "oficial" not in colunas_pos_downgrade
    assert salva_pos_downgrade == 1

    await asyncio.to_thread(command.upgrade, alembic, "head")
    await motor.dispose()
