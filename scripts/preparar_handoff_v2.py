"""Prepara uma cópia isolada para continuidade, sem copiar segredos ou dados locais."""
from pathlib import Path
import shutil
import subprocess

RAIZ = Path(__file__).resolve().parents[1]
DESTINO = RAIZ / "temp" / "handoff_contaview_v2"


def principal():
    if not (DESTINO / ".git").exists():
        raise SystemExit("Checkout isolado não encontrado.")
    rastreados = subprocess.check_output(["git", "ls-files", "-z"], cwd=DESTINO).decode("utf-8").split("\0")
    nomes = {nome for nome in rastreados if nome and (RAIZ / nome).is_file()}
    for diretorio in ("contaview_v2",):
        nomes.update(p.relative_to(RAIZ).as_posix() for p in (RAIZ / diretorio).rglob("*")
                     if p.is_file() and "__pycache__" not in p.parts and p.suffix in {".py", ".ini"})
    nomes.update(p.relative_to(RAIZ).as_posix() for p in (RAIZ / "tests").glob("*v2*.py"))
    nomes.update(p.relative_to(RAIZ).as_posix() for p in (RAIZ / "scripts").glob("*v2.py"))
    # Somente fixtures explicitamente rotuladas como anônimas ou fictícias.
    fixtures = RAIZ / "tests" / "fixtures" / "aceitacao"
    nomes.update(p.relative_to(RAIZ).as_posix() for p in fixtures.iterdir()
                 if p.is_file() and ("anonimizada" in p.name or "ficticia" in p.name or p.name == "manifesto.json"))
    nomes.update({"AGENTS.md", "faltando.md", ".gitignore", ".dockerignore", ".env.example"})
    for nome in sorted(nomes):
        origem, destino = RAIZ / nome, DESTINO / nome
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(origem, destino)
    print(f"Preparados {len(nomes)} arquivos de projeto no checkout isolado.")


if __name__ == "__main__":
    principal()
