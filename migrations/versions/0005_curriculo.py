"""currículo da usuária

Só o texto conferido e mascarado; o arquivo enviado nunca é guardado.

Revision ID: 0005
Revises: 0004
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "curriculos",
        sa.Column(
            "usuaria_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("usuarias.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("texto", sa.Text(), nullable=False),
        sa.Column("origem", sa.Text(), nullable=False),
        sa.Column("modelo", sa.Text(), nullable=False),
        sa.Column(
            "atualizado_em",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "origem IN ('pdf_texto', 'pdf_escaneado', 'foto')", name="ck_curriculos_origem"
        ),
    )


def downgrade() -> None:
    op.drop_table("curriculos")
