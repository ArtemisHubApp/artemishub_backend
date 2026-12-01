from pydantic import BaseModel, Field, StrictStr

from artemis_backend.adapters.esquemas_conversas import DataUtc
from artemis_backend.domain.curriculo import (
    MODELO_MAXIMO,
    RETIRAR_MAXIMO,
    TEXTO_MAXIMO,
    Categoria,
    Curriculo,
    LeituraDeCurriculo,
    Origem,
)


class TrechoSaida(BaseModel):
    categoria: Categoria
    texto: str


class LeituraSaida(BaseModel):
    texto: str
    origem: Origem
    modelo: str
    trechos: list[TrechoSaida]

    @classmethod
    def de(cls, leitura: LeituraDeCurriculo) -> "LeituraSaida":
        trechos = [TrechoSaida(categoria=t.categoria, texto=t.texto) for t in leitura.trechos]
        return cls(
            texto=leitura.texto, origem=leitura.origem, modelo=leitura.modelo, trechos=trechos
        )


class PedidoCurriculo(BaseModel):
    texto: StrictStr = Field(max_length=TEXTO_MAXIMO)
    origem: Origem
    modelo: StrictStr = Field(max_length=MODELO_MAXIMO, pattern=r"^[^\x00]*$")
    retirar: list[StrictStr] = Field(max_length=RETIRAR_MAXIMO)


class CurriculoSaida(BaseModel):
    texto: str
    origem: Origem
    modelo: str
    atualizado_em: DataUtc

    @classmethod
    def de(cls, curriculo: Curriculo) -> "CurriculoSaida":
        return cls(
            texto=curriculo.texto,
            origem=curriculo.origem,
            modelo=curriculo.modelo,
            atualizado_em=curriculo.atualizado_em,
        )
