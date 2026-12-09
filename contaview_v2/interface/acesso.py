"""Barreira de acesso para a aplicação Streamlit; sem acesso de produção implícito."""
from datetime import datetime, timedelta, timezone

import streamlit as st
from sqlalchemy.engine import make_url

from contaview_v2.adaptadores.banco import criar_motor
from contaview_v2.adaptadores.configuracao import ConfiguracaoBanco
from contaview_v2.servicos.acesso import autenticar

_INATIVIDADE = timedelta(hours=8)


def exigir_login() -> None:
    agora = datetime.now(timezone.utc)
    ultimo = st.session_state.get("v2_ultimo_acesso")
    if st.session_state.get("v2_autenticado") and ultimo and agora - ultimo < _INATIVIDADE:
        st.session_state["v2_ultimo_acesso"] = agora
        if st.sidebar.button("Sair"):
            st.session_state.clear()
            st.rerun()
        return
    if st.session_state.get("v2_autenticado"):
        st.session_state.clear()
    st.session_state.pop("v2_autenticado", None)
    st.session_state.pop("v2_ultimo_acesso", None)
    st.title("Acesso ao ContaView")
    with st.form("v2_login"):
        senha = st.text_input("Senha", type="password", max_chars=1024)
        enviado = st.form_submit_button("Entrar")
    if enviado:
        motor = None
        try:
            hash_senha = st.secrets["APP_SENHA_HASH"]
            endereco = st.secrets["CONTAVIEW_V2_STAGING_URL"]
            url = make_url(endereco)
            if (url.username != "contaview_v2_staging_app.ylxdlhthcocznmwajbfy"
                    or not url.host or not url.host.endswith(".pooler.supabase.com")
                    or url.database != "postgres"):
                raise ValueError("Configuração de staging inválida.")
            configuracao = ConfiguracaoBanco(ambiente="staging", database_url=endereco)
            motor = criar_motor(configuracao)
            sucesso = autenticar(motor, senha, hash_senha)
        except Exception:
            st.error("Não foi possível verificar o acesso. Tente novamente mais tarde.")
        else:
            if sucesso:
                st.session_state["v2_autenticado"] = True
                st.session_state["v2_ultimo_acesso"] = datetime.now(timezone.utc)
                st.rerun()
            st.error("Não foi possível entrar. Verifique a senha ou tente novamente mais tarde.")
        finally:
            if motor is not None:
                motor.dispose()
    st.stop()
