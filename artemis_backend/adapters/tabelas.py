import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Text, func, text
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
