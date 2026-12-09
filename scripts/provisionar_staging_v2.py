"""Prepara o staging isolado no projeto autorizado, preservando permissões efetivas existentes."""
import json
import os
import secrets
from pathlib import Path

import psycopg
from psycopg import sql
from alembic import command
from alembic.config import Config
from dotenv import load_dotenv
from sqlalchemy.engine import make_url

RAIZ = Path(__file__).resolve().parents[1]
REFERENCIA = "ylxdlhthcocznmwajbfy"
ESQUEMA = "contaview_v2_staging"
PAPEL = "contaview_v2_staging_app"
SEGREDO = RAIZ / ".env.staging"
RELATORIO = RAIZ / "temp" / "staging_v2_permissoes.json"


def principal():
    load_dotenv(RAIZ / ".env", override=False)
    url = make_url(os.environ["DATABASE_URL"].replace("postgres://", "postgresql://", 1))
    if (not url.host or not url.host.endswith(".pooler.supabase.com")
            or url.username != f"postgres.{REFERENCIA}" or url.database != "postgres"
            or not url.password):
        raise SystemExit("A conexão administrativa não corresponde ao projeto e pooler autorizados.")
    if SEGREDO.exists():
        raise SystemExit("O arquivo de credenciais de staging já existe; não sobrescrever.")
    senha = secrets.token_urlsafe(36)
    destino = url.set(username=f"{PAPEL}.{REFERENCIA}", password=senha, port=5432,
                      query={"sslmode": "require"})
    SEGREDO.write_text("CONTAVIEW_V2_STAGING_URL=" + destino.render_as_string(hide_password=False) + "\n", encoding="utf-8")
    parametros = dict(host=url.host, port=5432, user=url.username, password=url.password,
                      dbname=url.database, sslmode="require", connect_timeout=20)
    with psycopg.connect(**parametros) as conexao:
        existe = conexao.execute("SELECT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname=%s), EXISTS(SELECT 1 FROM pg_roles WHERE rolname=%s)", (ESQUEMA, PAPEL)).fetchone()
        if any(existe):
            raise RuntimeError("O esquema ou o papel já existe; não aplicar alterações automaticamente.")
        papeis = conexao.execute("SELECT rolname FROM pg_roles WHERE NOT rolsuper AND has_schema_privilege(oid,'public','USAGE') ORDER BY rolname").fetchall()
        nomes = [linha[0] for linha in papeis]
        RELATORIO.write_text(json.dumps({"papeis_com_uso_antes": nomes}, indent=2), encoding="utf-8")
        for nome in nomes:
            conexao.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}" ).format(sql.Identifier(nome)))
        conexao.execute("REVOKE USAGE ON SCHEMA public FROM PUBLIC")
        conexao.execute(sql.SQL("CREATE ROLE {} LOGIN NOINHERIT NOCREATEDB NOCREATEROLE NOBYPASSRLS PASSWORD {} ").format(sql.Identifier(PAPEL), sql.Literal(senha)))
        conexao.execute(sql.SQL("CREATE SCHEMA {} ").format(sql.Identifier(ESQUEMA)))
        conexao.execute(sql.SQL("REVOKE ALL ON SCHEMA {} FROM PUBLIC").format(sql.Identifier(ESQUEMA)))
        conexao.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {} ").format(sql.Identifier(ESQUEMA), sql.Identifier(PAPEL)))
        if conexao.execute("SELECT has_schema_privilege(%s,'public','USAGE')", (PAPEL,)).fetchone()[0]:
            raise RuntimeError("O papel de staging ainda tem acesso ao esquema antigo.")
        for nome in nomes:
            if not conexao.execute("SELECT has_schema_privilege(%s,'public','USAGE')", (nome,)).fetchone()[0]:
                raise RuntimeError("Um papel anterior perdeu acesso ao esquema antigo.")
    print("Esquema e papel preparados; permissões efetivas existentes preservadas.")
    os.environ["CONTAVIEW_V2_MIGRACAO_URL"] = url.set(port=5432).render_as_string(hide_password=False)
    os.environ["CONTAVIEW_V2_MIGRACAO_ESQUEMA"] = ESQUEMA
    command.upgrade(Config(str(RAIZ / "contaview_v2" / "alembic.ini")), "head")
    with psycopg.connect(**parametros) as conexao:
        for tabela in ("empresas", "importacoes", "lancamentos"):
            objeto = sql.Identifier(ESQUEMA, tabela)
            conexao.execute(sql.SQL("REVOKE ALL ON TABLE {} FROM PUBLIC, anon, authenticated, service_role").format(objeto))
            conexao.execute(sql.SQL("ALTER TABLE {} ENABLE ROW LEVEL SECURITY").format(objeto))
            conexao.execute(sql.SQL("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE {} TO {}").format(objeto, sql.Identifier(PAPEL)))
            conexao.execute(sql.SQL("CREATE POLICY acesso_staging ON {} TO {} USING (true) WITH CHECK (true)").format(objeto, sql.Identifier(PAPEL)))
        conexao.execute(sql.SQL("REVOKE ALL ON ALL SEQUENCES IN SCHEMA {} FROM PUBLIC, anon, authenticated, service_role").format(sql.Identifier(ESQUEMA)))
        conexao.execute(sql.SQL("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA {} TO {}").format(sql.Identifier(ESQUEMA), sql.Identifier(PAPEL)))
        conexao.execute(sql.SQL("REVOKE ALL ON TABLE {}.alembic_version FROM PUBLIC, anon, authenticated, service_role").format(sql.Identifier(ESQUEMA)))
    with psycopg.connect(host=url.host, port=5432, user=f"{PAPEL}.{REFERENCIA}", password=senha,
                         dbname="postgres", sslmode="require", connect_timeout=20) as conexao:
        if conexao.execute("SELECT has_schema_privilege(current_user,'public','USAGE')").fetchone()[0]:
            raise RuntimeError("A conexão de staging tem acesso ao esquema antigo.")
        conexao.execute("INSERT INTO contaview_v2_staging.empresas (nome) VALUES ('Empresa fictícia de teste')")
        assert conexao.execute("SELECT count(*) FROM contaview_v2_staging.empresas").fetchone()[0] == 1
    print("Migração e teste do pooler concluídos; dados exclusivamente fictícios.")


if __name__ == "__main__":
    principal()
