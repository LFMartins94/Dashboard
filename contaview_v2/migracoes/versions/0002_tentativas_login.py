"""Registra bloqueio compartilhado do login único, sem senhas ou dados pessoais."""
from alembic import op
import sqlalchemy as sa

revision = "0002_tentativas_login"
down_revision = "0001_base_v2"
branch_labels = None
depends_on = None


def upgrade():
    tabela = op.create_table(
        "tentativas_login",
        sa.Column("chave", sa.Integer(), primary_key=True),
        sa.Column("falhas", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("bloqueado_ate", sa.DateTime(timezone=True)),
        sa.CheckConstraint("chave = 1", name="ck_v2_login_chave_unica"),
        sa.CheckConstraint("falhas >= 0", name="ck_v2_login_falhas"),
        schema="contaview_v2",
    )
    op.get_bind().execute(sa.DDL("ALTER TABLE %(fullname)s ENABLE ROW LEVEL SECURITY").against(tabela))
    op.get_bind().execute(sa.DDL("REVOKE ALL ON TABLE %(fullname)s FROM PUBLIC").against(tabela))


def downgrade():
    raise RuntimeError("Remoção de tabelas v2 exige um procedimento separado e autorizado.")
