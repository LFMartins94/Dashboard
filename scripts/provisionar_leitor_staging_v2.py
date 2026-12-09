"""Cria apenas a credencial de leitura do Assistente no staging autorizado."""
from pathlib import Path
import secrets

import psycopg
from dotenv import dotenv_values
from sqlalchemy.engine import make_url

from contaview_v2.adaptadores.acesso_assistente import COLUNAS, configurar_papel, gerar_verificador_senha
from contaview_v2.adaptadores.repositorio_assistente import criar_repositorio_assistente_staging
from contaview_v2.servicos.assistente import consultar_ferramenta

RAIZ = Path(__file__).resolve().parents[1]
REF = "ylxdlhthcocznmwajbfy"
PAPEL = "contaview_v2_staging_leitor"
ARQUIVO = RAIZ / ".env.staging.assistente"


def principal():
    admin = make_url(dotenv_values(RAIZ / ".env")["DATABASE_URL"].replace("postgres://", "postgresql://", 1))
    app = make_url(dotenv_values(RAIZ / ".env.staging")["CONTAVIEW_V2_STAGING_URL"])
    if (admin.username != f"postgres.{REF}" or admin.database != "postgres" or
            not admin.host or not admin.host.endswith(".pooler.supabase.com") or
            app.host != admin.host or app.username != f"contaview_v2_staging_app.{REF}"):
        raise SystemExit("Conexões não correspondem ao projeto e staging autorizados.")
    if ARQUIVO.exists():
        raise SystemExit("Já existe arquivo de credencial; não será sobrescrito.")
    parametros = dict(host=admin.host, port=5432, user=admin.username, password=admin.password,
                      dbname="postgres", sslmode="require", connect_timeout=20)
    with psycopg.connect(**parametros) as conexao:
        versao = conexao.execute("SELECT version_num FROM contaview_v2_staging.alembic_version").fetchone()
        existe = conexao.execute("SELECT EXISTS(SELECT 1 FROM pg_roles WHERE rolname=%s)", (PAPEL,)).fetchone()[0]
        if versao != ("0005_revisoes_auditoria",) or existe:
            raise SystemExit("Versão do staging inesperada ou papel existente; nenhuma alteração realizada.")
        senha = secrets.token_urlsafe(48)
        url_leitura = app.set(username=f"{PAPEL}.{REF}", password=senha, port=5432,
                              query={"sslmode": "require"}).render_as_string(hide_password=False)
        # Salva antes do commit, sem exibir ou sobrescrever outra credencial.
        with ARQUIVO.open("x", encoding="utf-8") as arquivo:
            arquivo.write("CONTAVIEW_V2_STAGING_LEITURA_URL=" + url_leitura + "\n")
        configurar_papel(conexao, "contaview_v2_staging", PAPEL, gerar_verificador_senha(senha))
        papel = conexao.execute("""SELECT rolcanlogin, rolsuper, rolinherit, rolcreatedb, rolcreaterole, rolbypassrls,
            has_schema_privilege(oid,'public','USAGE'), has_schema_privilege(oid,'contaview_v2_staging','USAGE')
            FROM pg_roles WHERE rolname=%s""", (PAPEL,)).fetchone()
        if papel != (True, False, False, False, False, False, False, True):
            raise RuntimeError("O papel não apresenta o isolamento esperado; transação cancelada.")
        for tabela, colunas in COLUNAS.items():
            nome = "contaview_v2_staging." + tabela
            estado = conexao.execute("""SELECT c.relrowsecurity,
                has_table_privilege(%s,c.oid,'INSERT'), has_table_privilege(%s,c.oid,'UPDATE'),
                has_table_privilege(%s,c.oid,'DELETE'), has_table_privilege(%s,c.oid,'TRUNCATE'),
                has_table_privilege(%s,c.oid,'SELECT')
                FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                WHERE n.nspname='contaview_v2_staging' AND c.relname=%s""", (PAPEL, PAPEL, PAPEL, PAPEL, PAPEL, tabela)).fetchone()
            if estado != (True, False, False, False, False, False):
                raise RuntimeError("RLS ou privilégios de tabela inesperados; transação cancelada.")
            if not all(conexao.execute("SELECT has_column_privilege(%s,%s,%s,'SELECT')", (PAPEL, nome, coluna)).fetchone()[0] for coluna in colunas):
                raise RuntimeError("As colunas necessárias não foram concedidas; transação cancelada.")
        if conexao.execute("SELECT has_column_privilege(%s,%s,'dados_originais','SELECT')", (PAPEL, "contaview_v2_staging.lancamentos")).fetchone()[0]:
            raise RuntimeError("O papel não deve acessar dados originais; transação cancelada.")
    print("Papel e políticas de leitura criados no staging; testando conexão com dados fictícios.")
    repo = criar_repositorio_assistente_staging(url_leitura, app.render_as_string(hide_password=False))
    try:
        # A empresa e lote são procurados com a credencial já existente da aplicação,
        # em vez de conceder acesso à tabela de empresas ao papel de leitura.
        from contaview_v2.adaptadores.banco import criar_motor
        from contaview_v2.adaptadores.configuracao import ConfiguracaoBanco
        from contaview_v2.adaptadores.repositorio import Repositorio
        motor_app = criar_motor(ConfiguracaoBanco(ambiente="staging", database_url=app.render_as_string(hide_password=False)))
        try:
            aplicacao = Repositorio(motor_app)
            empresa = next(e["id"] for e in aplicacao.listar_empresas() if e["nome"] == "Empresa fictícia importação 2099")
            lote = next(l["id"] for l in aplicacao.listar_importacoes_confirmadas(empresa) if l["competencia"] == "2099-12")
            for ferramenta in ("resumo_lancamentos", "resumo_conciliacao", "resumo_auditoria"):
                consultar_ferramenta(repo, empresa, lote, ferramenta)
        finally:
            motor_app.dispose()
    finally:
        repo.motor.dispose()
    print("As três consultas fictícias passaram usando a credencial somente leitura.")


if __name__ == "__main__":
    principal()
