"""Rede Artemis: publicações, imagens, comentários, curtidas e salvas

Tudo apaga em cascata com a conta (backend#47). A imagem guardada é só a recodificada em
WebP, sem metadados. Os temas e os limites são cópias dos do domínio: a migração não pode
mudar quando o domínio mudar (test_migracoes confere).

Revision ID: 0008
Revises: 0007
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

TEMAS = ("carreira", "trocas", "mentoria")
TAMANHO_DA_PUBLICACAO = 1000
TAMANHO_DO_COMENTARIO = 500
TAMANHO_DA_DESCRICAO = 300


def _id() -> sa.Column:
    return sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True)


def _fk(coluna: str, tabela: str, chave: bool = False) -> sa.Column:
    return sa.Column(
        coluna,
        postgresql.UUID(as_uuid=True),
        sa.ForeignKey(f"{tabela}.id", ondelete="CASCADE"),
        primary_key=chave,
        nullable=False,
    )


def _agora(nome: str) -> sa.Column:
    return sa.Column(nome, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def _tamanho(coluna: str, maximo: int, nome: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(f"char_length({coluna}) BETWEEN 1 AND {maximo}", name=nome)


def upgrade() -> None:
    temas = ", ".join(f"'{t}'" for t in TEMAS)
    op.create_table(
        "publicacoes",
        _id(),
        _fk("usuaria_id", "usuarias"),
        sa.Column("tema", sa.Text(), nullable=False),
        sa.Column("texto", sa.Text(), nullable=False),
        _agora("criada_em"),
        sa.CheckConstraint(f"tema IN ({temas})", name="ck_publicacoes_tema"),
        _tamanho("texto", TAMANHO_DA_PUBLICACAO, "ck_publicacoes_texto"),
    )
    op.create_index("ix_publicacoes_criada_em", "publicacoes", ["criada_em", "id"])
    op.create_index("ix_publicacoes_tema_criada_em", "publicacoes", ["tema", "criada_em"])
    op.create_index("ix_publicacoes_usuaria_id", "publicacoes", ["usuaria_id"])
    op.create_table(
        "imagens_da_rede",
        _fk("publicacao_id", "publicacoes", chave=True),
        sa.Column("conteudo", sa.LargeBinary(), nullable=False),
        sa.Column("descricao", sa.Text()),
        sa.Column("largura", sa.Integer(), nullable=False),
        sa.Column("altura", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            f"descricao IS NULL OR char_length(descricao) BETWEEN 1 AND {TAMANHO_DA_DESCRICAO}",
            name="ck_imagens_da_rede_descricao",
        ),
    )
    op.create_table(
        "comentarios_da_rede",
        _id(),
        _fk("publicacao_id", "publicacoes"),
        _fk("usuaria_id", "usuarias"),
        sa.Column("texto", sa.Text(), nullable=False),
        _agora("criado_em"),
        _tamanho("texto", TAMANHO_DO_COMENTARIO, "ck_comentarios_da_rede_texto"),
    )
    op.create_index(
        "ix_comentarios_da_rede_publicacao_id",
        "comentarios_da_rede",
        ["publicacao_id", "criado_em"],
    )
    op.create_index("ix_comentarios_da_rede_usuaria_id", "comentarios_da_rede", ["usuaria_id"])
    for tabela, indice in (
        ("curtidas_da_rede", ["usuaria_id"]),
        ("salvas_da_rede", ["usuaria_id", "criada_em"]),
    ):
        op.create_table(
            tabela,
            _fk("publicacao_id", "publicacoes", chave=True),
            _fk("usuaria_id", "usuarias", chave=True),
            _agora("criada_em"),
        )
        op.create_index(f"ix_{tabela}_usuaria_id", tabela, indice)


def downgrade() -> None:
    for tabela in (
        "salvas_da_rede",
        "curtidas_da_rede",
        "comentarios_da_rede",
        "imagens_da_rede",
        "publicacoes",
    ):
        op.drop_table(tabela)
