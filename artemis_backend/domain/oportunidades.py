import re
from datetime import date
from typing import Annotated, Literal
from urllib.parse import unquote, urlsplit, urlunsplit

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

Tipo = Literal["vaga", "curso", "programa", "projeto", "evento"]
Modelo = Literal["remoto", "hibrido", "presencial"]
Nivel = Literal["estagio", "junior", "pleno", "senior"]
Formato = Literal["online", "presencial", "hibrido"]

_TRACKING_PARAMS = {
    "gh_src",
    "lever-via",
    "lever-source",
    "lever-origin",
    "fbclid",
    "gclid",
    "msclkid",
    "mc_cid",
    "mc_eid",
}
_GREENHOUSE_HOSTS = {
    "boards.greenhouse.io",
    "job-boards.greenhouse.io",
    "boards.eu.greenhouse.io",
    "job-boards.eu.greenhouse.io",
}
_LEVER_HOSTS = {"jobs.lever.co", "jobs.eu.lever.co"}
_GREENHOUSE_PATH = re.compile(r"^/([a-zA-Z0-9_-]+)/jobs/([0-9]+)/?$")
_LEVER_PATH = re.compile(r"^/([a-zA-Z0-9_-]+)/([0-9a-fA-F-]+)(?:/apply)?/?$")


def validar_https(url: str) -> str:
    partes = urlsplit(url)
    if (
        partes.scheme != "https"
        or not partes.hostname
        or partes.username is not None
        or partes.password is not None
        or "\\" in url
        or any(c.isspace() or ord(c) < 32 for c in url)
    ):
        raise ValueError("URL HTTPS inválida")
    return url


LinkHttps = Annotated[str, AfterValidator(validar_https)]


class DadosOportunidade(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tipo: Tipo
    titulo: str = Field(min_length=1)
    organizacao: str = Field(min_length=1)
    uf: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    cidade: str | None = None
    modelo: Modelo | None = None
    nivel: Nivel | None = None
    formato: Formato | None = None
    afirmativa: bool = False
    gratuito: bool = False
    inscricoes_ate: date | None = None
    publicada_em: date | None = None
    data_do_evento: date | None = None
    url: LinkHttps
    cbo: str | None = Field(default=None, pattern=r"^[0-9]{6}$")


class Item(DadosOportunidade):
    id_externo: str = Field(min_length=1)


def identidade_url(url: str) -> str:
    """Remove apenas parâmetros reconhecidos de atribuição e o fragmento."""
    partes = urlsplit(validar_https(url))
    host = (partes.hostname or "").lower()
    netloc = host if partes.port in (None, 443) else f"{host}:{partes.port}"
    consultas = []
    for parametro in partes.query.split("&"):
        nome = unquote(parametro.partition("=")[0]).lower()
        if parametro and not nome.startswith("utm_") and nome not in _TRACKING_PARAMS:
            consultas.append(parametro)
    return urlunsplit(("https", netloc, partes.path, "&".join(consultas), ""))


def identidade_quadro(
    url: str,
    *,
    adaptador: str | None = None,
    board: str | None = None,
    id_externo: str | None = None,
) -> str | None:
    """Extrai identidade estável no contexto de um quadro ATS conhecido."""
    if adaptador in {"greenhouse", "lever"} and board and id_externo:
        return f"{adaptador}:{board.lower()}:{id_externo}"
    partes = urlsplit(validar_https(url))
    host = (partes.hostname or "").lower()
    if host in _GREENHOUSE_HOSTS and (match := _GREENHOUSE_PATH.fullmatch(partes.path)):
        return f"greenhouse:{match.group(1).lower()}:{match.group(2)}"
    if host in _LEVER_HOSTS and (match := _LEVER_PATH.fullmatch(partes.path)):
        return f"lever:{match.group(1).lower()}:{match.group(2)}"
    return None
