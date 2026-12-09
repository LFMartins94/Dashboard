"""Provisionamento explícito do papel restrito de leitura do Assistente."""
import base64
import hashlib
import hmac
import os

from psycopg import sql

COLUNAS = {
    "importacoes": ("id", "empresa_id", "status"),
    "lancamentos": ("id", "importacao_id", "linha_origem", "data", "conta_contabil", "valor_centavos", "tipo", "historico", "filial"),
    "revisoes_pares": ("importacao_id", "debito_id", "credito_id"),
    "revisoes_auditoria": ("id", "importacao_id", "lancamento_id", "tipo", "estado"),
}


def gerar_verificador_senha(senha):
    """Gera SCRAM sem enviar a senha em texto puro em comandos SQL."""
    if not isinstance(senha, str) or len(senha) < 32 or not senha.isascii():
        raise ValueError("A senha gerada deve ser ASCII e conter ao menos 32 caracteres.")
    sal = os.urandom(16)
    derivada = hashlib.pbkdf2_hmac("sha256", senha.encode("ascii"), sal, 4096)
    cliente = hmac.new(derivada, b"Client Key", "sha256").digest()
    servidor = hmac.new(derivada, b"Server Key", "sha256").digest()
    codificar = lambda valor: base64.b64encode(valor).decode("ascii")
    return "SCRAM-SHA-256$4096:" + codificar(sal) + "$" + codificar(hashlib.sha256(cliente).digest()) + ":" + codificar(servidor)


def configurar_papel(conexao, esquema, papel, senha_verificador):
    """Chamador controla transação; aceita apenas nomes dos ambientes de teste."""
    if (esquema, papel) not in {("contaview_v2", "cv2_assistente_teste"),
                               ("contaview_v2_staging", "contaview_v2_staging_leitor")}:
        raise ValueError("Destino de teste não autorizado.")
    if not senha_verificador.startswith("SCRAM-SHA-256$"):
        raise ValueError("Informe um verificador SCRAM válido.")
    if conexao.execute("SELECT EXISTS (SELECT 1 FROM pg_roles WHERE rolname=%s)", (papel,)).fetchone()[0]:
        raise ValueError("Papel já existe; não alterar senha nem permissões automaticamente.")
    conexao.execute(sql.SQL("CREATE ROLE {} LOGIN NOINHERIT NOCREATEDB NOCREATEROLE NOBYPASSRLS PASSWORD {}").format(
        sql.Identifier(papel), sql.Literal(senha_verificador)))
    conexao.execute(sql.SQL("ALTER ROLE {} SET default_transaction_read_only = on").format(sql.Identifier(papel)))
    conexao.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(sql.Identifier(esquema), sql.Identifier(papel)))
    for tabela, colunas in COLUNAS.items():
        alvo = sql.Identifier(esquema, tabela)
        conexao.execute(sql.SQL("GRANT SELECT ({}) ON {} TO {}").format(
            sql.SQL(", ").join(map(sql.Identifier, colunas)), alvo, sql.Identifier(papel)))
        conexao.execute(sql.SQL("CREATE POLICY {} ON {} FOR SELECT TO {} USING (true)").format(
            sql.Identifier("leitura_assistente"), alvo, sql.Identifier(papel)))
