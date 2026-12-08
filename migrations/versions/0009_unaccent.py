"""Extensão unaccent, para a busca da Rede ignorar acentos

No Azure Database for PostgreSQL, antes desta migração é preciso incluir UNACCENT no parâmetro
de servidor `azure.extensions` (portal ou CLI); sem isso o CREATE EXTENSION falha. Neon e
Supabase já trazem a extensão.

Revision ID: 0009
Revises: 0008
"""

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS unaccent")


def downgrade() -> None:
    op.execute("DROP EXTENSION IF EXISTS unaccent")
