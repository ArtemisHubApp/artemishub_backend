from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictStr, field_validator

from artemis_backend.adapters.esquemas_conversas import DataUtc
from artemis_backend.domain import perfil as p
from artemis_backend.domain.perfil import Perfil

Situacao = Literal[p.SITUACOES]
Formacao = Literal[p.FORMACOES]
Area = Literal[p.AREAS]
Experiencia = Literal[p.EXPERIENCIAS]
Uf = Literal[p.UFS]
Alvo = Literal[p.ALVOS]
EstadoDoOnboarding = Literal[p.ESTADOS_DO_ONBOARDING]


def _sem_repetir(valores: list[str]) -> list[str]:
    if len(set(valores)) != len(valores):
        raise ValueError("sem repetir opções")
    return valores


class PedidoPerfil(BaseModel):
    """O perfil inteiro; campo ausente vira vazio. `onboarding` nulo mantém o guardado."""

    model_config = ConfigDict(extra="forbid")

    situacao: list[Situacao] = Field(default_factory=list, max_length=len(p.SITUACOES))
    formacao: Formacao | None = None
    areas: list[Area] = Field(default_factory=list, max_length=p.MAXIMO_DE_AREAS)
    cargo: StrictStr | None = Field(default=None, max_length=1000)
    experiencia: Experiencia | None = None
    uf: Uf | None = None
    alvo: Alvo | None = None
    onboarding: EstadoDoOnboarding | None = None

    _sem_repeticao = field_validator("situacao", "areas")(_sem_repetir)

    @field_validator("cargo")
    @classmethod
    def _cargo(cls, valor: str | None) -> str | None:
        return p.normalizar_cargo(valor)

    def para_dominio(self) -> Perfil:
        return Perfil(
            tuple(self.situacao),
            self.formacao,
            tuple(self.areas),
            self.cargo,
            self.experiencia,
            self.uf,
            self.alvo,
            self.onboarding,
        )


class PerfilSaida(BaseModel):
    situacao: list[Situacao]
    formacao: Formacao | None
    areas: list[Area]
    cargo: str | None
    experiencia: Experiencia | None
    uf: Uf | None
    alvo: Alvo | None
    onboarding: EstadoDoOnboarding | None
    atualizado_em: DataUtc | None

    @classmethod
    def de(cls, perfil: Perfil) -> "PerfilSaida":
        return cls(
            situacao=list(perfil.situacao),
            formacao=perfil.formacao,
            areas=list(perfil.areas),
            cargo=perfil.cargo,
            experiencia=perfil.experiencia,
            uf=perfil.uf,
            alvo=perfil.alvo,
            onboarding=perfil.onboarding,
            atualizado_em=perfil.atualizado_em,
        )
