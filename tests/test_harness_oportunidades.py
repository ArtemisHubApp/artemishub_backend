import asyncio
import json
import os
import re
import subprocess
import uuid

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
    url = make_url(app.state.motor.url).set(host="postgres", port=5432)
    historico = json.loads(RELATORIO.read_text(encoding="utf-8"))

    async def executar(etapa, snapshot, quinto, wellhub, *, lever=None, falha=False):
        for fonte, payload in (("quintoandar", quinto), ("wellhub", wellhub)):
            (tmp_path / f"{fonte}.json").write_text(json.dumps(payload), encoding="utf-8")
        lever_path = tmp_path / "ciandt.json"
        if lever is None:
            lever_path.unlink(missing_ok=True)
        else:
            lever_path.write_text(json.dumps(lever), encoding="utf-8")
        (tmp_path / "academia.json").write_text(
            json.dumps(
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
                ]
            ),
            encoding="utf-8",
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
    inelegivel = quadro(vaga(9, "Recrutadora"))
    primeira = quadro(q, vaga(2, "Recrutadora"), vaga(3, "Software Engineer", local="USA"))
    publicacao = await executar("publicação", "um", primeira, quadro(w), lever=lever)
    assert publicacao["quintoandar"]["novas"] == 1
    assert publicacao["ciandt"]["duplicadas"] == 1
    assert len(await listar(tipo="vaga")) == 2
    (vaga_publicada,) = await listar(
        tipo="vaga", busca="engenheira", uf="SP", modelo="remoto", nivel="senior", afirmativa="true"
    )
    assert all(vaga_publicada[c] is None for c in ("cbo", "inscricoes_ate", "publicada_em"))
    assert len(await listar(tipo="vaga", afirmativa="false")) == 1
    (curso,) = await listar(
        tipo=["curso", "evento"], gratuito="true", formato=["online", "hibrido"]
    )
    assert curso["tipo"] == "curso"
    (evento,) = await listar(tipo=["curso", "evento"], gratuito="false", formato="hibrido")
    assert evento["tipo"] == "evento"
    id_ = vaga_publicada["id"]
    assert (await cliente.put(f"{LISTA}/{id_}/salva", headers=ana)).status_code == 204
    assert (await cliente.get(LISTA, params={"salvas": "true"}, headers=bia)).json()["total"] == 0
    repetida = await executar("reexecução", "um", primeira, quadro(w), lever=lever)
    assert repetida["quintoandar"]["repetida"] == 1
    assert await sessao.scalar(sa.select(sa.func.count()).select_from(oportunidades)) == 5
    q["title"] += " II"
    await executar("atualização e primeira ausência", "dois", quadro(q), inelegivel)
    vazio = await executar("vazio inesperado", "vazio", quadro(), quadro(w), lever=[[]], falha=True)
    assert vazio["quintoandar"]["erro"] == "SnapshotVazio"
    assert vazio["ciandt"]["erro"] == "SnapshotVazio"
    assert len(await listar(tipo="vaga")) == 2
    parcial = await executar(
        "falha parcial", "tres", quadro(total=1), quadro({**w, "status": "closed"}), falha=True
    )
    assert parcial["quintoandar"]["estado"] == "falha"
    assert parcial["wellhub"]["arquivadas"] == 1
    (atual,) = await listar(tipo="vaga", salvas="true")
    assert atual["id"] == id_ and atual["titulo"].endswith(" II")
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
        "primeira ausência completa", "quatro", inelegivel, inelegivel, lever=lever_sem_vaga
    )
    assert len(await listar(tipo="vaga")) == 1
    arquivos = await executar(
        "segunda ausência completa", "cinco", inelegivel, inelegivel, lever=lever_sem_vaga
    )
    assert arquivos["quintoandar"]["arquivadas"] == 1
    assert await listar(tipo="vaga") == []
    assert await sessao.scalar(sa.select(sa.func.count()).select_from(oportunidades_salvas)) == 1
