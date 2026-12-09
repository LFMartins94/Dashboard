"""Verifica estado e revisões fictícias após migração parcial, sem migrar novamente."""
from pathlib import Path
import sys
import psycopg
from dotenv import dotenv_values
from sqlalchemy.engine import make_url
from sqlalchemy import select
from contaview_v2.adaptadores.banco import criar_motor
from contaview_v2.adaptadores.configuracao import ConfiguracaoBanco
from contaview_v2.adaptadores.repositorio import Repositorio
from contaview_v2.adaptadores.tabelas import empresas, importacoes, lancamentos

raiz = Path(__file__).resolve().parents[1]
ref = "ylxdlhthcocznmwajbfy"
admin = make_url(dotenv_values(raiz / ".env")["DATABASE_URL"].replace("postgres://", "postgresql://", 1))
restrita = dotenv_values(raiz / ".env.staging")["CONTAVIEW_V2_STAGING_URL"]
url = make_url(restrita)
if (not admin.host or not admin.host.endswith(".pooler.supabase.com") or admin.username != f"postgres.{ref}"
        or admin.database != "postgres" or url.username != f"contaview_v2_staging_app.{ref}" or url.host != admin.host):
    raise SystemExit("Conexões não correspondem ao staging autorizado.")
if "--permissoes" in sys.argv:
    with psycopg.connect(host=admin.host, port=5432, user=admin.username, password=admin.password,
                         dbname=admin.database, sslmode="require", connect_timeout=15) as conexao:
        resultado = conexao.execute("""SELECT (SELECT version_num FROM contaview_v2_staging.alembic_version),
            c.relrowsecurity, has_table_privilege('anon',c.oid,'SELECT'),
            has_table_privilege('authenticated',c.oid,'SELECT'),
            has_table_privilege('contaview_v2_staging_app',c.oid,'UPDATE'),
            has_table_privilege('contaview_v2_staging_app',c.oid,'DELETE'),
            has_sequence_privilege('anon','contaview_v2_staging.revisoes_auditoria_id_seq','USAGE'),
            has_sequence_privilege('authenticated','contaview_v2_staging.revisoes_auditoria_id_seq','USAGE'),
            has_schema_privilege('contaview_v2_staging_app','public','USAGE'),
            (SELECT count(*) FROM contaview_v2_staging.revisoes_auditoria)
            FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
            WHERE n.nspname='contaview_v2_staging' AND c.relname='revisoes_auditoria'""").fetchone()
        print("Versão, RLS, acessos não desejados e quantidade de eventos:", resultado)
    raise SystemExit(0)
motor = criar_motor(ConfiguracaoBanco(ambiente="staging", database_url=restrita))
try:
    repo = Repositorio(motor)
    consulta = (select(empresas.c.id, importacoes.c.id, lancamentos.c.id)
                .select_from(empresas.join(importacoes).join(lancamentos))
                .where(empresas.c.nome == "Empresa fictícia importação 2099", importacoes.c.competencia == "2099-12")
                .order_by(lancamentos.c.linha_origem).limit(1))
    with motor.connect() as conexao:
        empresa, lote, lancamento = conexao.execute(consulta).one()
    if "--somente-reabertura" not in sys.argv:
        repo.registrar_revisao_auditoria(empresa, lote, lancamento, "historico_vazio", "revisada", "Revisão fictícia")
    repo.registrar_revisao_auditoria(empresa, lote, lancamento, "historico_vazio", "pendente", "Reabertura fictícia")
    eventos = [x for x in repo.historico_auditoria(empresa, lote) if x["lancamento_id"] == lancamento and x["tipo"] == "historico_vazio"]
    if [x["estado"] for x in eventos[:2]] != ["pendente", "revisada"]:
        raise RuntimeError("O histórico fictício não foi confirmado.")
    print("Revisão, reabertura e histórico fictícios confirmados no staging.")
finally:
    motor.dispose()
