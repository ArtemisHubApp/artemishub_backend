"""perfil da usuária e dados de impacto

O perfil é o esquema fechado do onboarding (backend#40). Os dados de impacto ficam em outra
tabela, com o consentimento, e nunca vão aos agents (ADR-016). As listas são cópias das do
domínio: a migração não pode mudar quando o domínio mudar (test_migracoes confere).

Revision ID: 0007
Revises: 0006
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

SITUACOES = ("estudo", "clt", "autonoma_pj", "estagio", "procurando", "empreendedora", "transicao")
FORMACOES = (
    "medio",
    "tecnico",
    "graduacao_andamento",
    "graduacao",
    "especializacao",
    "mestrado",
    "doutorado",
)
AREAS = (
    "software",
    "dados_ia",
    "infra_seguranca",
    "produto_design",
    "engenharias",
    "ciencias",
    "saude_bio",
    "descobrindo",
)
EXPERIENCIAS = ("nenhuma", "menos_de_1", "de_1_a_3", "de_3_a_6", "de_6_a_10", "mais_de_10")
UFS = (
    *"AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split(),
    "EX",
)
ALVOS = ("oportunidade", "valor", "proximo_passo")
ONBOARDING = ("dispensado", "concluido")
FAIXAS_DE_IDADE = (
    "menos_de_18",
    "de_18_a_24",
    "de_25_a_34",
    "de_35_a_44",
    "de_45_a_54",
    "55_ou_mais",
    "nao_informado",
)
CORES_OU_RACAS = ("branca", "preta", "parda", "amarela", "indigena", "nao_informado")
GENEROS = ("mulher_cis", "mulher_trans", "nao_binaria", "outra", "nao_informado")


def _lista(valores: tuple[str, ...]) -> str:
    return ", ".join(f"'{v}'" for v in valores)


def _um_de(coluna: str, valores: tuple[str, ...]) -> sa.CheckConstraint:
    return sa.CheckConstraint(
        f"{coluna} IS NULL OR {coluna} IN ({_lista(valores)})", name=f"ck_{coluna}"
    )


def _dona() -> sa.Column:
    return sa.Column(
        "usuaria_id",
        postgresql.UUID(as_uuid=True),
        sa.ForeignKey("usuarias.id", ondelete="CASCADE"),
        primary_key=True,
    )


def upgrade() -> None:
    op.create_table(
        "perfis",
        _dona(),
        sa.Column("situacao", postgresql.ARRAY(sa.Text()), nullable=False, server_default="{}"),
        sa.Column("formacao", sa.Text()),
        sa.Column("areas", postgresql.ARRAY(sa.Text()), nullable=False, server_default="{}"),
        sa.Column("cargo", sa.Text()),
        sa.Column("experiencia", sa.Text()),
        sa.Column("uf", sa.Text()),
        sa.Column("alvo", sa.Text()),
        sa.Column("onboarding", sa.Text()),
        sa.Column(
            "atualizado_em",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"situacao <@ ARRAY[{_lista(SITUACOES)}]::text[]", name="ck_perfis_situacao"
        ),
        sa.CheckConstraint(
            f"cardinality(areas) <= 3 AND areas <@ ARRAY[{_lista(AREAS)}]::text[]",
            name="ck_perfis_areas",
        ),
        sa.CheckConstraint(
            "cargo IS NULL OR char_length(cargo) BETWEEN 1 AND 80", name="ck_perfis_cargo"
        ),
        _um_de("formacao", FORMACOES),
        _um_de("experiencia", EXPERIENCIAS),
        _um_de("uf", UFS),
        _um_de("alvo", ALVOS),
        _um_de("onboarding", ONBOARDING),
    )
    op.create_table(
        "dados_de_impacto",
        _dona(),
        sa.Column("faixa_idade", sa.Text()),
        sa.Column("cor_raca", sa.Text()),
        sa.Column("genero", sa.Text()),
        sa.Column("consentimento_versao", sa.Text(), nullable=False),
        sa.Column(
            "consentiu_em",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        _um_de("faixa_idade", FAIXAS_DE_IDADE),
        _um_de("cor_raca", CORES_OU_RACAS),
        _um_de("genero", GENEROS),
    )


def downgrade() -> None:
    op.drop_table("dados_de_impacto")
    op.drop_table("perfis")
