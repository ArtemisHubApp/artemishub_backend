"""Identidade de quadro ATS e preferência por link oficial (backend#4)."""

import sqlalchemy as sa
from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("oportunidades", sa.Column("chave_quadro", sa.Text()))
    op.add_column(
        "oportunidades",
        sa.Column("oficial", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.create_index("ix_oportunidades_chave_quadro", "oportunidades", ["chave_quadro"])
    op.execute("UPDATE oportunidades SET oficial = true")


def downgrade() -> None:
    op.drop_index("ix_oportunidades_chave_quadro", table_name="oportunidades")
    op.drop_column("oportunidades", "oficial")
    op.drop_column("oportunidades", "chave_quadro")
