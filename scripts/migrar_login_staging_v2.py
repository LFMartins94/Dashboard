"""Aplica somente a migração de login ao staging já criado e verifica seu acesso."""
import os
from pathlib import Path

import psycopg
from alembic import command
from alembic.config import Config
from dotenv import dotenv_values
from sqlalchemy.engine import make_url

from contaview_v2.adaptadores.banco import criar_motor
from contaview_v2.adaptadores.configuracao import ConfiguracaoBanco
from contaview_v2.servicos.acesso import autenticar
from contaview_v2.servicos.senhas import gerar_hash_senha

RAIZ = Path(__file__).resolve().parents[1]
REF = "ylxdlhthcocznmwajbfy"
admin = make_url(dotenv_values(RAIZ / ".env")["DATABASE_URL"].replace("postgres://", "postgresql://", 1))
restrita = dotenv_values(RAIZ / ".env.staging")["CONTAVIEW_V2_STAGING_URL"]
url_restrita = make_url(restrita)
if (not admin.host or not admin.host.endswith(".pooler.supabase.com")
        or admin.username != f"postgres.{REF}" or admin.database != "postgres"
        or url_restrita.username != f"contaview_v2_staging_app.{REF}" or url_restrita.host != admin.host):
    raise SystemExit("Conexões não correspondem ao projeto e papel autorizados.")
parametros = dict(host=admin.host, port=5432, user=admin.username, password=admin.password,
                  dbname=admin.database, sslmode="require", connect_timeout=20)
with psycopg.connect(**parametros) as conexao:
    versao = conexao.execute("SELECT version_num FROM contaview_v2_staging.alembic_version").fetchone()[0]
    if versao != "0001_base_v2":
        raise SystemExit("A versão do staging difere do estado esperado; nenhuma migração aplicada.")
os.environ["CONTAVIEW_V2_MIGRACAO_URL"] = admin.set(port=5432).render_as_string(hide_password=False)
os.environ["CONTAVIEW_V2_MIGRACAO_ESQUEMA"] = "contaview_v2_staging"
command.upgrade(Config(str(RAIZ / "contaview_v2" / "alembic.ini")), "head")
with psycopg.connect(**parametros) as conexao:
    conexao.execute("REVOKE ALL ON contaview_v2_staging.tentativas_login FROM PUBLIC, anon, authenticated, service_role")
    conexao.execute("GRANT SELECT, INSERT, UPDATE ON contaview_v2_staging.tentativas_login TO contaview_v2_staging_app")
    conexao.execute("CREATE POLICY acesso_staging ON contaview_v2_staging.tentativas_login TO contaview_v2_staging_app USING (true) WITH CHECK (true)")
    verificacao = conexao.execute("""SELECT c.relrowsecurity,
      has_table_privilege('anon',c.oid,'SELECT'),
      has_table_privilege('authenticated',c.oid,'SELECT'),
      has_schema_privilege('contaview_v2_staging_app','public','USAGE')
      FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
      WHERE n.nspname='contaview_v2_staging' AND c.relname='tentativas_login'""").fetchone()
    if verificacao != (True, False, False, False):
        raise RuntimeError("A política ou o isolamento do staging não foram confirmados.")
motor = criar_motor(ConfiguracaoBanco(ambiente="staging", database_url=restrita))
try:
    senha_hash = gerar_hash_senha("senha fictícia exclusiva do teste")
    if autenticar(motor, "incorreta", senha_hash) or not autenticar(motor, "senha fictícia exclusiva do teste", senha_hash):
        raise RuntimeError("O teste do login de staging falhou.")
finally:
    motor.dispose()
print("Migração 0002 e teste com senha fictícia concluídos no staging.")
