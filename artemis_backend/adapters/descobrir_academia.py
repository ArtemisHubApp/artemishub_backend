"""Descobre candidatos para curadoria, sem publicar na API."""

import re
from datetime import date
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

import httpx

from artemis_backend.domain.oportunidades import Item, identidade_url

GSOC = "https://developers.google.com/open-source/gsoc/timeline"
ZOONIVERSE = "https://www.zooniverse.org/projects?status=live"


class CatalogoHtml(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []
        self.edicoes: list[str] = []
        self.eventos: list[tuple[str, str]] = []
        self._celula = 0
        self._evento = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        dados = dict(attrs)
        if tag == "tr":
            self._celula, self._evento = 0, ""
        elif tag == "td":
            self._celula += 1
        elif tag == "a" and (link := dados.get("href")):
            self.links.append(link)
            if self._celula == 1 and not self._evento:
                self._evento = link
        elif tag == "time" and self._celula == 3 and self._evento:
            if inicio := dados.get("datetime"):
                self.eventos.append((self._evento, inicio))
        elif tag == "h2" and re.fullmatch(r"20[0-9]{2}_timeline", dados.get("id") or ""):
            self.edicoes.append(dados["id"] or "")

    def handle_endtag(self, tag: str) -> None:
        if tag == "tr":
            self._celula, self._evento = 0, ""


def chave(url: str) -> str:
    return identidade_url(url).rstrip("/")


def candidatos(tipo: str, url: str, html: str, hoje: date) -> list[str]:
    pagina = CatalogoHtml()
    pagina.feed(html)
    if tipo == "programa":
        return [f"{url}#{edicao}" for edicao in pagina.edicoes if int(edicao[:4]) >= hoje.year]
    if tipo == "projeto":
        return [
            urljoin(url, link)
            for link in pagina.links
            if re.fullmatch(r"/projects/[a-z0-9-]+/[a-z0-9-]+/?", link)
        ]
    return [
        urljoin(url, link)
        for link, inicio in pagina.eventos
        if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", inicio) and inicio >= hoje.isoformat()
    ]


async def descobrir(cliente: httpx.AsyncClient, curadoria: list[Item], hoje: date) -> dict:
    edicoes_fosdem = [
        int(edicao[1])
        for item in curadoria
        if (edicao := re.fullmatch(r"fosdem-(20[0-9]{2})", item.id_externo))
    ]
    ano = max([hoje.year, *edicoes_fosdem])
    fontes = (
        ("programa", GSOC),
        ("projeto", ZOONIVERSE),
        ("evento", f"https://fosdem.org/{ano}/fringe/"),
    )
    conhecidas = {
        (item.tipo, item.url if item.url.startswith(GSOC + "#") else chave(item.url))
        for item in curadoria
    }
    relatorio = {}
    for tipo, url in fontes:
        try:
            resposta = await cliente.get(url, timeout=10)
            resposta.raise_for_status()
            novas = {}
            for link in candidatos(tipo, url, resposta.text, hoje):
                if urlsplit(link).scheme != "https":
                    continue
                try:
                    identidade = link if tipo == "programa" else chave(link)
                except ValueError:
                    continue
                if (tipo, identidade) not in conhecidas:
                    novas.setdefault(identidade, link)
            relatorio[tipo] = {"estado": "ok", "novas_para_revisao": list(novas.values())[:30]}
        except (httpx.HTTPError, ValueError) as erro:
            relatorio[tipo] = {"estado": "falha", "erro": type(erro).__name__}
    return relatorio
