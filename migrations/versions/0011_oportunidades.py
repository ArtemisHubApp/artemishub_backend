"""Catálogo de oportunidades e vínculos de vagas salvas (backend#4)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "oportunidades",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("fonte_id", sa.Text(), nullable=False),
        sa.Column("id_externo", sa.Text(), nullable=False),
        sa.Column("fonte", sa.Text(), nullable=False),
        sa.Column("dados", JSONB(), nullable=False),
        sa.Column("primeira", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ultima", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ausencias", sa.Integer(), nullable=False),
        sa.Column("arquivada", sa.Boolean(), nullable=False),
        sa.UniqueConstraint("fonte_id", "id_externo"),
    )
    op.create_table(
        "coletas_de_oportunidades",
        sa.Column("fonte_id", sa.Text(), primary_key=True),
        sa.Column("snapshot", sa.Text(), primary_key=True),
        sa.Column("observada_em", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "oportunidades_salvas",
        sa.Column(
            "usuaria_id",
            sa.Uuid(),
            sa.ForeignKey("usuarias.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "oportunidade_id",
            sa.Uuid(),
            sa.ForeignKey("oportunidades.id", ondelete="CASCADE"),
            primary_key=True,
        ),
    )


def downgrade() -> None:
    op.drop_table("oportunidades_salvas")
    op.drop_table("coletas_de_oportunidades")
    op.drop_table("oportunidades")
