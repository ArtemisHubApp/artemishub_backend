"""currículo no chat

Cada conversa diz se usa o currículo. Conversas que já existem continuam sem ele.

Revision ID: 0006
Revises: 0005
"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "conversas",
        sa.Column("usa_curriculo", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_column("conversas", "usa_curriculo")
