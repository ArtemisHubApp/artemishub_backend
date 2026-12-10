"""GitHub Issues REST API para comunidades brasileiras de vagas STEM."""

import os
import re
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel, Field, TypeAdapter

from artemis_backend.adapters.greenhouse import (
    EVIDENCIA,
    MODELOS,
    NIVEIS,
    FonteGreenhouse,
    extrair_cidade_uf,
    normalizar,
    term_match,
)
from artemis_backend.domain.oportunidades import Item, validar_https

LIMITE = 100
MAX_PAGINAS = 20

_URL_RE = re.compile(r"https://[^\s)\]>\"'`<]+")
_ATS_DOMINIOS = (
    "greenhouse.io",
    "lever.co",
    "gupy.io",
    "ashbyhq.com",
    "workable.com",
    "smartrecruiters.com",
    "breezy.hr",
    "inhire.app",
    "recruitee.com",
    "bamboohr.com",
    "workdayjobs.com",
)
_CAMINHOS_VAGA = ("/vaga", "/vagas", "/job", "/jobs", "/career", "/careers", "/carreira")
_DOMINIOS_IGNORADOS = ("github.com", "githubusercontent.com", "shields.io", "badge.fury.io")
_EXTENSOES_IMAGEM = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp")
_LOCAIS_ESTRANGEIROS = (
    "mexico",
    "ciudad de mexico",
    "cidade do mexico",
    "colombia",
    "bogota",
    "argentina",
    "buenos aires",
    "chile",
    "santiago",
    "peru",
    "lima",
    "uruguai",
    "uruguay",
    "estados unidos",
    "united states",
    "usa",
    "canada",
    "portugal",
    "lisboa",
    "porto",
    "espanha",
    "spain",
    "madrid",
    "alemanha",
    "germany",
    "reino unido",
    "united kingdom",
)
_RUIDO_ORGANIZACAO = {
    "remoto",
    "remote",
    "hibrido",
    "hybrid",
    "presencial",
    "clt",
    "pj",
    "junior",
    "pleno",
    "senior",
    "estagio",
}
_PREFIXO_LOCAL_RE = re.compile(r"^\s*\[([^\]]+)\]\s*")
_ORG_SUFIXO_RE = re.compile(
    r"(?:\s+(?:na|no|at|em)\s+|(?:\s+@\s*|\s+@)|(?:\s+-\s+))([A-Za-zÀ-ÿ0-9&._ /()+-]{2,80})$"
)
_ORG_COLCHETE_RE = re.compile(r"\[([A-Za-zÀ-ÿ0-9&._ -]{2,60})\]\s*$")


class Etiqueta(BaseModel):
    name: str


class IssueGitHub(BaseModel):
    number: int = Field(strict=True, gt=0)
    state: str
    title: str = Field(min_length=1)
    body: str | None = ""
    created_at: datetime
    labels: list[Etiqueta] = Field(default_factory=list)
    pull_request: dict | None = None


ISSUES = TypeAdapter(list[IssueGitHub])


def extrair_url_candidatura(texto: str) -> str | None:
    candidatas: list[tuple[int, str]] = []
    for bruto in _URL_RE.findall(texto or ""):
        url = bruto.rstrip(".,;:!?\"'")
        try:
            validar_https(url)
        except ValueError:
            continue
        partes = urlsplit(url)
        host = (partes.hostname or "").lower()
        caminho = partes.path.lower()
        if any(host == d or host.endswith("." + d) for d in _DOMINIOS_IGNORADOS):
            continue
        if caminho.endswith(_EXTENSOES_IMAGEM):
            continue
        if any(host == d or host.endswith("." + d) for d in _ATS_DOMINIOS):
            candidatas.append((0, url))
        elif any(seg in caminho for seg in _CAMINHOS_VAGA) or host.startswith(
            ("vagas.", "jobs.", "careers.", "carreiras.")
        ):
            candidatas.append((1, url))
        else:
            candidatas.append((2, url))
    if not candidatas:
        return None
    candidatas.sort(key=lambda item: item[0])
    return candidatas[0][1]


def extrair_organizacao(titulo: str) -> str | None:
    sem_prefixo = _PREFIXO_LOCAL_RE.sub("", titulo).strip()
    if match := _ORG_COLCHETE_RE.search(sem_prefixo):
        candidato = match.group(1).strip(" -|.")
        if candidato and normalizar(candidato) not in _RUIDO_ORGANIZACAO:
            return candidato
    if match := _ORG_SUFIXO_RE.search(sem_prefixo):
        candidato = match.group(1).strip(" -|.")
        if candidato and normalizar(candidato) not in _RUIDO_ORGANIZACAO:
            return candidato
    return None


def interpretar_paginas(
    paginas: list[list[dict]], limite: int = LIMITE, teto: int | None = None
) -> tuple[list[dict], bool]:
    registros = []
    numeros = set()
    for indice, pagina in enumerate(paginas):
        if not isinstance(pagina, list) or len(pagina) > limite:
            raise ValueError("Página GitHub Issues inválida")
        for issue in pagina:
            if not isinstance(issue, dict) or not isinstance(issue.get("number"), int):
                raise ValueError("Identificador GitHub Issue inválido")
            if issue["number"] in numeros:
                raise ValueError("Página GitHub Issues repetida ou instável")
            registros.append(issue)
            numeros.add(issue["number"])
        if teto is not None and len(registros) >= teto:
            return registros[:teto], False
        if len(pagina) < limite:
            if indice != len(paginas) - 1:
                raise ValueError("Páginas após o término da coleta")
            return registros, teto is None
    raise ValueError("Paginação GitHub Issues incompleta")


async def coletar(cliente: httpx.AsyncClient, fonte: FonteGreenhouse) -> list[list[dict]]:
    cabecalhos = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "ArtemisHub-Oportunidades/1.0",
    }
    if token := os.getenv("GITHUB_TOKEN"):
        cabecalhos["Authorization"] = f"Bearer {token}"
    paginas = []
    lidas = 0
    for pagina_num in range(1, MAX_PAGINAS + 1):
        resposta = await cliente.get(
            f"https://api.github.com/repos/{fonte.repositorio}/issues",
            params={"state": "open", "per_page": LIMITE, "page": pagina_num},
            headers=cabecalhos,
        )
        resposta.raise_for_status()
        pagina = resposta.json()
        if not isinstance(pagina, list) or len(pagina) > LIMITE:
            raise ValueError("Página GitHub Issues inválida")
        paginas.append(pagina)
        lidas += len(pagina)
        if len(pagina) < LIMITE or (fonte.teto is not None and lidas >= fonte.teto):
            return paginas
    raise ValueError("Paginação GitHub Issues excedeu o limite de segurança")


def interpretar_github(
    fonte: FonteGreenhouse,
    paginas: list[list[dict]],
    *,
    observada_em: datetime | None = None,
) -> tuple[list[Item], int, bool]:
    registros, _ = interpretar_paginas(paginas, teto=fonte.teto)
    issues = ISSUES.validate_python(registros)
    referencia = observada_em or datetime.now(UTC)
    itens: list[Item] = []
    for issue in issues:
        if issue.pull_request is not None or issue.state != "open":
            continue
        etiquetas = [e.name for e in issue.labels]
        if any(normalizar(nome) == "stale" for nome in etiquetas):
            continue
        if fonte.expiracao_dias is not None and issue.created_at < referencia - timedelta(
            days=fonte.expiracao_dias
        ):
            continue
        prefixo_match = _PREFIXO_LOCAL_RE.match(issue.title)
        prefixo_local = prefixo_match.group(1) if prefixo_match else ""
        prefixo_norm = normalizar(prefixo_local)
        if prefixo_norm and term_match(prefixo_norm, list(_LOCAIS_ESTRANGEIROS)):
            if not term_match(prefixo_norm, fonte.locais_brasil):
                continue
        local_estruturado = "; ".join([prefixo_local, *etiquetas])
        local_elegibilidade = normalizar(f"{local_estruturado} {issue.body or ''}")
        cargo = normalizar(issue.title)
        if not term_match(local_elegibilidade, fonte.locais_brasil) or not term_match(
            cargo, fonte.cargos_stem
        ):
            continue
        organizacao = extrair_organizacao(issue.title)
        url = extrair_url_candidatura(issue.body or "")
        if not organizacao or not url:
            continue
        cidade, uf = extrair_cidade_uf(local_estruturado, fonte.locais_brasil)
        local_modelo = normalizar(local_estruturado)
        modelos = [chave for chave, termos in MODELOS.items() if term_match(local_modelo, termos)]
        niveis = [
            chave
            for chave, termos in NIVEIS.items()
            if term_match(f"{cargo} {local_modelo}", termos)
        ]
        itens.append(
            Item(
                id_externo=str(issue.number),
                tipo="vaga",
                titulo=issue.title,
                organizacao=organizacao,
                url=url,
                cidade=cidade,
                uf=uf,
                modelo=modelos[0] if len(modelos) == 1 else None,
                nivel=niveis[0] if len(niveis) == 1 else None,
                publicada_em=issue.created_at.date(),
                afirmativa=bool(
                    EVIDENCIA.search(cargo) or EVIDENCIA.search(normalizar(issue.body or ""))
                ),
            )
        )
    return itens, len(issues), False
