"""Isola mapeamentos confirmados e impede duas importações confirmadas do período."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0003_importacao"
down_revision = "0002_tentativas_login"
branch_labels = None
depends_on = None


def upgrade():
    tabela = op.create_table(
        "mapeamentos",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("empresa_id", sa.BigInteger(), sa.ForeignKey("contaview_v2.empresas.id"), nullable=False),
        sa.Column("origem", sa.String(120), nullable=False),
        sa.Column("estrutura", sa.String(64), nullable=False),
        sa.Column("colunas", JSONB(), nullable=False),
        sa.UniqueConstraint("empresa_id", "origem", "estrutura", name="uq_v2_mapeamento_origem"),
        schema="contaview_v2",
    )
    op.get_bind().execute(sa.DDL("ALTER TABLE %(fullname)s ENABLE ROW LEVEL SECURITY").against(tabela))
    op.get_bind().execute(sa.DDL("REVOKE ALL ON TABLE %(fullname)s FROM PUBLIC").against(tabela))
    op.create_index("uq_v2_importacao_confirmada_periodo", "importacoes", ["empresa_id", "competencia"],
                    unique=True, schema="contaview_v2", postgresql_where=sa.text("status = 'confirmada'"))


def downgrade():
    raise RuntimeError("Remoção de dados v2 exige procedimento autorizado.")
