"""Registra eventos imutáveis de revisão das ocorrências de auditoria."""
from alembic import op
import sqlalchemy as sa

revision = "0005_revisoes_auditoria"
down_revision = "0004_revisoes_pares"
branch_labels = None
depends_on = None


def upgrade():
    tabela = op.create_table("revisoes_auditoria",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("importacao_id", sa.BigInteger(), sa.ForeignKey("contaview_v2.importacoes.id"), nullable=False),
        sa.Column("lancamento_id", sa.BigInteger(), sa.ForeignKey("contaview_v2.lancamentos.id"), nullable=False),
        sa.Column("tipo", sa.String(40), nullable=False),
        sa.Column("estado", sa.String(12), nullable=False),
        sa.Column("observacao", sa.Text(), nullable=False, server_default=""),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("estado IN ('revisada', 'pendente')", name="ck_v2_auditoria_estado"),
        sa.CheckConstraint("tipo IN ('historico_vazio', 'duplicidade', 'sem_par', 'ambiguo', 'sugestao', 'valor_atipico')", name="ck_v2_auditoria_tipo"),
        schema="contaview_v2")
    op.get_bind().execute(sa.DDL("ALTER TABLE %(fullname)s ENABLE ROW LEVEL SECURITY").against(tabela))
    op.get_bind().execute(sa.DDL("REVOKE ALL ON TABLE %(fullname)s FROM PUBLIC").against(tabela))
    op.create_index("ix_v2_auditoria_revisoes_lote", "revisoes_auditoria", ["importacao_id", "lancamento_id", "tipo", "id"], schema="contaview_v2")


def downgrade():
    raise RuntimeError("A remoção do histórico de auditoria exige procedimento autorizado.")
