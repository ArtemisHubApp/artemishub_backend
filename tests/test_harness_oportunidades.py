import asyncio
import json
import os
import re
import subprocess
import uuid
from datetime import UTC, datetime
from pathlib import Path

import pytest
import sqlalchemy as sa
from sqlalchemy.engine import make_url

from artemis_backend.adapters.tabelas import oportunidades, oportunidades_salvas
from ferramentas.harness_oportunidades import RELATORIO

pytestmark = pytest.mark.skipif(
    os.getenv("ARTEMIS_HARNESS_OPORTUNIDADES") != "1", reason="use a harness de oportunidades"
)

LISTA = "/v1/oportunidades"
MARCADOR = "RELATORIO_OPORTUNIDADES "
CATALOGO_ACADEMIA = Path(__file__).resolve().parents[1] / "config" / "academia.json"


def vaga(id_, titulo, *, local="São Paulo, Brasil (Remote)", descricao=""):
    return {
        "id": id_,
        "title": titulo,
        "location": {"name": local},
        "content": descricao,
        "absolute_url": f"https://example.com/{id_}",
    }


def quadro(*vagas, total=None):
    return {"jobs": vagas, "meta": {"total": len(vagas) if total is None else total}}


@pytest.fixture
def rede(postgres):
    rede = "artemis-oportunidades-" + uuid.uuid4().hex
    subprocess.run(
        ["docker", "network", "create", "--internal", rede], check=True, capture_output=True
    )
    id_ = postgres.get_wrapped_container().id
    try:
        subprocess.run(
            ["docker", "network", "connect", "--alias", "postgres", rede, id_],
            check=True,
            capture_output=True,
        )
        yield rede
    finally:
        subprocess.run(["docker", "rm", "-f", rede + "-dag"], check=False, capture_output=True)
        subprocess.run(["docker", "network", "disconnect", rede, id_], check=False)
        subprocess.run(["docker", "network", "rm", rede], check=False)


async def test_dag_oportunidades(app, cliente, ana, entrar_como, sessao, rede, tmp_path):
    # No Linux, o pytest cria `tmp_path` como 0700 do runner; o Airflow roda como UID 50000.
    tmp_path.chmod(0o755)
    url = make_url(app.state.motor.url).set(host="postgres", port=5432)
    historico = json.loads(RELATORIO.read_text(encoding="utf-8"))
    config_real = json.loads(Path("config/oportunidades.json").read_text(encoding="utf-8"))
    por_chave = {item["chave"]: item for item in config_real}
    assert {"quintoandar", "wellhub", "ciandt", "backend-br"}.issubset(por_chave)

    def gravar_fixture(caminho: Path, dados: object) -> None:
        caminho.write_text(json.dumps(dados), encoding="utf-8")
        caminho.chmod(0o644)

    academia_real = json.loads(CATALOGO_ACADEMIA.read_text(encoding="utf-8"))

    async def executar(
        etapa,
        snapshot,
        quinto,
        wellhub,
        *,
        lever=None,
        backend_br=None,
        falha=False,
    ):
        chaves_etapa = ["quintoandar", "wellhub"]
        if lever is not None:
            chaves_etapa.append("ciandt")
        if backend_br is not None:
            chaves_etapa.append("backend-br")
        gravar_fixture(tmp_path / "fontes.json", [por_chave[c] for c in chaves_etapa])
        for fonte, payload in (("quintoandar", quinto), ("wellhub", wellhub)):
            gravar_fixture(tmp_path / f"{fonte}.json", payload)
        for nome_arq, payload in (("ciandt", lever), ("backend-br", backend_br)):
            caminho = tmp_path / f"{nome_arq}.json"
            if payload is None:
                caminho.unlink(missing_ok=True)
            else:
                gravar_fixture(caminho, payload)
        gravar_fixture(
            tmp_path / "academia.json",
            [
                {
                    "id_externo": "curso",
                    "tipo": "curso",
                    "titulo": "Curso fictício",
                    "organizacao": "Escola Fictícia",
                    "formato": "online",
                    "gratuito": True,
                    "url": "https://example.com/curso",
                },
                {
                    "id_externo": "evento",
                    "tipo": "evento",
                    "titulo": "Evento fictício",
                    "organizacao": "Escola Fictícia",
                    "formato": "hibrido",
                    "gratuito": False,
                    "url": "https://example.com/evento",
                },
                *academia_real,
            ],
        )
        ambiente = {
            **os.environ,
            "ARTEMIS_SNAPSHOT": snapshot,
            "DATABASE_URL": url.render_as_string(hide_password=False),
        }
        nome = rede + "-dag"
        resposta = await asyncio.to_thread(
            subprocess.run,
            [
                "docker",
                "run",
                "--rm",
                "--name",
                nome,
                "--tmpfs",
                "/opt/airflow:uid=50000,gid=0,size=128m",
                "--network",
                rede,
                "-e",
                "DATABASE_URL",
                "-e",
                "ARTEMIS_SNAPSHOT",
                "-e",
                "ARTEMIS_FONTES=/fixtures/fontes.json",
                "-e",
                "ARTEMIS_FIXTURES=/fixtures",
                "--mount",
                f"type=bind,source={tmp_path},target=/fixtures,readonly",
                "artemis-oportunidades",
            ],
            env=ambiente,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=300,
            check=False,
        )
        logs = resposta.stdout + resposta.stderr
        registros = re.findall(MARCADOR + r"(\{[^\n]+\})", logs)
        fontes = json.loads(registros[-1]) if registros else {}
        historico["execucoes"].append(
            {"etapa": etapa, "codigo": resposta.returncode, "fontes": fontes},
        )
        RELATORIO.write_text(json.dumps(historico, indent=2), encoding="utf-8")
        # Mostra diagnósticos da DAG, escondendo credenciais descartáveis em caso de falha.
        seguros = logs.replace(url.render_as_string(hide_password=False), "<URL>")
        assert fontes, seguros[-5000:]
        assert (resposta.returncode != 0) == falha, seguros[-3500:]
        return fontes

    async def listar(**filtros):
        resposta = await cliente.get(LISTA, params=filtros, headers=ana)
        assert resposta.status_code == 200, resposta.text
        return resposta.json()["oportunidades"]

    bia = await entrar_como("bia@example.com")
    q = vaga(1, "Engenheira de software sênior", descricao="<p>Vaga exclusiva para mulheres.</p>")
    q["absolute_url"] = "https://job-boards.greenhouse.io/quintoandar/jobs/1"
    q_homonima = vaga(4, "Engenheira de software sênior", descricao="<p>Time de dados.</p>")
    w = vaga(1, "Software Engineer", descricao="Women are encouraged to apply.")
    w["absolute_url"] = "https://example.com/wellhub/1"
    lever = [
        [
            {
                "id": "fixture-alias",
                "text": q["title"],
                "hostedUrl": q["absolute_url"] + "?utm_source=fixture",
                "categories": {"location": "São Paulo, Brasil"},
                "workplaceType": "remote",
                "descriptionPlain": "Vaga exclusiva para mulheres.",
            }
        ]
    ]
    hoje_iso = datetime.now(UTC).strftime("%Y-%m-%dT12:00:00Z")
    comunidade = [
        [
            {
                "number": 500,
                "state": "open",
                "title": "[São Paulo] Engenheira de Dados na Empresa Fictícia",
                "body": "Inscreva-se em https://example.com/comunidade/500?utm_source=gh",
                "created_at": hoje_iso,
                "labels": [{"name": "Pleno"}],
            }
        ]
    ]
    comunidade_sem_vaga = [
        [
            {
                "number": 501,
                "state": "open",
                "title": "[São Paulo] Recrutadora na Empresa X",
                "body": "",
                "created_at": hoje_iso,
                "labels": [],
            }
        ]
    ]
    inelegivel = quadro(vaga(9, "Recrutadora"))
    primeira = quadro(
        q, q_homonima, vaga(2, "Recrutadora"), vaga(3, "Software Engineer", local="USA")
    )
    publicacao = await executar(
        "publicação", "um", primeira, quadro(w), lever=lever, backend_br=comunidade
    )
    assert publicacao["quintoandar"]["novas"] == 2
    assert publicacao["ciandt"]["duplicadas"] == 1
    assert publicacao["backend-br"]["novas"] == 1
    assert publicacao["backend-br"]["completa"] is False
    assert len(await listar(tipo="vaga")) == 4
    (vaga_publicada,) = await listar(
        tipo="vaga",
        busca="engenheira de software",
        uf="SP",
        modelo="remoto",
        nivel="senior",
        afirmativa="true",
    )
    assert all(vaga_publicada[c] is None for c in ("cbo", "inscricoes_ate", "publicada_em"))
    assert len(await listar(tipo="vaga", afirmativa="false")) == 3
    assert publicacao["academia-curada"]["novas"] == len(academia_real) + 2
    (curso_real,) = await listar(tipo="curso", busca="CS50x", gratuito="true", formato="online")
    assert curso_real["url"] == "https://cs50.harvard.edu/x/"
    (curso,) = await listar(
        tipo=["curso", "evento"],
        busca="Curso fictício",
        gratuito="true",
        formato=["online", "hibrido"],
    )
    assert curso["tipo"] == "curso"
    (evento,) = await listar(tipo=["curso", "evento"], gratuito="false", formato="hibrido")
    assert evento["tipo"] == "evento"
    id_ = vaga_publicada["id"]
    assert (await cliente.put(f"{LISTA}/{id_}/salva", headers=ana)).status_code == 204
    assert (await cliente.get(LISTA, params={"salvas": "true"}, headers=bia)).json()["total"] == 0
    repetida = await executar(
        "reexecução", "um", primeira, quadro(w), lever=lever, backend_br=comunidade
    )
    assert repetida["quintoandar"]["repetida"] == 1
    total = await sessao.scalar(sa.select(sa.func.count()).select_from(oportunidades))
    assert total == 7 + len(academia_real)
    q["title"] += " II"
    q["absolute_url"] = "https://job-boards.greenhouse.io/quintoandar/jobs/1-atualizada"
    atualizacao = await executar(
        "atualização e mudança de link",
        "dois",
        quadro(q, q_homonima),
        inelegivel,
        lever=lever,
        backend_br=comunidade_sem_vaga,
    )
    assert atualizacao["quintoandar"]["links_alterados"] == 1
    assert atualizacao["backend-br"]["arquivadas"] == 0
    vazio = await executar("vazio inesperado", "vazio", quadro(), quadro(w), lever=[[]], falha=True)
    assert vazio["quintoandar"]["erro"] == "SnapshotVazio"
    assert vazio["ciandt"]["erro"] == "SnapshotVazio"
    assert len(await listar(tipo="vaga")) == 4
    falha_pag = await executar(
        "falha de paginação e parcial",
        "tres",
        quadro(total=1),
        quadro({**w, "status": "closed"}),
        lever=[[{"id": "x"}], [{"id": "x"}]],
        falha=True,
    )
    assert falha_pag["quintoandar"]["estado"] == "falha"
    assert falha_pag["ciandt"]["estado"] == "falha"
    assert falha_pag["wellhub"]["arquivadas"] == 1
    assert len(await listar(tipo="vaga")) == 3
    (atual,) = await listar(tipo="vaga", salvas="true")
    assert atual["id"] == id_ and atual["titulo"].endswith(" II")
    assert atual["url"] == q["absolute_url"]
    assert atual["vista_pela_primeira_vez_em"] == vaga_publicada["vista_pela_primeira_vez_em"]
    lever_sem_vaga = [
        [
            {
                "id": "não-stem",
                "text": "Recrutadora",
                "hostedUrl": "https://example.com/recrutamento",
                "descriptionPlain": "",
                "categories": {"location": "São Paulo"},
            }
        ]
    ]
    await executar(
        "primeira ausência completa",
        "quatro",
        inelegivel,
        inelegivel,
        lever=lever,
        backend_br=comunidade_sem_vaga,
    )
    assert len(await listar(tipo="vaga")) == 3
    arquivos = await executar(
        "segunda ausência completa",
        "cinco",
        inelegivel,
        inelegivel,
        lever=lever,
        backend_br=comunidade_sem_vaga,
    )
    assert arquivos["quintoandar"]["arquivadas"] == 2
    assert len(await listar(tipo="vaga")) == 2
    (sobrevivente,) = await listar(tipo="vaga", salvas="true")
    assert sobrevivente["id"] == id_ and sobrevivente["fonte"] == "CI&T"
    await executar(
        "primeira ausência da segunda fonte",
        "seis",
        inelegivel,
        inelegivel,
        lever=lever_sem_vaga,
        backend_br=comunidade_sem_vaga,
    )
    ultima_ausencia = await executar(
        "segunda ausência da segunda fonte",
        "sete",
        inelegivel,
        inelegivel,
        lever=lever_sem_vaga,
        backend_br=comunidade_sem_vaga,
    )
    assert ultima_ausencia["ciandt"]["arquivadas"] == 1
    assert len(await listar(tipo="vaga")) == 1
    assert await sessao.scalar(sa.select(sa.func.count()).select_from(oportunidades_salvas)) == 1
