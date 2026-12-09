"""Gera um relatório de conferência em memória para um lote já validado."""
from datetime import date, datetime
from decimal import Decimal
from io import BytesIO

import xlsxwriter

from contaview_v2.servicos.conferencia import TIPOS_AUDITORIA


def gerar_excel_conferencia(empresa, lote, linhas, resultado, ocorrencias, historico):
    """Recebe somente dados obtidos para a empresa e importação confirmada."""
    limite_linhas = 1048575  # Excel comporta 1.048.576 linhas, incluindo o cabeçalho.
    total_conciliacao = sum(len(resultado[chave]) for chave in
                            ("pares", "revisados", "sugestoes", "sem_par", "ambiguos"))
    if max(len(linhas), len(ocorrencias), total_conciliacao) > limite_linhas:
        raise ValueError("O relatório excede o limite de linhas do Excel.")
    saida = BytesIO()
    livro = xlsxwriter.Workbook(saida, {"in_memory": True, "strings_to_formulas": False, "strings_to_urls": False})
    cabecalho = livro.add_format({"bold": True, "bg_color": "#E4EBF0", "text_wrap": True})
    data = livro.add_format({"num_format": "dd/mm/yyyy"})
    dinheiro = livro.add_format({"num_format": '"R$" #,##0.00'})

    def texto(aba, linha, coluna, valor):
        # write_string preserva conteúdo literal, inclusive valores iniciados por =, +, - ou @.
        conteudo = str(valor if valor is not None else "")
        if len(conteudo) > 32767:
            raise ValueError("Um texto excede o limite de células do Excel.")
        aba.write_string(linha, coluna, conteudo)

    def valor(aba, linha, coluna, centavos):
        if not isinstance(centavos, int) or centavos < 0:
            raise ValueError("Valor monetário inválido para exportação.")
        if len(str(centavos)) <= 15:
            aba.write_number(linha, coluna, float(Decimal(centavos) / 100), dinheiro)
        else:
            texto(aba, linha, coluna, f"R$ {centavos // 100:,}".replace(",", ".") + f",{centavos % 100:02d}")

    def data_celula(aba, linha, coluna, dia):
        if isinstance(dia, (date, datetime)) and dia.year >= 1900:
            aba.write_datetime(linha, coluna, dia, data)
        elif isinstance(dia, (date, datetime)):
            texto(aba, linha, coluna, dia.strftime("%d/%m/%Y"))
        else:
            raise ValueError("Data inválida para exportação.")

    def tabela(nome, colunas):
        aba = livro.add_worksheet(nome)
        aba.freeze_panes(1, 0)
        for i, (titulo, largura) in enumerate(colunas):
            aba.write_string(0, i, titulo, cabecalho)
            aba.set_column(i, i, largura)
        return aba

    resumo = livro.add_worksheet("Resumo")
    resumo.set_column(0, 0, 30)
    resumo.set_column(1, 1, 48)
    texto(resumo, 0, 0, "Conferência e auditoria")
    campos = [("Empresa", empresa), ("Competência", lote["competencia"][5:7] + "/" + lote["competencia"][:4]),
              ("Arquivo de origem", lote["arquivo"]), ("Aba de origem", lote["aba"]),
              ("Lançamentos", len(linhas)), ("Pares automáticos", len(resultado["pares"])),
              ("Pares confirmados manualmente", len(resultado["revisados"])),
              ("Sugestões pendentes", len(resultado["sugestoes"])),
              ("Lançamentos sem par", len(resultado["sem_par"])),
              ("Lançamentos ambíguos", len(resultado["ambiguos"])), ("Ocorrências atuais", len(ocorrencias))]
    for i, (titulo, conteudo) in enumerate(campos, 2):
        resumo.write_string(i, 0, titulo, cabecalho)
        if isinstance(conteudo, int):
            resumo.write_number(i, 1, conteudo)
        else:
            texto(resumo, i, 1, conteudo)
    texto(resumo, len(campos) + 3, 0, "Ocorrências são indicativos para revisão, não prova de irregularidade.")

    movimentos = tabela("Lançamentos", [("Linha de origem", 17), ("Data", 13), ("Conta contábil", 22),
        ("Tipo", 10), ("Valor", 20), ("Histórico", 48), ("Filial", 20)])
    for i, item in enumerate(linhas, 1):
        movimentos.write_number(i, 0, item["linha_origem"])
        data_celula(movimentos, i, 1, item["data"])
        texto(movimentos, i, 2, item["conta_contabil"])
        texto(movimentos, i, 3, item["tipo"])
        valor(movimentos, i, 4, item["valor_centavos"])
        texto(movimentos, i, 5, item["historico"])
        texto(movimentos, i, 6, item["filial"])
    movimentos.autofilter(0, 0, len(linhas), 6)

    conciliacao = tabela("Conciliação", [("Situação", 30), ("Linha débito", 16), ("Linha crédito", 16),
        ("Data", 13), ("Valor", 20), ("Conta débito", 22), ("Conta crédito", 22), ("Filial", 20)])
    numero = 1
    for chave, situacao in (("pares", "Par automático"), ("revisados", "Confirmado manualmente"),
                            ("sugestoes", "Sugestão pendente")):
        for par in resultado[chave]:
            debito, credito = par["debito"], par["credito"]
            texto(conciliacao, numero, 0, situacao)
            conciliacao.write_number(numero, 1, debito["linha_origem"])
            conciliacao.write_number(numero, 2, credito["linha_origem"])
            data_celula(conciliacao, numero, 3, debito["data"])
            valor(conciliacao, numero, 4, debito["valor_centavos"])
            texto(conciliacao, numero, 5, debito["conta_contabil"])
            texto(conciliacao, numero, 6, credito["conta_contabil"])
            texto(conciliacao, numero, 7, debito["filial"])
            numero += 1
    for chave, situacao in (("sem_par", "Sem par"), ("ambiguos", "Ambíguo — revisão manual")):
        for item in resultado[chave]:
            texto(conciliacao, numero, 0, situacao)
            coluna = 1 if item["tipo"] == "D" else 2
            conciliacao.write_number(numero, coluna, item["linha_origem"])
            data_celula(conciliacao, numero, 3, item["data"])
            valor(conciliacao, numero, 4, item["valor_centavos"])
            texto(conciliacao, numero, 5 if item["tipo"] == "D" else 6, item["conta_contabil"])
            texto(conciliacao, numero, 7, item["filial"])
            numero += 1
    conciliacao.autofilter(0, 0, numero - 1, 7)

    auditoria = tabela("Auditoria", [("Ocorrência", 29), ("Revisão", 14), ("Linha de origem", 17),
        ("Data", 13), ("Conta contábil", 22), ("Tipo", 10), ("Valor", 20), ("Histórico", 48), ("Observação", 48)])
    estados = {}
    for evento in historico:
        estados.setdefault((evento["lancamento_id"], evento["tipo"]), evento)
    for i, ocorrencia in enumerate(ocorrencias, 1):
        item = ocorrencia["linha"]
        evento = estados.get((item["id"], TIPOS_AUDITORIA[ocorrencia["tipo"]]), {})
        texto(auditoria, i, 0, ocorrencia["tipo"])
        texto(auditoria, i, 1, "Revisada" if evento.get("estado") == "revisada" else "Pendente")
        auditoria.write_number(i, 2, item["linha_origem"])
        data_celula(auditoria, i, 3, item["data"])
        texto(auditoria, i, 4, item["conta_contabil"])
        texto(auditoria, i, 5, item["tipo"])
        valor(auditoria, i, 6, item["valor_centavos"])
        texto(auditoria, i, 7, item["historico"])
        texto(auditoria, i, 8, evento.get("observacao", ""))
    auditoria.autofilter(0, 0, len(ocorrencias), 8)
    livro.close()
    return saida.getvalue()
