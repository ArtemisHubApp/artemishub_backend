from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictStr

from artemis_backend.adapters.esquemas_conversas import DataUtc
from artemis_backend.domain import rede
from artemis_backend.domain.rede import Comentario, Publicacao

Tema = Literal[rede.TEMAS]


class AutoraSaida(BaseModel):
    """Só o apelido (o nome da conta) e a área do perfil: nunca e-mail, cargo nem UF."""

    apelido: str
    area: str | None


class ImagemSaida(BaseModel):
    url: str
    descricao: str | None


class PublicacaoSaida(BaseModel):
    id: str
    autora: AutoraSaida
    tema: Tema
    texto: str = Field(description="Texto puro: quem mostra escapa o HTML.")
    imagem: ImagemSaida | None
    criada_em: DataUtc
    curtidas: int
    curtida: bool
    salva: bool
    comentarios: int
    minha: bool

    @classmethod
    def de(cls, p: Publicacao) -> "PublicacaoSaida":
        imagem = (
            ImagemSaida(url=f"/v1/rede/imagens/{p.id}", descricao=p.descricao_da_imagem)
            if p.tem_imagem
            else None
        )
        return cls(
            id=str(p.id),
            autora=AutoraSaida(apelido=p.autora.apelido, area=p.autora.area),
            tema=p.tema,
            texto=p.texto,
            imagem=imagem,
            criada_em=p.criada_em,
            curtidas=p.curtidas,
            curtida=p.curtida,
            salva=p.salva,
            comentarios=p.comentarios,
            minha=p.minha,
        )


class PaginaDePublicacoesSaida(BaseModel):
    publicacoes: list[PublicacaoSaida]
    proximo: str | None


class CurtidaSaida(BaseModel):
    curtidas: int
    curtida: bool


class SalvaSaida(BaseModel):
    salva: bool


class PedidoComentario(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # O limite real (500, depois de juntar os espaços) é do domínio; este só barra o absurdo.
    texto: StrictStr = Field(max_length=rede.TAMANHO_DO_COMENTARIO * 4)


class ComentarioSaida(BaseModel):
    id: str
    autora: AutoraSaida
    texto: str
    criado_em: DataUtc
    meu: bool

    @classmethod
    def de(cls, c: Comentario) -> "ComentarioSaida":
        return cls(
            id=str(c.id),
            autora=AutoraSaida(apelido=c.autora.apelido, area=c.autora.area),
            texto=c.texto,
            criado_em=c.criado_em,
            meu=c.meu,
        )


class ComentariosSaida(BaseModel):
    comentarios: list[ComentarioSaida]
