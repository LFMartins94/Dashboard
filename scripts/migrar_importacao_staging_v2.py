"""Migra somente o staging e confirma importação exclusivamente fictícia."""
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
from contaview_v2.servicos.planilhas import inspecionar, preparar_lancamentos, assinatura_estrutura

RAIZ = Path(__file__).resolve().parents[1]
REF = "ylxdlhthcocznmwajbfy"
admin = make_url(dotenv_values(RAIZ / ".env")["DATABASE_URL"].replace("postgres://", "postgresql://", 1))
restrita = dotenv_values(RAIZ / ".env.staging")["CONTAVIEW_V2_STAGING_URL"]
url = make_url(restrita)
if (not admin.host or not admin.host.endswith(".pooler.supabase.com") or admin.username != f"postgres.{REF}"
        or admin.database != "postgres" or url.username != f"contaview_v2_staging_app.{REF}" or url.host != admin.host):
    raise SystemExit("Conexões não correspondem ao staging autorizado.")
parametros = dict(host=admin.host, port=5432, user=admin.username, password=admin.password,
                  dbname=admin.database, sslmode="require", connect_timeout=20)
with psycopg.connect(**parametros) as conexao:
    if conexao.execute("SELECT version_num FROM contaview_v2_staging.alembic_version").fetchone()[0] != "0002_tentativas_login":
        raise SystemExit("Versão do staging difere do esperado; nenhuma migração aplicada.")
os.environ["CONTAVIEW_V2_MIGRACAO_URL"] = admin.set(port=5432).render_as_string(hide_password=False)
os.environ["CONTAVIEW_V2_MIGRACAO_ESQUEMA"] = "contaview_v2_staging"
command.upgrade(Config(str(RAIZ / "contaview_v2" / "alembic.ini")), "head")
with psycopg.connect(**parametros) as conexao:
    conexao.execute("REVOKE ALL ON contaview_v2_staging.mapeamentos FROM PUBLIC, anon, authenticated, service_role")
    conexao.execute("GRANT SELECT, INSERT, UPDATE ON contaview_v2_staging.mapeamentos TO contaview_v2_staging_app")
    conexao.execute("GRANT USAGE, SELECT ON SEQUENCE contaview_v2_staging.mapeamentos_id_seq TO contaview_v2_staging_app")
    conexao.execute("CREATE POLICY acesso_staging ON contaview_v2_staging.mapeamentos TO contaview_v2_staging_app USING (true) WITH CHECK (true)")
    estado = conexao.execute("""SELECT c.relrowsecurity, has_table_privilege('anon',c.oid,'SELECT'),
       has_table_privilege('authenticated',c.oid,'SELECT'),
       has_schema_privilege('contaview_v2_staging_app','public','USAGE')
       FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
       WHERE n.nspname='contaview_v2_staging' AND c.relname='mapeamentos'""").fetchone()
    if estado != (True, False, False, False):
        raise RuntimeError("Permissões ou RLS do staging não confirmados.")
motor = criar_motor(ConfiguracaoBanco(ambiente="staging", database_url=restrita))
try:
    repositorio = Repositorio(motor)
    empresa = repositorio.criar_empresa("Empresa fictícia importação 2099")
    arquivo = b"Data;Valor;Conta;Tipo\n20/12/2099;12,34;1.1;D\n21/12/2099;12,34;1.1;C\n"
    aba = inspecionar("ficticio.csv", arquivo)["abas"][0]
    mapa = {"data": "Data", "valor": "Valor", "conta_contabil": "Conta", "tipo": "Tipo"}
    itens = preparar_lancamentos("ficticio.csv", aba, mapa, "2099-12")
    estrutura = assinatura_estrutura(aba)
    lote = repositorio.importar_confirmado(empresa, "2099-12", "ficticio.csv", aba["nome"], "teste fictício", estrutura, mapa, itens)
    if len(repositorio.listar_lancamentos(empresa, lote)) != 2 or repositorio.buscar_mapeamento(empresa, "teste fictício", estrutura) != mapa:
        raise RuntimeError("A leitura dos dados fictícios de staging falhou.")
    try:
        repositorio.importar_confirmado(empresa, "2099-12", "ficticio.csv", aba["nome"], "teste fictício", estrutura, mapa, itens)
    except ValueError:
        pass
    else:
        raise RuntimeError("Duplicidade de período não foi bloqueada.")
finally:
    motor.dispose()
print("Migração 0003, RLS e importação fictícia de staging confirmadas.")
