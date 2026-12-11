"""Catálogos públicos de cursos gratuitos da Academia."""

import re
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urlunsplit

import httpx
from pydantic import BaseModel, TypeAdapter

from artemis_backend.domain.oportunidades import Item

MICROSOFT = "https://learn.microsoft.com/api/catalog/?locale=pt-br&type=learningPaths"
CURSO_EM_VIDEO = "https://www.cursoemvideo.com/cursos/"


class Trilha(BaseModel):
    uid: str
    title: str
    url: str
    locale: str


TRILHAS = TypeAdapter(list[Trilha])


def item(identificador: str, titulo: str, url: str, organizacao: str) -> Item:
    return Item(
        id_externo=identificador,
        titulo=titulo.strip(),
        url=url,
        organizacao=organizacao,
        tipo="curso",
        formato="online",
        gratuito=True,
    )


async def microsoft_learn(cliente: httpx.AsyncClient) -> list[Item]:
    resposta = await cliente.get(MICROSOFT)
    resposta.raise_for_status()
    trilhas = TRILHAS.validate_python(resposta.json()["learningPaths"])
    cursos = {}
    for trilha in trilhas:
        url = urlsplit(trilha.url)
        if (
            trilha.locale != "pt-br"
            or url.netloc != "learn.microsoft.com"
            or not re.fullmatch(r"/pt-br/training/paths/[a-zA-Z0-9-]+/?", url.path)
        ):
            continue
        link = urlunsplit(("https", url.netloc, url.path.rstrip("/") + "/", "", ""))
        cursos[trilha.uid] = item(trilha.uid, trilha.title, link, "Microsoft Learn")
    return list(cursos.values())


class LinksDeCursos(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.cursos: dict[str, Item] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        campos = dict(attrs)
        if tag != "a" or campos.get("rel") != "bookmark" or not campos.get("title"):
            return
        url = urlsplit(urljoin(CURSO_EM_VIDEO, campos.get("href") or ""))
        if url.netloc != "www.cursoemvideo.com" or not url.path.startswith("/curso/"):
            return
        slug = url.path.removeprefix("/curso/").strip("/")
        if not slug or "/" in slug or "[vip]" in (campos.get("title") or "").casefold():
            return
        link = urlunsplit(("https", url.netloc, f"/curso/{slug}/", "", ""))
        self.cursos[slug] = item(slug, campos["title"] or "", link, "Curso em Vídeo")


async def curso_em_video(cliente: httpx.AsyncClient) -> list[Item]:
    resposta = await cliente.get(CURSO_EM_VIDEO)
    resposta.raise_for_status()
    parser = LinksDeCursos()
    parser.feed(resposta.text)
    return list(parser.cursos.values())


FONTES = (
    ("academia-microsoft-learn", "Microsoft Learn", microsoft_learn),
    ("academia-curso-em-video", "Curso em Vídeo", curso_em_video),
)
