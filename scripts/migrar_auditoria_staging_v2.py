"""Migra revisões de auditoria e testa somente lançamentos fictícios do staging."""
import os
from pathlib import Path

import psycopg
from alembic import command
from alembic.config import Config
from dotenv import dotenv_values
from sqlalchemy.engine import make_url

from contaview_v2.adaptadores.banco import criar_motor
from contaview_v2.adaptadores.configuracao import ConfiguracaoBanco
from contaview_v2.adaptadores.repositorio import Repositorio

raiz = Path(__file__).resolve().parents[1]
ref = "ylxdlhthcocznmwajbfy"
admin = make_url(dotenv_values(raiz / ".env")["DATABASE_URL"].replace("postgres://", "postgresql://", 1))
restrita = dotenv_values(raiz / ".env.staging")["CONTAVIEW_V2_STAGING_URL"]
url = make_url(restrita)
if (not admin.host or not admin.host.endswith(".pooler.supabase.com") or admin.username != f"postgres.{ref}"
        or admin.database != "postgres" or url.username != f"contaview_v2_staging_app.{ref}" or url.host != admin.host):
    raise SystemExit("Conexões não correspondem ao staging autorizado.")
parametros = dict(host=admin.host, port=5432, user=admin.username, password=admin.password,
                  dbname=admin.database, sslmode="require", connect_timeout=20)
with psycopg.connect(**parametros) as conexao:
    if conexao.execute("SELECT version_num FROM contaview_v2_staging.alembic_version").fetchone()[0] != "0004_revisoes_pares":
        raise SystemExit("Versão inesperada do staging; nenhuma migração aplicada.")
os.environ["CONTAVIEW_V2_MIGRACAO_URL"] = admin.set(port=5432).render_as_string(hide_password=False)
os.environ["CONTAVIEW_V2_MIGRACAO_ESQUEMA"] = "contaview_v2_staging"
command.upgrade(Config(str(raiz / "contaview_v2" / "alembic.ini")), "head")
with psycopg.connect(**parametros) as conexao:
    conexao.execute("REVOKE ALL ON contaview_v2_staging.revisoes_auditoria FROM PUBLIC, anon, authenticated, service_role")
    conexao.execute("GRANT SELECT, INSERT ON contaview_v2_staging.revisoes_auditoria TO contaview_v2_staging_app")
    conexao.execute("REVOKE ALL ON SEQUENCE contaview_v2_staging.revisoes_auditoria_id_seq FROM PUBLIC, anon, authenticated, service_role")
    conexao.execute("GRANT USAGE, SELECT ON SEQUENCE contaview_v2_staging.revisoes_auditoria_id_seq TO contaview_v2_staging_app")
    conexao.execute("CREATE POLICY acesso_staging ON contaview_v2_staging.revisoes_auditoria TO contaview_v2_staging_app USING (true) WITH CHECK (true)")
    estado = conexao.execute("""SELECT c.relrowsecurity, has_table_privilege('anon',c.oid,'SELECT'),
        has_table_privilege('authenticated',c.oid,'SELECT'), has_table_privilege('contaview_v2_staging_app',c.oid,'UPDATE'),
        has_table_privilege('contaview_v2_staging_app',c.oid,'DELETE'),
        has_schema_privilege('contaview_v2_staging_app','public','USAGE')
        FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE n.nspname='contaview_v2_staging' AND c.relname='revisoes_auditoria'""").fetchone()
    if estado != (True, False, False, False, False, False):
        raise RuntimeError("As permissões do staging não foram confirmadas.")
motor = criar_motor(ConfiguracaoBanco(ambiente="staging", database_url=restrita))
try:
    repo = Repositorio(motor)
    empresa = next(x["id"] for x in repo.listar_empresas() if x["nome"] == "Empresa fictícia importação 2099")
    lote = next(x["id"] for x in repo.listar_importacoes_confirmadas(empresa) if x["competencia"] == "2099-12")
    dados = repo.listar_lancamentos(empresa, lote, somente_confirmada=True)
    repo.registrar_revisao_auditoria(empresa, lote, dados[0]["id"], "historico_vazio", "revisada", "Revisão fictícia")
    repo.registrar_revisao_auditoria(empresa, lote, dados[0]["id"], "historico_vazio", "pendente", "Reabertura fictícia")
    eventos = [x for x in repo.historico_auditoria(empresa, lote) if x["lancamento_id"] == dados[0]["id"] and x["tipo"] == "historico_vazio"]
    if [x["estado"] for x in eventos[:2]] != ["pendente", "revisada"]:
        raise RuntimeError("O histórico fictício não foi confirmado.")
finally:
    motor.dispose()
print("Migração 0005, RLS e histórico fictício de auditoria confirmados no staging.")
