"""Verifica bloqueios reais do papel somente leitura no staging, com rollback."""
from pathlib import Path

import psycopg
from dotenv import dotenv_values
from sqlalchemy.engine import make_url

RAIZ = Path(__file__).resolve().parents[1]
url = make_url(dotenv_values(RAIZ / ".env.staging.assistente")["CONTAVIEW_V2_STAGING_LEITURA_URL"])
if (url.username != "contaview_v2_staging_leitor.ylxdlhthcocznmwajbfy" or
        not url.host or not url.host.endswith(".pooler.supabase.com") or url.port != 5432 or
        url.database != "postgres" or url.query.get("sslmode") != "require"):
    raise SystemExit("Destino de teste inválido.")
parametros = dict(host=url.host, port=url.port, user=url.username, password=url.password,
                  dbname=url.database, sslmode="require", connect_timeout=20)
comandos = [
    "INSERT INTO contaview_v2_staging.importacoes (empresa_id, competencia, arquivo, aba, status) VALUES (-1, '2099-12', 'ficticio.csv', 'Dados', 'rascunho')",
    "UPDATE contaview_v2_staging.lancamentos SET tipo='D' WHERE false",
    "DELETE FROM contaview_v2_staging.lancamentos WHERE false",
    "SELECT dados_originais FROM contaview_v2_staging.lancamentos LIMIT 0",
    "CREATE TABLE contaview_v2_staging.teste_negado (id integer)",
]
with psycopg.connect(**parametros) as conexao:
    resultado = conexao.execute("""SELECT current_user, current_setting('default_transaction_read_only'),
        has_schema_privilege(current_user,'public','USAGE'),
        has_schema_privilege(current_user,'contaview_v2_staging','CREATE')""").fetchone()
    if resultado != ("contaview_v2_staging_leitor", "on", False, False):
        raise RuntimeError("As propriedades da conexão de leitura são inesperadas.")
    conexao.rollback()
    for comando in comandos:
        try:
            conexao.execute("SET transaction_read_only = off")
            conexao.execute(comando)
        except psycopg.errors.InsufficientPrivilege:
            conexao.rollback()
        else:
            conexao.rollback()
            raise RuntimeError("Uma operação proibida não foi bloqueada; nenhuma operação foi confirmada.")
print("Staging: leitura padrão, isolamento e cinco operações proibidas verificados.")
