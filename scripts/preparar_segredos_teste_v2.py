"""Prepara arquivos locais ignorados para configuração manual do Streamlit de teste."""
from pathlib import Path
import json
import secrets

from dotenv import dotenv_values
from contaview_v2.servicos.senhas import gerar_hash_senha

RAIZ = Path(__file__).resolve().parents[1]
SEGREDOS = RAIZ / ".env.staging.cloud_manual"
SENHA = RAIZ / ".env.staging.senha_teste"


def principal():
    if SEGREDOS.exists() or SENHA.exists():
        raise SystemExit("Arquivos de teste já existem e não serão sobrescritos.")
    chave = dotenv_values(RAIZ / ".env").get("OPENAI_API_KEY")
    leitura = dotenv_values(RAIZ / ".env.staging.assistente").get("CONTAVIEW_V2_STAGING_LEITURA_URL")
    if not chave or not leitura:
        raise SystemExit("Chave de IA ou URL de leitura de staging ausente.")
    senha = secrets.token_urlsafe(24)
    dados = {"APP_SENHA_HASH": gerar_hash_senha(senha), "OPENAI_API_KEY": chave,
             "CONTAVIEW_V2_STAGING_LEITURA_URL": leitura}
    with SENHA.open("x", encoding="utf-8") as arquivo:
        arquivo.write("APP_SENHA_TESTE=" + senha + "\n")
    with SEGREDOS.open("x", encoding="utf-8") as arquivo:
        for nome, valor in dados.items():
            arquivo.write(nome + " = " + json.dumps(valor, ensure_ascii=False) + "\n")
    print("Arquivos locais de teste preparados; nenhum segredo foi exibido.")


if __name__ == "__main__":
    principal()
