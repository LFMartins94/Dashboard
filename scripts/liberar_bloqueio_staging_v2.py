"""Encerra somente sessão específica e ociosa do usuário de staging."""
from pathlib import Path
import sys
import psycopg
from dotenv import dotenv_values
from sqlalchemy.engine import make_url

if len(sys.argv) != 2 or not sys.argv[1].isdigit():
    raise SystemExit("Informe o PID da sessão de staging identificada.")
pid = int(sys.argv[1])
raiz = Path(__file__).resolve().parents[1]
ref = "ylxdlhthcocznmwajbfy"
url = make_url(dotenv_values(raiz / ".env")["DATABASE_URL"].replace("postgres://", "postgresql://", 1))
if not url.host or not url.host.endswith(".pooler.supabase.com") or url.username != f"postgres.{ref}" or url.database != "postgres":
    raise SystemExit("Conexão administrativa não corresponde ao projeto autorizado.")
with psycopg.connect(host=url.host, port=5432, user=url.username, password=url.password,
                     dbname=url.database, sslmode="require", connect_timeout=15) as conexao:
    resultado = conexao.execute("""SELECT pg_terminate_backend(pid) FROM pg_stat_activity
        WHERE pid=%s AND datname=current_database() AND usename='contaview_v2_staging_app'
          AND application_name='Supavisor' AND state='idle in transaction'
          AND wait_event_type='Client' AND wait_event='ClientRead'
          AND xact_start < now() - interval '90 seconds'""", (pid,)).fetchone()
    if not resultado:
        raise SystemExit("A sessão não atende aos requisitos; nenhuma sessão foi encerrada.")
    print("Sessão específica de staging encerrada:", resultado[0])
