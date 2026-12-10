"""Identidade de vaga entre fontes, sem apagar observações ou salvas."""

import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("oportunidades", sa.Column("chave_url", sa.Text()))
    op.add_column(
        "oportunidades",
        sa.Column("canonica_id", sa.Uuid(), sa.ForeignKey("oportunidades.id")),
    )
    op.create_index("ix_oportunidades_chave_url", "oportunidades", ["chave_url"])
    op.create_index("ix_oportunidades_canonica_id", "oportunidades", ["canonica_id"])
    op.execute("""
        UPDATE oportunidades SET chave_url = dados->>'url' WHERE dados->>'tipo' = 'vaga'
    """)
    op.execute("""
        WITH grupos AS (
            SELECT id, first_value(id) OVER (
                PARTITION BY chave_url ORDER BY primeira, id
            ) AS canonica
            FROM oportunidades WHERE chave_url IS NOT NULL
        )
        UPDATE oportunidades AS o SET canonica_id = grupos.canonica
        FROM grupos WHERE o.id = grupos.id AND o.id <> grupos.canonica
    """)


def downgrade() -> None:
    op.drop_index("ix_oportunidades_canonica_id", table_name="oportunidades")
    op.drop_index("ix_oportunidades_chave_url", table_name="oportunidades")
    op.drop_column("oportunidades", "canonica_id")
    op.drop_column("oportunidades", "chave_url")
