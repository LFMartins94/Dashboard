"""Login de senha única com bloqueio persistente e atômico no PostgreSQL."""
from datetime import timedelta

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import Engine

from contaview_v2.adaptadores.tabelas import tentativas_login
from contaview_v2.servicos.senhas import verificar_senha


def autenticar(motor: Engine, senha: str, hash_armazenado: str) -> bool:
    """Retorna resultado genérico; indisponibilidade do banco impede autenticação."""
    with motor.begin() as conexao:
        conexao.execute(insert(tentativas_login).values(chave=1, falhas=0).on_conflict_do_nothing())
        registro = conexao.execute(select(tentativas_login).where(
            tentativas_login.c.chave == 1).with_for_update()).one()
        agora = conexao.execute(select(func.clock_timestamp())).scalar_one()
        if registro.bloqueado_ate is not None and registro.bloqueado_ate > agora:
            return False
        falhas = registro.falhas if registro.bloqueado_ate is None else 0
        if verificar_senha(senha, hash_armazenado):
            conexao.execute(update(tentativas_login).where(tentativas_login.c.chave == 1).values(
                falhas=0, bloqueado_ate=None))
            return True
        falhas += 1
        conexao.execute(update(tentativas_login).where(tentativas_login.c.chave == 1).values(
            falhas=falhas, bloqueado_ate=agora + timedelta(minutes=15) if falhas >= 5 else None))
        return False
