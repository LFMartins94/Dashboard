"""Confere o conteúdo preparado para Git sem imprimir valores sensíveis."""
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote

from dotenv import dotenv_values

RAIZ = Path(__file__).resolve().parents[1]
DESTINO = RAIZ / "temp" / "handoff_contaview_v2"
ARQUIVOS_SIGILOSOS = (".env", ".env.staging", ".env.staging.assistente", ".env.staging.cloud_manual", ".env.staging.senha_teste")
PADROES = (re.compile(rb"sk-proj-[A-Za-z0-9_-]{20,}"),
           re.compile(rb"postgres(?:ql)?(?:\+psycopg)?://[^\s\"']+:[^\s\"'*]+@"),
           re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"))


def principal():
    segredos = set()
    for nome in ARQUIVOS_SIGILOSOS:
        for valor in dotenv_values(RAIZ / nome).values():
            if valor and len(valor) >= 20:
                segredos.update((valor.encode(), unquote(valor).encode()))
                try:
                    from sqlalchemy.engine import make_url
                    senha = make_url(valor).password
                    if senha and len(senha) >= 12:
                        segredos.add(senha.encode())
                except Exception:
                    pass
    arquivos = subprocess.check_output(["git", "diff", "--cached", "--name-only", "-z"], cwd=DESTINO).decode().split("\0")
    suspeitos = []
    for nome in filter(None, arquivos):
        if nome.endswith((".xlsx", ".xls", ".csv")):
            if not nome.startswith("tests/fixtures/aceitacao/"):
                suspeitos.append(nome)
            continue
        conteudo = subprocess.check_output(["git", "show", ":" + nome], cwd=DESTINO)
        trechos = conteudo
        if nome.startswith("tests/"):
            trechos = trechos.replace(b":senha-ficticia@", b":***@").replace(b":senha@", b":***@")
        if any(padrao.search(trechos) for padrao in PADROES) or any(segredo in conteudo for segredo in segredos):
            suspeitos.append(nome)
    if suspeitos:
        raise SystemExit("Revisão necessária antes do push. Arquivos: " + ", ".join(suspeitos))
    print(f"Conferidos {len([n for n in arquivos if n])} arquivos preparados; nenhum segredo detectado pelos critérios utilizados.")


if __name__ == "__main__":
    principal()
