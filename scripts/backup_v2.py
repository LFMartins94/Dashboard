"""Gera dump nativo do projeto indicado, sem credenciais na linha de comando."""
import hashlib
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import psycopg
from psycopg import sql
from dotenv import load_dotenv
from sqlalchemy.engine import make_url

RAIZ = Path(__file__).resolve().parents[1]
REFERENCIA = "ylxdlhthcocznmwajbfy"


def principal():
    load_dotenv(RAIZ / ".env", override=False)
    url = make_url(os.environ["DATABASE_URL"].replace("postgres://", "postgresql://", 1))
    host = url.host or ""
    usuario = url.username or ""
    alvo_valido = (host == f"db.{REFERENCIA}.supabase.co" or
                   (host.endswith(".pooler.supabase.com") and usuario == f"postgres.{REFERENCIA}"))
    if not alvo_valido or url.database != "postgres" or not url.password:
        raise SystemExit("A conexão não corresponde ao projeto de destino esperado.")
    pg_bin = RAIZ / "temp" / "postgresql_v2_core" / "pgsql" / "bin"
    dump = pg_bin / "pg_dump.exe"
    restore = pg_bin / "pg_restore.exe"
    if not dump.is_file() or not restore.is_file():
        raise SystemExit("Ferramentas PostgreSQL verificadas não estão disponíveis.")
    pasta = RAIZ / "temp" / "backups_v2"
    pasta.mkdir(parents=True, exist_ok=True)
    instante = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    destino = pasta / f"backup_completo_{instante}.dump"
    ambiente = os.environ.copy()
    ambiente.update(PGHOST=host, PGPORT="5432", PGUSER=usuario, PGPASSWORD=url.password,
                    PGDATABASE=url.database, PGSSLMODE="require", PGCONNECT_TIMEOUT="20")
    # A mesma fotografia transacional alimenta o dump e a comparação de linhas.
    with psycopg.connect(host=host, port=5432, user=usuario, password=url.password,
                         dbname=url.database, sslmode="require", connect_timeout=20) as conexao:
        conexao.execute("BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY")
        tabelas = conexao.execute("""SELECT c.relname FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p')
            ORDER BY c.relname""").fetchall()
        contagens = {}
        for (tabela,) in tabelas:
            consulta = sql.SQL("SELECT count(*) FROM {}.{}").format(
                sql.Identifier("public"), sql.Identifier(tabela))
            contagens[tabela] = conexao.execute(consulta).fetchone()[0]
        fotografia = conexao.execute("SELECT pg_export_snapshot()").fetchone()[0]
        subprocess.run([str(dump), "--format=custom", "--snapshot", fotografia,
                        "--file", str(destino)], env=ambiente, check=True)
    subprocess.run([str(restore), "--list", str(destino)], check=True, stdout=subprocess.DEVNULL)
    with destino.open("rb") as arquivo:
        resumo = hashlib.file_digest(arquivo, "sha256").hexdigest()
    manifesto = destino.with_suffix(".json")
    manifesto.write_text(json.dumps({"projeto": REFERENCIA, "arquivo": destino.name,
        "sha256": resumo, "bytes": destino.stat().st_size,
        "verificacao_indice": True, "restauracao_validada": False,
        "contagens_public_mesma_fotografia": contagens}, indent=2) + "\n", encoding="utf-8")
    print("Dump criado:", destino.relative_to(RAIZ))
    print("Índice verificável; restauração ainda pendente.")


if __name__ == "__main__":
    principal()
