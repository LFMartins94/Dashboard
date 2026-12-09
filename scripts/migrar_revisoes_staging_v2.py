"""Migra revisões ao staging autorizado e testa confirmação com dados fictícios."""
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
    if conexao.execute("SELECT version_num FROM contaview_v2_staging.alembic_version").fetchone()[0] != "0003_importacao":
        raise SystemExit("Versão inesperada do staging; nenhuma migração aplicada.")
os.environ["CONTAVIEW_V2_MIGRACAO_URL"] = admin.set(port=5432).render_as_string(hide_password=False)
os.environ["CONTAVIEW_V2_MIGRACAO_ESQUEMA"] = "contaview_v2_staging"
command.upgrade(Config(str(raiz / "contaview_v2" / "alembic.ini")), "head")
with psycopg.connect(**parametros) as conexao:
    conexao.execute("REVOKE ALL ON contaview_v2_staging.revisoes_pares FROM PUBLIC, anon, authenticated, service_role")
    conexao.execute("GRANT SELECT, INSERT ON contaview_v2_staging.revisoes_pares TO contaview_v2_staging_app")
    conexao.execute("GRANT USAGE, SELECT ON SEQUENCE contaview_v2_staging.revisoes_pares_id_seq TO contaview_v2_staging_app")
    conexao.execute("CREATE POLICY acesso_staging ON contaview_v2_staging.revisoes_pares TO contaview_v2_staging_app USING (true) WITH CHECK (true)")
    estado = conexao.execute("""SELECT c.relrowsecurity, has_table_privilege('anon',c.oid,'SELECT'),
        has_table_privilege('authenticated',c.oid,'SELECT'),
        has_schema_privilege('contaview_v2_staging_app','public','USAGE')
        FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE n.nspname='contaview_v2_staging' AND c.relname='revisoes_pares'""").fetchone()
    if estado != (True, False, False, False):
        raise RuntimeError("As permissões do staging não foram confirmadas.")
motor = criar_motor(ConfiguracaoBanco(ambiente="staging", database_url=restrita))
try:
    repositorio = Repositorio(motor)
    empresa = repositorio.criar_empresa("Empresa fictícia revisão 2099")
    conteudo = b"Data;Valor;Conta;Tipo;Historico\n20/12/2099;12,34;1.1;D;Primeiro\n20/12/2099;12,34;2.1;C;Segundo\n"
    aba = inspecionar("revisao.csv", conteudo)["abas"][0]
    mapa = {"data": "Data", "valor": "Valor", "conta_contabil": "Conta", "tipo": "Tipo", "descricao": "Historico"}
    itens = preparar_lancamentos("revisao.csv", aba, mapa, "2099-12")
    lote = repositorio.importar_confirmado(empresa, "2099-12", "revisao.csv", aba["nome"], "revisão fictícia", assinatura_estrutura(aba), mapa, itens)
    dados = repositorio.listar_lancamentos(empresa, lote, somente_confirmada=True)
    repositorio.confirmar_sugestao(empresa, lote, dados[0]["id"], dados[1]["id"])
    if len(repositorio.listar_revisoes(empresa, lote)) != 1:
        raise RuntimeError("A revisão fictícia não foi encontrada.")
finally:
    motor.dispose()
print("Migração 0004, RLS e revisão fictícia confirmadas no staging.")
