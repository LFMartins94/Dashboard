"""Registra confirmação manual de pares em cada lote."""
from alembic import op
import sqlalchemy as sa

revision = "0004_revisoes_pares"
down_revision = "0003_importacao"
branch_labels = None
depends_on = None


def upgrade():
    tabela = op.create_table(
        "revisoes_pares",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("importacao_id", sa.BigInteger(), sa.ForeignKey("contaview_v2.importacoes.id"), nullable=False),
        sa.Column("debito_id", sa.BigInteger(), sa.ForeignKey("contaview_v2.lancamentos.id"), nullable=False, unique=True),
        sa.Column("credito_id", sa.BigInteger(), sa.ForeignKey("contaview_v2.lancamentos.id"), nullable=False, unique=True),
        sa.Column("confirmado_em", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("debito_id <> credito_id", name="ck_v2_revisao_lancamentos_distintos"),
        schema="contaview_v2",
    )
    op.get_bind().execute(sa.DDL("ALTER TABLE %(fullname)s ENABLE ROW LEVEL SECURITY").against(tabela))
    op.get_bind().execute(sa.DDL("REVOKE ALL ON TABLE %(fullname)s FROM PUBLIC").against(tabela))


def downgrade():
    raise RuntimeError("Remoção de revisões exige procedimento autorizado.")
