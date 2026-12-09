"""Consulta somente metadados das sessões de staging, sem expor SQL ou dados."""
from pathlib import Path
import psycopg
from dotenv import dotenv_values
from sqlalchemy.engine import make_url

raiz = Path(__file__).resolve().parents[1]
ref = "ylxdlhthcocznmwajbfy"
url = make_url(dotenv_values(raiz / ".env")["DATABASE_URL"].replace("postgres://", "postgresql://", 1))
if not url.host or not url.host.endswith(".pooler.supabase.com") or url.username != f"postgres.{ref}" or url.database != "postgres":
    raise SystemExit("Conexão administrativa não corresponde ao projeto autorizado.")
with psycopg.connect(host=url.host, port=5432, user=url.username, password=url.password,
                     dbname=url.database, sslmode="require", connect_timeout=15) as conexao:
    estados = conexao.execute("""SELECT pid, application_name, state, wait_event_type, wait_event,
        round(extract(epoch from now() - xact_start))::integer AS segundos,
        cardinality(pg_blocking_pids(pid)) AS bloqueadores
        FROM pg_stat_activity WHERE usename='contaview_v2_staging_app'
        ORDER BY xact_start NULLS LAST""").fetchall()
    print("Metadados das sessões restritas de staging:", estados)
