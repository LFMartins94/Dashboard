"""Diagnóstico de conexão para publicação privada e dados fictícios."""
import psycopg
import streamlit as st
from sqlalchemy.engine import make_url

st.set_page_config(page_title="Diagnóstico ContaView", layout="centered")
st.title("Diagnóstico do ambiente de testes")
st.info("Este diagnóstico consulta apenas o ambiente de testes com dados fictícios.")

if st.button("Verificar conexão"):
    try:
        url = make_url(st.secrets["CONTAVIEW_V2_STAGING_URL"])
        if (url.username != "contaview_v2_staging_app.ylxdlhthcocznmwajbfy"
                or not url.host or not url.host.endswith(".pooler.supabase.com")
                or url.database != "postgres" or url.port not in (5432, 6543)):
            raise ValueError("Destino de staging inválido.")
        with psycopg.connect(host=url.host, port=url.port, user=url.username,
                             password=url.password, dbname=url.database,
                             sslmode="require", connect_timeout=15,
                             prepare_threshold=None) as conexao:
            antigo, staging = conexao.execute("SELECT has_schema_privilege(current_user,'public','USAGE'), has_schema_privilege(current_user,'contaview_v2_staging','USAGE')").fetchone()
            if antigo or not staging:
                raise ValueError("Isolamento do ambiente não confirmado.")
            conexao.execute("SELECT count(*) FROM contaview_v2_staging.empresas").fetchone()
        st.success("Conexão e isolamento do ambiente de testes confirmados.")
    except Exception:
        st.error("Não foi possível confirmar a conexão com o ambiente de testes. Verifique os segredos e as permissões no servidor.")
