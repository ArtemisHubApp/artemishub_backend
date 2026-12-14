import argparse
import asyncio
import json
import os
from datetime import UTC, datetime
from pathlib import Path

import httpx
from pydantic import TypeAdapter

from artemis_backend.adapters import academia, descobrir_academia, github_vagas, lever
from artemis_backend.adapters.banco import criar_fabrica_de_sessoes, criar_motor
from artemis_backend.adapters.greenhouse import FonteGreenhouse, interpretar
from artemis_backend.adapters.oportunidades_sql import CatalogoSql
from artemis_backend.domain.oportunidades import Item

FONTES = TypeAdapter(list[FonteGreenhouse])
CURADORIA = TypeAdapter(list[Item])


async def executar(
    snapshot: str, config: Path, fixtures: Path | None, catalogo_academia: Path | None = None
) -> int:
    fontes = FONTES.validate_json(config.read_bytes())
    chaves = {fonte.chave for fonte in fontes}
    if len(chaves) != len(fontes) or any(chave.startswith("academia-") for chave in chaves):
        raise ValueError("Chaves de fontes duplicadas ou reservadas")
    observada_em = datetime.now(UTC)
    motor = criar_motor(os.environ["DATABASE_URL"])
    catalogo = CatalogoSql(criar_fabrica_de_sessoes(motor))
    relatorio = {}

    async def importar(fonte: FonteGreenhouse, cliente: httpx.AsyncClient) -> dict:
        arquivo = fixtures / f"{fonte.chave}.json" if fixtures else None
        if arquivo is None and not fonte.publicada:
            return {"estado": "desabilitada"}
        if arquivo is not None and not arquivo.is_file():
            if fonte.publicada:
                raise ValueError("Fixture da fonte ausente")
            return {"estado": "sem_fixture"}

        if fonte.adaptador == "lever":
            paginas = (
                json.loads(arquivo.read_bytes()) if arquivo else await lever.coletar(cliente, fonte)
            )
            itens, lidas, completa = lever.interpretar_lever(fonte, paginas)
            encerrados = set()
        elif fonte.adaptador == "github_issues":
            paginas = (
                json.loads(arquivo.read_bytes())
                if arquivo
                else await github_vagas.coletar(cliente, fonte)
            )
            itens, lidas, completa = github_vagas.interpretar_github(
                fonte, paginas, observada_em=observada_em
            )
            encerrados = set()
        else:
            if arquivo:
                payload = json.loads(arquivo.read_bytes())
            else:
                resposta = await cliente.get(
                    f"https://boards-api.greenhouse.io/v1/boards/{fonte.board}/jobs",
                    params={"content": "true"},
                )
                resposta.raise_for_status()
                payload = resposta.json()
            itens, encerrados, observados = interpretar(fonte, payload)
            lidas = len(observados)
            completa = fonte.teto is None
            if fonte.teto is not None:
                itens = itens[: fonte.teto]
                encerrados = set()
        resultado = await catalogo.publicar(
            fonte.chave,
            fonte.organizacao,
            observada_em,
            snapshot,
            itens,
            encerrados,
            completa=completa,
            lidas=lidas,
            adaptador=fonte.adaptador,
            board=fonte.board,
            oficial=fonte.adaptador in {"greenhouse", "lever"},
            expiracao_dias=fonte.expiracao_dias,
        )
        return {
            "estado": "ok",
            "lidas": lidas,
            "completa": completa,
            "elegiveis": len(itens),
            "encerradas": len(encerrados),
            **resultado,
        }

    try:
        async with httpx.AsyncClient(
            timeout=20, follow_redirects=False, trust_env=False
        ) as cliente:
            for fonte in fontes:
                try:
                    relatorio[fonte.chave] = await importar(fonte, cliente)
                except Exception as erro:
                    relatorio[fonte.chave] = {"estado": "falha", "erro": type(erro).__name__}
            if fixtures is None:
                for chave, organizacao, descobrir in academia.FONTES:
                    try:
                        itens = await descobrir(cliente)
                        if not itens:
                            raise ValueError("Catálogo da Academia sem cursos elegíveis")
                        relatorio[chave] = {
                            "estado": "ok",
                            "lidas": len(itens),
                            "completa": False,
                            **await catalogo.publicar(
                                chave,
                                organizacao,
                                observada_em,
                                snapshot,
                                itens,
                                set(),
                                completa=False,
                                lidas=len(itens),
                            ),
                        }
                    except Exception as erro:
                        relatorio[chave] = {"estado": "falha", "erro": type(erro).__name__}
        arquivo = fixtures / "academia.json" if fixtures else catalogo_academia
        itens_curados: list[Item] = []
        if arquivo is not None and (fixtures is None or arquivo.exists()):
            try:
                itens = CURADORIA.validate_json(arquivo.read_bytes())
                if any(item.tipo == "vaga" for item in itens):
                    raise ValueError("Catálogo da Academia não admite vagas")
                itens_curados = itens
                relatorio["academia-curada"] = {
                    "estado": "ok",
                    "lidas": len(itens),
                    **await catalogo.publicar(
                        "academia-curada",
                        "Academia Artemis",
                        observada_em,
                        snapshot,
                        itens,
                        set(),
                    ),
                }
            except Exception as erro:
                relatorio["academia-curada"] = {"estado": "falha", "erro": type(erro).__name__}
        if fixtures is None:
            try:
                async with httpx.AsyncClient(follow_redirects=False, trust_env=False) as cliente:
                    descoberta = await descobrir_academia.descobrir(
                        cliente, itens_curados, observada_em.date()
                    )
                relatorio["academia-descoberta"] = {"estado": "informativo", "fontes": descoberta}
            except Exception as erro:
                relatorio["academia-descoberta"] = {
                    "estado": "informativo",
                    "diagnostico": {"estado": "falha", "erro": type(erro).__name__},
                }
    finally:
        await motor.dispose()
    print("RELATORIO_OPORTUNIDADES " + json.dumps(relatorio, ensure_ascii=True), flush=True)
    return int(any(fonte["estado"] == "falha" for fonte in relatorio.values()))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--fixtures", type=Path)
    parser.add_argument("--academia", type=Path)
    args = parser.parse_args()
    return asyncio.run(executar(args.snapshot, args.config, args.fixtures, args.academia))


if __name__ == "__main__":
    raise SystemExit(main())
