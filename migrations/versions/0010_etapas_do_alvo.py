"""estado das etapas do roadmap do alvo

Uma linha por usuária, alvo e etapa; etapa sem linha vale "não iniciada" (backend#46, RF-16).
As listas são cópias das de `domain.plano`: a migração não pode mudar quando o domínio mudar
(test_migracoes confere).

Revision ID: 0010
Revises: 0009
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None

ETAPAS = {
    "oportunidade": ("curriculo", "bolsas", "candidatura"),
    "valor": ("faixa", "argumentos", "treino"),
    "proximo_passo": ("destino", "caminhos", "primeiro_passo"),
}
ESTADOS = ("nao_iniciada", "em_andamento", "concluida")


def _lista(valores: tuple[str, ...]) -> str:
    return ", ".join(f"'{v}'" for v in valores)


def _pares() -> str:
    return ", ".join(
        f"('{alvo}', '{etapa}')" for alvo, etapas in ETAPAS.items() for etapa in etapas
    )


def upgrade() -> None:
    op.create_table(
        "etapas_do_alvo",
        sa.Column(
            "usuaria_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("usuarias.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("alvo", sa.Text(), primary_key=True),
        sa.Column("etapa", sa.Text(), primary_key=True),
        sa.Column("estado", sa.Text(), nullable=False),
        sa.Column(
            "atualizado_em",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(f"estado IN ({_lista(ESTADOS)})", name="ck_etapas_do_alvo_estado"),
        sa.CheckConstraint(f"(alvo, etapa) IN ({_pares()})", name="ck_etapas_do_alvo_etapa"),
    )


def downgrade() -> None:
    op.drop_table("etapas_do_alvo")
