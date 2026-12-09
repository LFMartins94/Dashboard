"""Gera um hash para ser configurado manualmente nos segredos do aplicativo."""
from getpass import getpass

from contaview_v2.servicos.senhas import gerar_hash_senha


def principal():
    senha = getpass("Nova senha: ")
    confirmacao = getpass("Confirme a senha: ")
    if senha != confirmacao or len(senha) < 12:
        raise SystemExit("As senhas devem ser iguais e ter pelo menos 12 caracteres.")
    print("Configure APP_SENHA_HASH como o hash abaixo nos segredos do aplicativo:")
    print(gerar_hash_senha(senha))


if __name__ == "__main__":
    principal()
