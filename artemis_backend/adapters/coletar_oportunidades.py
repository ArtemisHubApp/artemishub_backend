import argparse
import asyncio
import json
import os
from datetime import UTC, datetime
from pathlib import Path

import httpx
from pydantic import TypeAdapter

from artemis_backend.adapters.banco import criar_fabrica_de_sessoes, criar_motor
from artemis_backend.adapters.greenhouse import FonteGreenhouse, interpretar
from artemis_backend.adapters.oportunidades_sql import CatalogoSql
from artemis_backend.domain.oportunidades import Item

FONTES = TypeAdapter(list[FonteGreenhouse])
CURADORIA = TypeAdapter(list[Item])


async def executar(
    snapshot: str, config: Path, fixtures: Path | None, academia: Path | None = None
) -> int:
    fontes = FONTES.validate_json(config.read_bytes())
    chaves = {fonte.chave for fonte in fontes}
    if len(chaves) != len(fontes) or "academia-curada" in chaves:
        raise ValueError("Chaves de fontes duplicadas ou reservadas")
    observada_em = datetime.now(UTC)
    motor = criar_motor(os.environ["DATABASE_URL"])
    catalogo = CatalogoSql(criar_fabrica_de_sessoes(motor))
    relatorio = {}

    async def importar(fonte: FonteGreenhouse, cliente: httpx.AsyncClient) -> dict:
        if fixtures is None:
            if not fonte.publicada:
                return {"estado": "desabilitada"}
            resposta = await cliente.get(
                f"https://boards-api.greenhouse.io/v1/boards/{fonte.board}/jobs",
                params={"content": "true"},
            )
            resposta.raise_for_status()
            payload = resposta.json()
        else:
            payload = json.loads((fixtures / f"{fonte.chave}.json").read_bytes())
        itens, encerrados, observados = interpretar(fonte, payload)
        resultado = await catalogo.publicar(
            fonte.chave,
            fonte.organizacao,
            observada_em,
            snapshot,
            itens,
            encerrados,
        )
        return {
            "estado": "ok",
            "lidas": len(observados),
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
        arquivo = fixtures / "academia.json" if fixtures else academia
        if arquivo is not None and (academia is not None or arquivo.exists()):
            try:
                itens = CURADORIA.validate_json(arquivo.read_bytes())
                if any(item.tipo == "vaga" for item in itens):
                    raise ValueError("Catálogo da Academia não admite vagas")
                relatorio["academia-curada"] = {
                    "estado": "ok",
                    "lidas": len(itens),
                    **await catalogo.publicar(
                        "academia-curada", "Academia Artemis", observada_em, snapshot, itens, set()
                    ),
                }
            except Exception as erro:
                relatorio["academia-curada"] = {"estado": "falha", "erro": type(erro).__name__}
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
