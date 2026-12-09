"""Verifica conexões do usuário restrito sem revelar credenciais ou dados."""
from pathlib import Path
import os

import psycopg
from dotenv import load_dotenv
from sqlalchemy.engine import make_url

RAIZ = Path(__file__).resolve().parents[1]
load_dotenv(RAIZ / ".env.staging", override=False)
url = make_url(os.environ["CONTAVIEW_V2_STAGING_URL"])
if url.username != "contaview_v2_staging_app.ylxdlhthcocznmwajbfy" or not url.host.endswith(".pooler.supabase.com"):
    raise SystemExit("Conexão de staging inválida.")
for porta in (5432, 6543):
    with psycopg.connect(host=url.host, port=porta, user=url.username, password=url.password,
                         dbname=url.database, sslmode="require", connect_timeout=20,
                         prepare_threshold=None) as conexao:
        uso_antigo, uso_staging = conexao.execute("SELECT has_schema_privilege(current_user, 'public', 'USAGE'), has_schema_privilege(current_user, 'contaview_v2_staging', 'USAGE')").fetchone()
        if uso_antigo or not uso_staging:
            raise RuntimeError("Isolamento de esquema não confirmado.")
        quantidade = conexao.execute("SELECT count(*) FROM contaview_v2_staging.empresas").fetchone()[0]
        if quantidade != 1:
            raise RuntimeError("O conjunto fictício esperado diverge.")
    print(f"Pooler na porta {porta}: acesso de staging e isolamento confirmados.")
