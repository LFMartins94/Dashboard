"""Fábrica de conexões sem inicialização ou mudanças de esquema implícitas."""

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.pool import NullPool

from contaview_v2.adaptadores.configuracao import ConfiguracaoBanco


def criar_motor(configuracao: ConfiguracaoBanco) -> Engine:
    url = configuracao.database_url.get_secret_value()
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://"):]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    opcoes = {"pool_pre_ping": True}
    if configuracao.ambiente in {"producao", "staging"}:
        opcoes["poolclass"] = NullPool
        opcoes["use_native_hstore"] = False
    if configuracao.ambiente == "staging":
        opcoes["execution_options"] = {"schema_translate_map": {"contaview_v2": "contaview_v2_staging"}}
        opcoes["connect_args"] = {"prepare_threshold": None, "connect_timeout": 15}
    return create_engine(url, **opcoes)
