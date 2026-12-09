"""Teste isolado de conectividade: envio de arquivo e download de Excel."""

from io import BytesIO

import streamlit as st
from openpyxl import Workbook


st.title("Teste de acesso ao ContaView")
st.info("Use somente um arquivo fictício, sem dados de clientes.")
arquivo = st.file_uploader("Selecione um arquivo de teste", type=["csv", "xls", "xlsx"])

if arquivo is not None:
    conteudo = arquivo.getvalue()
    st.success(f"Arquivo recebido: {arquivo.name} ({len(conteudo)} bytes).")
    livro = Workbook()
    planilha = livro.active
    planilha.title = "Teste"
    planilha.append(["Resultado", "Arquivo recebido", "Tamanho em bytes"])
    planilha.append(["Envio concluído", arquivo.name, len(conteudo)])
    saida = BytesIO()
    livro.save(saida)
    st.download_button(
        "Baixar Excel de teste",
        data=saida.getvalue(),
        file_name="teste_contaview.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
