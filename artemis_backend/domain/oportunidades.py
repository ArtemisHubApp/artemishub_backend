from datetime import date
from typing import Annotated, Literal
from urllib.parse import unquote, urlsplit, urlunsplit

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

Tipo = Literal["vaga", "curso", "programa", "projeto", "evento"]
Modelo = Literal["remoto", "hibrido", "presencial"]
Nivel = Literal["estagio", "junior", "pleno", "senior"]
Formato = Literal["online", "presencial", "hibrido"]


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
    consultas = []
    for parametro in partes.query.split("&"):
        nome = unquote(parametro.partition("=")[0]).lower()
        if parametro and not nome.startswith("utm_") and nome not in {"gh_src", "lever-via"}:
            consultas.append(parametro)
    return urlunsplit(("https", partes.netloc.lower(), partes.path, "&".join(consultas), ""))
