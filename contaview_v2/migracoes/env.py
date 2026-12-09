"""Migrações exclusivas do esquema v2, que deve existir previamente."""
import os

from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

from contaview_v2.adaptadores.tabelas import ESQUEMA, metadados


def executar():
    url = os.environ.get("CONTAVIEW_V2_MIGRACAO_URL")
    if not url:
        raise RuntimeError("Defina CONTAVIEW_V2_MIGRACAO_URL no ambiente seguro.")
    if not url.startswith(("postgresql://", "postgresql+psycopg://")):
        raise RuntimeError("Migrações v2 exigem PostgreSQL.")
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    destino = os.environ.get("CONTAVIEW_V2_MIGRACAO_ESQUEMA", ESQUEMA)
    if destino not in {ESQUEMA, "contaview_v2_staging"}:
        raise RuntimeError("Esquema de migração não autorizado.")
    motor = create_engine(url, poolclass=NullPool, use_native_hstore=False)
    try:
        with motor.connect() as conexao:
            conexao = conexao.execution_options(schema_translate_map={ESQUEMA: destino})
            context.configure(connection=conexao, target_metadata=metadados,
                              include_schemas=True, version_table_schema=destino)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        motor.dispose()


if context.is_offline_mode():
    raise RuntimeError("Migrações offline não estão habilitadas.")
executar()
