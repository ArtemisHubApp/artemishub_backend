import re
import unicodedata
from datetime import date, datetime
from html import unescape
from typing import Literal

from pydantic import BaseModel, Field

from artemis_backend.domain.oportunidades import Item, LinkHttps


def normalizar(texto: str) -> str:
    texto = re.sub(r"<[^>]*>", " ", unescape(texto))
    return " ".join(
        unicodedata.normalize("NFKD", texto.casefold()).encode("ascii", "ignore").decode().split()
    )


class FonteGreenhouse(BaseModel):
    chave: str = Field(pattern=r"^[a-z0-9_-]+$")
    board: str = Field(pattern=r"^[a-zA-Z0-9_-]+$")
    organizacao: str = Field(min_length=1)
    adaptador: Literal["greenhouse", "lever"] = "greenhouse"
    teto: int | None = Field(default=None, ge=1)
    publicada: bool = False
    locais_brasil: list[str] = Field(
        default_factory=lambda: [
            "brasil",
            "brazil",
            "sao paulo",
            "rio de janeiro",
            "belo horizonte",
            "curitiba",
            "florianopolis",
            "recife",
            "porto alegre",
            "brasilia",
        ]
    )
    cargos_stem: list[str] = Field(
        default_factory=lambda: [
            "software",
            "engenharia",
            "engenheira",
            "engenheiro",
            "engineer",
            "developer",
            "desenvolvedor",
            "desenvolvedora",
            "data scientist",
            "ciencia de dados",
            "analista de dados",
            "data analyst",
            "machine learning",
            "devops",
            "cybersecurity",
            "seguranca da informacao",
            "estatistica",
            "bioinformatics",
        ]
    )


class Local(BaseModel):
    name: str


class VagaGreenhouse(BaseModel):
    id: int = Field(strict=True, gt=0)
    title: str = Field(min_length=1)
    absolute_url: LinkHttps
    location: Local
    content: str | None = None
    first_published: date | datetime | None = None
    application_deadline: date | datetime | None = None
    internal_job_id: int | None = 0
    status: Literal["open", "closed"] = "open"


class Meta(BaseModel):
    total: int = Field(strict=True, ge=0)


class Quadro(BaseModel):
    jobs: list[VagaGreenhouse]
    meta: Meta


def term_match(valor: str, termos: list[str]) -> bool:
    return any(
        re.search(r"(?<!\w)" + re.escape(normalizar(t)) + r"(?!\w)", valor)
        for t in termos
        if normalizar(t)
    )


EVIDENCIA = re.compile(
    r"(?:^|[.!?;(]\s*)\b(?:vaga|posicao|oportunidade) (?:afirmativa |exclusiva )?"
    r"(?:exclusiv[ao] |destinad[ao] )?para mulheres\b(?!\s*(?:e|ou|/|,)\s*homens)"
    r"|(?:^|[.!?;(]\s*)\b(?:role|position|opening) (?:reserved|exclusively) for women\b"
)
MODELOS = {
    "remoto": ["remoto", "remote"],
    "hibrido": ["hibrido", "hybrid"],
    "presencial": ["presencial", "on-site", "onsite"],
}
NIVEIS = {
    "estagio": ["estagio", "intern"],
    "junior": ["junior", "jr"],
    "pleno": ["pleno", "mid-level"],
    "senior": ["senior", "sr"],
}
CIDADES = {
    "sao paulo": ("São Paulo", "SP"),
    "rio de janeiro": ("Rio de Janeiro", "RJ"),
    "belo horizonte": ("Belo Horizonte", "MG"),
    "curitiba": ("Curitiba", "PR"),
    "florianopolis": ("Florianópolis", "SC"),
    "recife": ("Recife", "PE"),
    "porto alegre": ("Porto Alegre", "RS"),
    "brasilia": ("Brasília", "DF"),
}


def data_da_fonte(valor: date | datetime | None) -> date | None:
    return valor.date() if isinstance(valor, datetime) else valor


def interpretar(fonte: FonteGreenhouse, payload: object) -> tuple[list[Item], set[str], set[str]]:
    quadro = Quadro.model_validate(payload)
    observados = {str(vaga.id) for vaga in quadro.jobs}
    if quadro.meta.total != len(quadro.jobs) or len(observados) != quadro.meta.total:
        raise ValueError("Snapshot incompleto ou com IDs repetidos")
    itens = []
    encerrados = set()
    for vaga in quadro.jobs:
        if vaga.status == "closed":
            encerrados.add(str(vaga.id))
            continue
        local, cargo = normalizar(vaga.location.name), normalizar(vaga.title)
        if (
            vaga.internal_job_id is None
            or not term_match(local, fonte.locais_brasil)
            or not term_match(cargo, fonte.cargos_stem)
        ):
            continue
        cidades = [par for nome, par in CIDADES.items() if term_match(local, [nome])]
        cidade, uf = cidades[0] if len(cidades) == 1 else (None, None)
        modelos = [chave for chave, termos in MODELOS.items() if term_match(local, termos)]
        niveis = [chave for chave, termos in NIVEIS.items() if term_match(cargo, termos)]
        itens.append(
            Item(
                id_externo=str(vaga.id),
                tipo="vaga",
                titulo=vaga.title,
                organizacao=fonte.organizacao,
                url=vaga.absolute_url,
                cidade=cidade,
                uf=uf,
                modelo=modelos[0] if len(modelos) == 1 else None,
                nivel=niveis[0] if len(niveis) == 1 else None,
                publicada_em=data_da_fonte(vaga.first_published),
                inscricoes_ate=data_da_fonte(vaga.application_deadline),
                afirmativa=bool(
                    EVIDENCIA.search(cargo) or EVIDENCIA.search(normalizar(vaga.content or ""))
                ),
            )
        )
    return itens, encerrados, observados
