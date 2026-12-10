import uuid
from datetime import datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

_CASCATA = "CASCADE"


class Base(DeclarativeBase):
    pass


def _agora() -> Any:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


class Usuaria(Base):
    __tablename__ = "usuarias"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    nome: Mapped[str] = mapped_column(Text)
    email: Mapped[str] = mapped_column(Text, unique=True)
    senha_hash: Mapped[str] = mapped_column(Text)
    criada_em: Mapped[datetime] = _agora()
    consentiu_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Conversa(Base):
    __tablename__ = "conversas"
    __table_args__ = (
        Index("ix_conversas_usuaria_id_atualizada_em", "usuaria_id", "atualizada_em"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    usuaria_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("usuarias.id", ondelete=_CASCATA))
    titulo: Mapped[str | None] = mapped_column(Text)
    criada_em: Mapped[datetime] = _agora()
    atualizada_em: Mapped[datetime] = _agora()
    lembranca: Mapped[dict | None] = mapped_column(JSONB)
    usa_curriculo: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    # Trava de uma resposta por vez na conversa.
    respondendo_desde: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Mensagem(Base):
    __tablename__ = "mensagens"
    __table_args__ = (
        CheckConstraint("papel IN ('usuaria', 'artemis')", name="ck_mensagens_papel"),
        Index("ix_mensagens_conversa_id", "conversa_id"),
        Index("ix_mensagens_pergunta_id", "pergunta_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    conversa_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("conversas.id", ondelete=_CASCATA))
    papel: Mapped[str] = mapped_column(Text)
    texto: Mapped[str] = mapped_column(Text)
    criada_em: Mapped[datetime] = _agora()
    aprovada: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    bloqueada: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    trace_id: Mapped[str | None] = mapped_column(Text)
    # Liga a resposta da Artemis à pergunta que ela respondeu.
    pergunta_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("mensagens.id", ondelete=_CASCATA)
    )


class Curriculo(Base):
    """Só o texto conferido e mascarado; o arquivo nunca é guardado."""

    __tablename__ = "curriculos"
    __table_args__ = (
        CheckConstraint(
            "origem IN ('pdf_texto', 'pdf_escaneado', 'foto')", name="ck_curriculos_origem"
        ),
    )

    usuaria_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarias.id", ondelete=_CASCATA), primary_key=True
    )
    texto: Mapped[str] = mapped_column(Text)
    origem: Mapped[str] = mapped_column(Text)
    modelo: Mapped[str] = mapped_column(Text)
    atualizado_em: Mapped[datetime] = _agora()


class Perfil(Base):
    """Esquema fechado do onboarding; os CHECK estão na migração 0007."""

    __tablename__ = "perfis"

    usuaria_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarias.id", ondelete=_CASCATA), primary_key=True
    )
    situacao: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default=text("'{}'"))
    formacao: Mapped[str | None] = mapped_column(Text)
    areas: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default=text("'{}'"))
    cargo: Mapped[str | None] = mapped_column(Text)
    experiencia: Mapped[str | None] = mapped_column(Text)
    uf: Mapped[str | None] = mapped_column(Text)
    alvo: Mapped[str | None] = mapped_column(Text)
    onboarding: Mapped[str | None] = mapped_column(Text)
    atualizado_em: Mapped[datetime] = _agora()


class DadosDeImpacto(Base):
    """Fora do perfil e nunca enviados aos agents (ADR-016)."""

    __tablename__ = "dados_de_impacto"

    usuaria_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarias.id", ondelete=_CASCATA), primary_key=True
    )
    faixa_idade: Mapped[str | None] = mapped_column(Text)
    cor_raca: Mapped[str | None] = mapped_column(Text)
    genero: Mapped[str | None] = mapped_column(Text)
    consentimento_versao: Mapped[str] = mapped_column(Text)
    consentiu_em: Mapped[datetime] = _agora()


def _da_usuaria() -> Any:
    return mapped_column(ForeignKey("usuarias.id", ondelete=_CASCATA))


def _da_publicacao(chave: bool = False) -> Any:
    return mapped_column(ForeignKey("publicacoes.id", ondelete=_CASCATA), primary_key=chave)


class Publicacao(Base):
    """Rede Artemis (backend#47); os CHECK estão na migração 0008."""

    __tablename__ = "publicacoes"
    __table_args__ = (
        Index("ix_publicacoes_criada_em", "criada_em", "id"),
        Index("ix_publicacoes_tema_criada_em", "tema", "criada_em"),
        Index("ix_publicacoes_usuaria_id", "usuaria_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    usuaria_id: Mapped[uuid.UUID] = _da_usuaria()
    tema: Mapped[str] = mapped_column(Text)
    texto: Mapped[str] = mapped_column(Text)
    criada_em: Mapped[datetime] = _agora()


class ImagemDaRede(Base):
    """Só a imagem recodificada em WebP, sem metadados; o arquivo enviado nunca é guardado."""

    __tablename__ = "imagens_da_rede"

    publicacao_id: Mapped[uuid.UUID] = _da_publicacao(chave=True)
    conteudo: Mapped[bytes] = mapped_column(LargeBinary)
    descricao: Mapped[str | None] = mapped_column(Text)
    largura: Mapped[int] = mapped_column(Integer)
    altura: Mapped[int] = mapped_column(Integer)


class ComentarioDaRede(Base):
    __tablename__ = "comentarios_da_rede"
    __table_args__ = (
        Index("ix_comentarios_da_rede_publicacao_id", "publicacao_id", "criado_em"),
        Index("ix_comentarios_da_rede_usuaria_id", "usuaria_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    publicacao_id: Mapped[uuid.UUID] = _da_publicacao()
    usuaria_id: Mapped[uuid.UUID] = _da_usuaria()
    texto: Mapped[str] = mapped_column(Text)
    criado_em: Mapped[datetime] = _agora()


class CurtidaDaRede(Base):
    __tablename__ = "curtidas_da_rede"
    __table_args__ = (Index("ix_curtidas_da_rede_usuaria_id", "usuaria_id"),)

    publicacao_id: Mapped[uuid.UUID] = _da_publicacao(chave=True)
    usuaria_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarias.id", ondelete=_CASCATA), primary_key=True
    )
    criada_em: Mapped[datetime] = _agora()


class SalvaDaRede(Base):
    __tablename__ = "salvas_da_rede"
    __table_args__ = (Index("ix_salvas_da_rede_usuaria_id", "usuaria_id", "criada_em"),)

    publicacao_id: Mapped[uuid.UUID] = _da_publicacao(chave=True)
    usuaria_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarias.id", ondelete=_CASCATA), primary_key=True
    )
    criada_em: Mapped[datetime] = _agora()


class EtapaDoAlvo(Base):
    """Estado de uma etapa do roadmap; os CHECK estão na migração 0010."""

    __tablename__ = "etapas_do_alvo"

    usuaria_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarias.id", ondelete=_CASCATA), primary_key=True
    )
    alvo: Mapped[str] = mapped_column(Text, primary_key=True)
    etapa: Mapped[str] = mapped_column(Text, primary_key=True)
    estado: Mapped[str] = mapped_column(Text)
    atualizado_em: Mapped[datetime] = _agora()


# O catálogo armazena o payload público normalizado junto ao estado da coleta.
oportunidades = sa.Table(
    "oportunidades",
    Base.metadata,
    sa.Column("id", sa.Uuid(), primary_key=True),
    sa.Column("chave_url", sa.Text(), index=True),
    sa.Column("chave_quadro", sa.Text(), index=True),
    sa.Column("canonica_id", sa.Uuid(), sa.ForeignKey("oportunidades.id"), index=True),
    sa.Column("fonte_id", sa.Text(), nullable=False),
    sa.Column("id_externo", sa.Text(), nullable=False),
    sa.Column("fonte", sa.Text(), nullable=False),
    sa.Column("oficial", sa.Boolean(), nullable=False, server_default=text("false")),
    sa.Column("dados", JSONB(), nullable=False),
    sa.Column("primeira", sa.DateTime(timezone=True), nullable=False),
    sa.Column("ultima", sa.DateTime(timezone=True), nullable=False),
    sa.Column("ausencias", sa.Integer(), nullable=False),
    sa.Column("arquivada", sa.Boolean(), nullable=False),
    sa.UniqueConstraint("fonte_id", "id_externo"),
)
coletas_de_oportunidades = sa.Table(
    "coletas_de_oportunidades",
    Base.metadata,
    sa.Column("fonte_id", sa.Text(), primary_key=True),
    sa.Column("snapshot", sa.Text(), primary_key=True),
    sa.Column("observada_em", sa.DateTime(timezone=True), nullable=False),
)
oportunidades_salvas = sa.Table(
    "oportunidades_salvas",
    Base.metadata,
    sa.Column(
        "usuaria_id", sa.Uuid(), sa.ForeignKey("usuarias.id", ondelete="CASCADE"), primary_key=True
    ),
    sa.Column(
        "oportunidade_id",
        sa.Uuid(),
        sa.ForeignKey("oportunidades.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)
