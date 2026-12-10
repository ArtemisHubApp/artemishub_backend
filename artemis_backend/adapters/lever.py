"""Lever Postings API (listas públicas com paginação por skip/limit)."""

from datetime import UTC, datetime

import httpx
from pydantic import BaseModel, Field, TypeAdapter

from artemis_backend.adapters.greenhouse import FonteGreenhouse, interpretar
from artemis_backend.domain.oportunidades import Item, LinkHttps

LIMITE = 100
MAX_PAGINAS = 100


class Categorias(BaseModel):
    location: str | None = None
    allLocations: list[str] = Field(default_factory=list)


class VagaLever(BaseModel):
    id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    hostedUrl: LinkHttps
    categories: Categorias
    descriptionPlain: str
    country: str | None = None
    workplaceType: str | None = None
    createdAt: int | None = Field(default=None, gt=0)


VAGAS = TypeAdapter(list[VagaLever])


def interpretar_paginas(
    paginas: list[list[dict]], limite: int = LIMITE, teto: int | None = None
) -> tuple[list[dict], bool]:
    vagas = []
    ids = set()
    for indice, pagina in enumerate(paginas):
        if not isinstance(pagina, list) or len(pagina) > limite:
            raise ValueError("Página Lever inválida")
        for vaga in pagina:
            if not isinstance(vaga, dict) or not isinstance(vaga.get("id"), str):
                raise ValueError("Identificador Lever inválido")
            if vaga["id"] in ids:
                raise ValueError("Página Lever repetida ou instável")
            vagas.append(vaga)
            ids.add(vaga["id"])
        if teto is not None and len(vagas) >= teto:
            return vagas[:teto], False
        if len(pagina) < limite:
            if indice != len(paginas) - 1:
                raise ValueError("Páginas após o término da coleta")
            return vagas, teto is None
    raise ValueError("Paginação Lever incompleta")


async def coletar(cliente: httpx.AsyncClient, fonte: FonteGreenhouse) -> list[list[dict]]:
    paginas = []
    lidas = 0
    for indice in range(MAX_PAGINAS):
        resposta = await cliente.get(
            f"https://api.lever.co/v0/postings/{fonte.board}",
            params={"mode": "json", "skip": indice * LIMITE, "limit": LIMITE},
        )
        resposta.raise_for_status()
        pagina = resposta.json()
        if not isinstance(pagina, list) or len(pagina) > LIMITE:
            raise ValueError("Página Lever inválida")
        paginas.append(pagina)
        lidas += len(pagina)
        if len(pagina) < LIMITE or (fonte.teto is not None and lidas >= fonte.teto):
            return paginas
    raise ValueError("Paginação Lever excedeu o limite de segurança")


def interpretar_lever(
    fonte: FonteGreenhouse, paginas: list[list[dict]]
) -> tuple[list[Item], int, bool]:
    registros, completa = interpretar_paginas(paginas, teto=fonte.teto)
    vagas = VAGAS.validate_python(registros)
    convertidas = []
    for indice, vaga in enumerate(vagas, 1):
        locais = list(vaga.categories.allLocations)
        if vaga.categories.location:
            locais.append(vaga.categories.location)
        if vaga.country and vaga.country.upper() == "BR":
            locais.append("Brasil")
        convertidas.append(
            {
                "id": indice,
                "title": vaga.text,
                "absolute_url": vaga.hostedUrl,
                "location": {"name": "; ".join([*locais, vaga.workplaceType or ""])},
                "content": vaga.descriptionPlain,
                "first_published": (
                    datetime.fromtimestamp(vaga.createdAt / 1000, tz=UTC).date()
                    if vaga.createdAt
                    else None
                ),
            }
        )
    itens, _, _ = interpretar(fonte, {"jobs": convertidas, "meta": {"total": len(vagas)}})
    return (
        [
            item.model_copy(update={"id_externo": vagas[int(item.id_externo) - 1].id})
            for item in itens
        ],
        len(vagas),
        completa,
    )
