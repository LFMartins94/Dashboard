"""Inicia PostgreSQL local isolado, testa integração e tenta restaurar o dump."""
import argparse
import json
import os
import secrets
import subprocess
import sys
import tempfile
from pathlib import Path

import psycopg
from psycopg import sql
from sqlalchemy.engine import URL

RAIZ = Path(__file__).resolve().parents[1]
BIN = RAIZ / "temp" / "postgresql_v2_core" / "pgsql" / "bin"


def executar(*comando, ambiente=None, saida=None):
    return subprocess.run([str(c) for c in comando], env=ambiente, check=True,
                          stdout=saida, stderr=subprocess.STDOUT if saida else None)


def principal():
    argumentos = argparse.ArgumentParser()
    argumentos.add_argument("--somente-integracao", action="store_true")
    opcoes = argumentos.parse_args()
    dumps = sorted((RAIZ / "temp" / "backups_v2").glob("backup_completo_*.dump"))
    if not dumps and not opcoes.somente_integracao:
        raise SystemExit("Dump completo não encontrado.")
    raiz_teste = Path(tempfile.mkdtemp(prefix="pg_v2_", dir=RAIZ / "temp"))
    dados = raiz_teste / "dados"
    senha = secrets.token_urlsafe(32)
    arquivo_senha = raiz_teste / "senha_temporaria"
    arquivo_senha.write_text(senha, encoding="utf-8")
    porta = 18766
    ambiente = os.environ.copy()
    ambiente.update(PGHOST="127.0.0.1", PGPORT=str(porta), PGUSER="contaview_teste",
                    PGPASSWORD=senha, PGDATABASE="postgres")
    iniciou = False
    try:
        executar(BIN / "initdb.exe", "-D", dados, "-U", "contaview_teste", "--encoding=UTF8",
                 "--auth=scram-sha-256", "--pwfile", arquivo_senha)
        executar(BIN / "pg_ctl.exe", "-D", dados, "-l", raiz_teste / "servidor.log",
                 "-o", f"-h 127.0.0.1 -p {porta}", "-w", "start")
        iniciou = True
        with psycopg.connect(host="127.0.0.1", port=porta, user="contaview_teste",
                             password=senha, dbname="postgres", autocommit=True) as conexao:
            conexao.execute('CREATE DATABASE "contaview_v2_teste"')
            conexao.execute('CREATE DATABASE "contaview_restauracao_v2"')
        url = URL.create("postgresql+psycopg", username="contaview_teste", password=senha,
                         host="127.0.0.1", port=porta, database="contaview_v2_teste")
        ambiente["CONTAVIEW_V2_TESTE_URL"] = url.render_as_string(hide_password=False)
        executar(sys.executable, "-m", "unittest", "tests.test_integracao_postgres_v2", ambiente=ambiente)
        if opcoes.somente_integracao:
            print("Integração concluída em PostgreSQL local isolado.")
            return
        log = raiz_teste / "restauracao.log"
        with log.open("w", encoding="utf-8") as arquivo_log:
            resultado = subprocess.run([str(BIN / "pg_restore.exe"), "--exit-on-error", "--schema=public", "--no-owner",
                "--no-acl", "--dbname", "contaview_restauracao_v2", str(dumps[-1])],
                env=ambiente, stdout=arquivo_log, stderr=subprocess.STDOUT)
        if resultado.returncode:
            print("Restauração incompleta; detalhes locais em", log.relative_to(RAIZ))
            raise SystemExit(1)
        with psycopg.connect(host="127.0.0.1", port=porta, user="contaview_teste",
                             password=senha, dbname="contaview_restauracao_v2") as conexao:
            tabelas = conexao.execute("SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relkind IN ('r','p') ORDER BY c.relname").fetchall()
            restauradas = {}
            for (tabela,) in tabelas:
                consulta = sql.SQL("SELECT count(*) FROM {}.{}").format(sql.Identifier("public"), sql.Identifier(tabela))
                restauradas[tabela] = conexao.execute(consulta).fetchone()[0]
            manifesto = json.loads(dumps[-1].with_suffix(".json").read_text(encoding="utf-8"))
            originais = manifesto.get("contagens_public_mesma_fotografia")
            if originais is None:
                raise SystemExit("O dump não possui contagens da mesma fotografia de produção.")
            divergentes = sorted(t for t in set(originais) | set(restauradas) if originais.get(t) != restauradas.get(t))
            relatorio = {"dump": dumps[-1].name, "originais": originais, "restauradas": restauradas, "divergentes": divergentes}
            (raiz_teste / "comparacao.json").write_text(json.dumps(relatorio, indent=2, ensure_ascii=False), encoding="utf-8")
            print("Tabelas na origem:", len(originais), "restauradas:", len(restauradas), "divergentes:", len(divergentes))
            if divergentes:
                raise SystemExit("As contagens diferem; consulte o relatório local.")
            print("Todas as contagens coincidem na fotografia do dump.")
        print("Banco local preservado em", raiz_teste.relative_to(RAIZ))
    finally:
        if iniciou:
            executar(BIN / "pg_ctl.exe", "-D", dados, "-m", "fast", "-w", "stop")
        arquivo_senha.unlink(missing_ok=True)


if __name__ == "__main__":
    principal()
