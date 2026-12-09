"""Prepara somente os arquivos públicos do código para o repositório privado de teste."""
from pathlib import Path
import re
import shutil

RAIZ = Path(__file__).resolve().parents[1]
DESTINO = RAIZ / "temp" / "deploy_contaview_v2"
ARQUIVOS = [
    "contaview/__init__.py", "contaview/logic/__init__.py", "contaview/logic/database.py",
    "contaview/logic/importacao.py", "contaview/logic/parsers.py",
    "contaview/logic/leitor_xml_legado.py", "contaview/logic/mapeamento_colunas.py",
    "contaview_v2/__init__.py", "contaview_v2/streamlit_app.py",
    "contaview_v2/adaptadores/__init__.py", "contaview_v2/adaptadores/banco.py",
    "contaview_v2/adaptadores/configuracao.py", "contaview_v2/adaptadores/tabelas.py",
    "contaview_v2/adaptadores/repositorio.py", "contaview_v2/adaptadores/repositorio_assistente.py",
    "contaview_v2/dominio/__init__.py", "contaview_v2/dominio/modelos.py",
    "contaview_v2/interface/__init__.py", "contaview_v2/interface/acesso.py",
    "contaview_v2/servicos/__init__.py", "contaview_v2/servicos/acesso.py",
    "contaview_v2/servicos/senhas.py", "contaview_v2/servicos/planilhas.py",
    "contaview_v2/servicos/conferencia.py", "contaview_v2/servicos/exportacao.py",
    "contaview_v2/servicos/assistente.py",
]
REQUISITOS = """streamlit==1.67.0
pandas==3.0.5
openpyxl==3.1.5
psycopg[binary]==3.2.13
SQLAlchemy==2.0.54
argon2-cffi==25.1.0
openai==3.14.1
rapidfuzz==3.14.6
pydantic==2.13.5
xlrd==2.0.2
XlsxWriter==3.2.9
python-dotenv==1.2.3
"""


def principal():
    if not (DESTINO / ".git").is_dir() or not (DESTINO / "streamlit_app.py").is_file():
        raise SystemExit("Checkout privado de teste não está disponível.")
    padroes = (re.compile(r"sk-proj-[A-Za-z0-9_-]{20,}"),
               re.compile(r"postgres(?:ql)?(?:\+psycopg)?://[^\s\"']+:[^\s\"'*]+@"))
    suspeitos = [nome for nome in ARQUIVOS if any(p.search((RAIZ / nome).read_text(encoding="utf-8")) for p in padroes)]
    if suspeitos:
        raise SystemExit("Padrões de credenciais detectados; publicação bloqueada. Arquivos: " + ", ".join(suspeitos))
    for nome in ARQUIVOS:
        origem, destino = RAIZ / nome, DESTINO / nome
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(origem, destino)
    (DESTINO / "pages" / "contaview_v2_teste.py").write_text(
        '"""ContaView v2 — apenas staging com dados fictícios."""\nimport runpy\n\nrunpy.run_module("contaview_v2.streamlit_app", run_name="__main__")\n', encoding="utf-8")
    (DESTINO / "requirements.txt").write_text(REQUISITOS, encoding="utf-8")
    (DESTINO / ".gitignore").write_text("__pycache__/\n*.py[cod]\n.env\n.env.*\n.streamlit/secrets.toml\n", encoding="utf-8")
    print(f"Preparados {len(ARQUIVOS)} arquivos de código e uma página de teste.")


if __name__ == "__main__":
    principal()
