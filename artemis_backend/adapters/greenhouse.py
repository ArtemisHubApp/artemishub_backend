import re
import unicodedata
from datetime import date, datetime
from html import unescape
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from artemis_backend.domain.oportunidades import Item, LinkHttps

CIDADES = {
    "sao paulo": ("São Paulo", "SP"),
    "rio de janeiro": ("Rio de Janeiro", "RJ"),
    "belo horizonte": ("Belo Horizonte", "MG"),
    "curitiba": ("Curitiba", "PR"),
    "florianopolis": ("Florianópolis", "SC"),
    "recife": ("Recife", "PE"),
    "porto alegre": ("Porto Alegre", "RS"),
    "brasilia": ("Brasília", "DF"),
    "campinas": ("Campinas", "SP"),
    "sao jose dos campos": ("São José dos Campos", "SP"),
    "fortaleza": ("Fortaleza", "CE"),
    "salvador": ("Salvador", "BA"),
    "manaus": ("Manaus", "AM"),
    "goiania": ("Goiânia", "GO"),
    "vitoria": ("Vitória", "ES"),
    "joinville": ("Joinville", "SC"),
    "blumenau": ("Blumenau", "SC"),
    "ribeirao preto": ("Ribeirão Preto", "SP"),
    "sorocaba": ("Sorocaba", "SP"),
    "santos": ("Santos", "SP"),
    "barueri": ("Barueri", "SP"),
    "osasco": ("Osasco", "SP"),
    "nova lima": ("Nova Lima", "MG"),
    "uberlandia": ("Uberlândia", "MG"),
    "londrina": ("Londrina", "PR"),
    "maringa": ("Maringá", "PR"),
    "natal": ("Natal", "RN"),
    "joao pessoa": ("João Pessoa", "PB"),
    "maceio": ("Maceió", "AL"),
    "aracaju": ("Aracaju", "SE"),
    "teresina": ("Teresina", "PI"),
    "sao luis": ("São Luís", "MA"),
    "belem": ("Belém", "PA"),
    "cuiaba": ("Cuiabá", "MT"),
    "campo grande": ("Campo Grande", "MS"),
    "americana": ("Americana", "SP"),
    "bauru": ("Bauru", "SP"),
    "aracatuba": ("Araçatuba", "SP"),
    "valinhos": ("Valinhos", "SP"),
    "itaguai": ("Itaguaí", "RJ"),
    "balneario camboriu": ("Balneário Camboriú", "SC"),
}
ESTADOS_BR = {
    "acre": "AC",
    "alagoas": "AL",
    "amapa": "AP",
    "amazonas": "AM",
    "bahia": "BA",
    "ceara": "CE",
    "distrito federal": "DF",
    "espirito santo": "ES",
    "goias": "GO",
    "maranhao": "MA",
    "mato grosso": "MT",
    "mato grosso do sul": "MS",
    "minas gerais": "MG",
    "para": "PA",
    "paraiba": "PB",
    "parana": "PR",
    "pernambuco": "PE",
    "piaui": "PI",
    "rio de janeiro": "RJ",
    "rio grande do norte": "RN",
    "rio grande do sul": "RS",
    "rondonia": "RO",
    "roraima": "RR",
    "santa catarina": "SC",
    "sao paulo": "SP",
    "sergipe": "SE",
    "tocantins": "TO",
}
_SIGLAS_UF = set(ESTADOS_BR.values())
_LOCAIS_BRASIL_PADRAO = list(dict.fromkeys(["brasil", "brazil", *CIDADES, *ESTADOS_BR]))
_CARGOS_STEM_PADRAO = [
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
    "cientista de dados",
    "analista de dados",
    "data analyst",
    "data engineer",
    "engenheiro de dados",
    "engenheira de dados",
    "engenharia de dados",
    "analytics engineer",
    "data architect",
    "arquiteto de dados",
    "arquiteta de dados",
    "software architect",
    "arquiteto de software",
    "arquiteta de software",
    "solution architect",
    "solutions architect",
    "arquiteto de solucoes",
    "arquiteta de solucoes",
    "system architect",
    "tech lead",
    "engineering manager",
    "gerente de engenharia",
    "coordenador de tecnologia",
    "coordenadora de tecnologia",
    "technology coordinator",
    "technology manager",
    "machine learning",
    "mlops",
    "devops",
    "devsecops",
    "sre",
    "site reliability",
    "backend",
    "back-end",
    "frontend",
    "front-end",
    "full stack",
    "fullstack",
    "full-stack",
    "mobile",
    "android",
    "ios",
    "qa",
    "quality assurance",
    "cloud",
    "infrastructure",
    "infraestrutura",
    "database",
    "dba",
    "banco de dados",
    "cybersecurity",
    "ciberseguranca",
    "seguranca da informacao",
    "security engineer",
    "security analyst",
    "analista de seguranca",
    "infosec",
    "appsec",
    "artificial intelligence",
    "inteligencia artificial",
    "ai engineer",
    "ai builder",
    "llm",
    "nlp",
    "computer vision",
    "visao computacional",
    "estatistica",
    "bioinformatics",
    "bioinformatica",
    "business intelligence",
    "analista de bi",
    "data intern",
    "estagio em dados",
    "estagio em tecnologia",
    "estagio em engenharia",
    "programador",
    "programadora",
    "desenvolvimento de software",
    "pesquisador",
    "pesquisadora",
    "quantitative",
    "sistemas",
    "analista de sistemas",
    "systems analyst",
    "network engineer",
    "engenheiro de redes",
    "engenheira de redes",
]


def normalizar(texto: str) -> str:
    texto = re.sub(r"<[^>]*>", " ", unescape(texto))
    return " ".join(
        unicodedata.normalize("NFKD", texto.casefold()).encode("ascii", "ignore").decode().split()
    )


class FonteGreenhouse(BaseModel):
    chave: str = Field(pattern=r"^[a-z0-9_-]+$")
    board: str | None = Field(default=None, pattern=r"^[a-zA-Z0-9_-]+$")
    repositorio: str | None = Field(default=None, pattern=r"^[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+$")
    organizacao: str = Field(min_length=1)
    adaptador: Literal["greenhouse", "lever", "github_issues"] = "greenhouse"
    teto: int | None = Field(default=None, ge=1)
    expiracao_dias: int | None = Field(default=None, ge=1)
    publicada: bool = False
    locais_brasil: list[str] = Field(default_factory=lambda: list(_LOCAIS_BRASIL_PADRAO))
    cargos_stem: list[str] = Field(default_factory=lambda: list(_CARGOS_STEM_PADRAO))

    @model_validator(mode="after")
    def validar_canal(self) -> "FonteGreenhouse":
        if self.adaptador in {"greenhouse", "lever"} and not self.board:
            raise ValueError("Fonte Greenhouse ou Lever exige board")
        if self.adaptador == "github_issues" and not self.repositorio:
            raise ValueError("Fonte GitHub Issues exige repositorio")
        if (self.teto is not None or self.adaptador == "github_issues") and (
            self.expiracao_dias is None
        ):
            raise ValueError("Feed limitado exige expiracao_dias")
        return self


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
    "estagio": ["estagio", "estagiario", "estagiaria", "intern", "internship"],
    "junior": ["junior", "jr", "entry-level", "entry level"],
    "pleno": ["pleno", "plena", "mid-level", "mid level"],
    "senior": ["senior", "sr", "staff", "principal"],
}
_IGNORAR_PREFIXOS = {
    "brazil",
    "brasil",
    "remote",
    "remoto",
    "hybrid",
    "hibrido",
    "onsite",
    "on-site",
    "presencial",
}


def extrair_cidade_uf(
    local_bruto: str, locais_brasil: list[str] | None = None
) -> tuple[str | None, str | None]:
    partes = [
        p.strip() for p in re.split(r"[;]|\bor\b", local_bruto, flags=re.IGNORECASE) if p.strip()
    ]
    cidades_encontradas: set[tuple[str, str]] = set()
    ufs_encontradas: set[str] = set()
    permitidos = locais_brasil or _LOCAIS_BRASIL_PADRAO
    for parte in partes:
        norm_parte = normalizar(parte)
        if not norm_parte or not term_match(norm_parte, permitidos):
            continue
        segmentos = [s.strip() for s in re.split(r"[,/|().-]", norm_parte) if s.strip()]
        primeiro_local = next((s for s in segmentos if s not in _IGNORAR_PREFIXOS), None)
        cidade_parte = None
        uf_parte = None
        for seg in segmentos:
            if seg in CIDADES:
                if seg in {"sao paulo", "rio de janeiro"} and primeiro_local not in {None, seg}:
                    uf_parte = CIDADES[seg][1]
                else:
                    cidade_parte = CIDADES[seg]
                    uf_parte = cidade_parte[1]
                    break
        if uf_parte is None:
            for nome_estado, sigla in ESTADOS_BR.items():
                if term_match(norm_parte, [nome_estado]):
                    uf_parte = sigla
                    break
        if uf_parte is None and (match := re.search(r"(?:^|[,/|-])\s*([A-Z]{2})\b", parte)):
            if match.group(1) in _SIGLAS_UF:
                uf_parte = match.group(1)
        if cidade_parte is not None:
            cidades_encontradas.add(cidade_parte)
        if uf_parte is not None:
            ufs_encontradas.add(uf_parte)
    if len(ufs_encontradas) != 1:
        return None, None
    uf_unica = next(iter(ufs_encontradas))
    if len(cidades_encontradas) == 1:
        cidade, uf_cidade = next(iter(cidades_encontradas))
        if uf_cidade == uf_unica:
            return cidade, uf_unica
    return None, uf_unica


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
        cidade, uf = extrair_cidade_uf(vaga.location.name, fonte.locais_brasil)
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
