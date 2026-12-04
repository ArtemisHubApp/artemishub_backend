"""Esquemas da faixa salarial (contratos/mercado.v1.schema.json): agents e saída para o app."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

UF = Literal[
    "AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA", "MG", "MS", "MT", "PA",
    "PB", "PE", "PI", "PR", "RJ", "RN", "RO", "RR", "RS", "SC", "SE", "SP", "TO", "BR",
]  # fmt: skip
CboFamilia = Annotated[str, Field(pattern=r"^[0-9]{4}$")]
Nome = Annotated[str, Field(min_length=1, max_length=200)]
Reais = Annotated[float, Field(ge=0, allow_inf_nan=False)]


def _sem_additional_properties(esquema: dict) -> None:
    esquema.pop("additionalProperties", None)


class _Contrato(BaseModel):
    """Recusa campo a mais dos agents; o OpenAPI do app segue o padrão da casa, sem a trava."""

    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        hide_input_in_errors=True,
        json_schema_extra=_sem_additional_properties,
    )


class Ocupacao(_Contrato):
    cbo: Annotated[str, Field(pattern=r"^[0-9]{6}$")]
    cbo_nome: Nome
    cbo_familia: CboFamilia
    cbo_familia_nome: Nome


class OcupacoesSaida(_Contrato):
    ocupacoes: Annotated[list[Ocupacao], Field(max_length=5)]


class Recorte(_Contrato):
    n: Annotated[int, Field(ge=30)]
    p25: Reais
    p50: Reais
    p75: Reais
    p50_tempo_integral: Reais | None


class PorSexo(_Contrato):
    """Recorte ausente: menos de 30 vínculos."""

    todos: Recorte | None = None
    feminino: Recorte | None = None
    masculino: Recorte | None = None


class FaixaSaida(_Contrato):
    cbo_familia: CboFamilia
    cbo_familia_nome: Nome | None
    uf_pedida: UF
    uf_usada: UF | None
    ano: int
    fonte: Nome
    suficiente: bool
    por_sexo: PorSexo
    diferenca_bruta_mediana_pct: Annotated[float, Field(allow_inf_nan=False)] | None
    avisos: Annotated[list[Annotated[str, Field(max_length=500)]], Field(max_length=10)]
