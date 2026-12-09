"""Cria a base v2 exclusivamente no esquema previamente provisionado."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0001_base_v2"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    esquema = "contaview_v2"
    op.create_table("empresas",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("nome", sa.String(200), nullable=False),
        sa.UniqueConstraint("nome", name="uq_v2_empresa_nome"), schema=esquema)
    op.create_table("importacoes",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("empresa_id", sa.BigInteger(), sa.ForeignKey(f"{esquema}.empresas.id"), nullable=False),
        sa.Column("competencia", sa.String(7), nullable=False),
        sa.Column("arquivo", sa.String(255), nullable=False),
        sa.Column("aba", sa.String(255), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.CheckConstraint("competencia ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'", name="ck_v2_competencia"),
        sa.CheckConstraint("status IN ('rascunho', 'confirmada')", name="ck_v2_importacao_status"), schema=esquema)
    op.create_table("lancamentos",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("importacao_id", sa.BigInteger(), sa.ForeignKey(f"{esquema}.importacoes.id"), nullable=False),
        sa.Column("linha_origem", sa.BigInteger(), nullable=False),
        sa.Column("data", sa.Date(), nullable=False),
        sa.Column("conta_contabil", sa.String(50), nullable=False),
        sa.Column("valor_centavos", sa.BigInteger(), nullable=False),
        sa.Column("tipo", sa.String(1), nullable=False),
        sa.Column("historico", sa.Text(), nullable=False),
        sa.Column("filial", sa.Text(), nullable=False),
        sa.Column("dados_originais", JSONB(), nullable=False),
        sa.CheckConstraint("linha_origem > 0", name="ck_v2_linha_positiva"),
        sa.CheckConstraint("valor_centavos >= 0", name="ck_v2_valor_nao_negativo"),
        sa.CheckConstraint("tipo IN ('C', 'D')", name="ck_v2_tipo"),
        sa.UniqueConstraint("importacao_id", "linha_origem", name="uq_v2_importacao_linha"), schema=esquema)
    op.create_index("ix_contaview_v2_lancamentos_importacao_id", "lancamentos", ["importacao_id"], schema=esquema)


def downgrade():
    raise RuntimeError("Remoção de tabelas v2 exige um procedimento separado e autorizado.")
