"""Valida o arquivo entregue à contadora com dados exclusivamente fictícios."""
import unittest
from datetime import date
from io import BytesIO

from openpyxl import load_workbook

from contaview_v2.servicos.conferencia import auditar, conciliar
from contaview_v2.servicos.exportacao import gerar_excel_conferencia


class ExportacaoV2Test(unittest.TestCase):
    def test_exporta_conferencia_e_estado_atual_sem_ids_ou_formulas(self):
        base = {"data": date(2026, 5, 1), "conta_contabil": "001.02", "valor_centavos": 12345,
                "filial": "Matriz", "dados_originais": {"segredo": "não exportar"}}
        linhas = [{**base, "id": 101, "linha_origem": 2, "tipo": "D", "historico": "Igual"},
                  {**base, "id": 102, "linha_origem": 3, "tipo": "C", "historico": "Igual"},
                  {**base, "id": 103, "linha_origem": 4, "tipo": "D", "historico": "=1+1", "valor_centavos": 25000},
                  {**base, "id": 104, "linha_origem": 5, "tipo": "D", "historico": "", "valor_centavos": 999}]
        resultado = conciliar(linhas)
        ocorrencias = auditar(linhas, resultado)
        historico = [{"lancamento_id": 104, "tipo": "historico_vazio", "estado": "pendente", "observacao": "Reaberto"},
                     {"lancamento_id": 104, "tipo": "historico_vazio", "estado": "revisada", "observacao": "Anterior"}]
        lote = {"competencia": "2026-05", "arquivo": "=origem.xlsx", "aba": "Dados"}
        arquivo = gerar_excel_conferencia("Empresa fictícia", lote, linhas, resultado, ocorrencias, historico)
        planilha = load_workbook(BytesIO(arquivo))
        self.assertEqual(planilha.sheetnames, ["Resumo", "Lançamentos", "Conciliação", "Auditoria"])
        self.assertEqual(planilha["Resumo"]["B3"].value, "Empresa fictícia")
        self.assertEqual(planilha["Resumo"]["B4"].value, "05/2026")
        self.assertEqual(planilha["Resumo"]["B5"].value, "=origem.xlsx")
        self.assertEqual(planilha["Resumo"]["B5"].data_type, "s")
        movimentos = planilha["Lançamentos"]
        self.assertEqual(movimentos["C2"].value, "001.02")
        self.assertEqual(movimentos["E2"].value, 123.45)
        self.assertEqual(movimentos["F4"].value, "=1+1")
        self.assertEqual(movimentos["F4"].data_type, "s")
        self.assertEqual(planilha["Conciliação"]["A2"].value, "Par automático")
        auditoria = list(planilha["Auditoria"].values)
        vazio = next(linha for linha in auditoria if linha[0] == "Histórico vazio")
        self.assertEqual((vazio[1], vazio[2], vazio[8]), ("Pendente", 5, "Reaberto"))
        for aba in planilha:
            for linha in aba:
                for celula in linha:
                    self.assertNotEqual(celula.data_type, "f")
                    self.assertNotIn("não exportar", str(celula.value))
                    self.assertNotIn(str(celula.value), ("id", "empresa_id", "dados_originais"))

    def test_preserva_centavos_que_superam_precisao_numerica_do_excel(self):
        item = {"id": 1, "linha_origem": 2, "data": date(2026, 5, 1), "conta_contabil": "1",
                "valor_centavos": 1234567890123456, "tipo": "D", "historico": "Teste", "filial": ""}
        resultado = conciliar([item])
        conteudo = gerar_excel_conferencia("Empresa", {"competencia": "2026-05", "arquivo": "a.csv", "aba": "Dados"},
                                           [item], resultado, auditar([item], resultado), [])
        planilha = load_workbook(BytesIO(conteudo))
        self.assertEqual(planilha["Lançamentos"]["E2"].value, "R$ 12.345.678.901.234,56")
        self.assertEqual(planilha["Conciliação"]["E2"].value, "R$ 12.345.678.901.234,56")

    def test_sugestoes_e_pares_manuais_nao_sao_confundidos(self):
        base = {"data": date(2026, 5, 1), "conta_contabil": "1", "valor_centavos": 100,
                "filial": "", "historico": "teste"}
        itens = [{**base, "id": i, "linha_origem": i + 1, "tipo": tipo}
                 for i, tipo in [(1, "D"), (2, "C"), (3, "D"), (4, "C")]]
        resultado = {"pares": [], "revisados": [{"debito": itens[0], "credito": itens[1]}],
                     "sugestoes": [{"debito": itens[2], "credito": itens[3]}], "sem_par": [], "ambiguos": []}
        ocorrencias = [{"tipo": "Par sugerido para revisão", "linha": itens[2]}]
        historico = [{"lancamento_id": 3, "tipo": "sugestao", "estado": "revisada", "observacao": "Conferido"}]
        conteudo = gerar_excel_conferencia("Empresa", {"competencia": "2026-05", "arquivo": "a.csv", "aba": "Dados"},
                                           itens, resultado, ocorrencias, historico)
        planilha = load_workbook(BytesIO(conteudo))
        self.assertEqual(planilha["Conciliação"]["A2"].value, "Confirmado manualmente")
        self.assertEqual(planilha["Conciliação"]["A3"].value, "Sugestão pendente")
        self.assertEqual(planilha["Auditoria"]["B2"].value, "Revisada")
        self.assertEqual(planilha["Auditoria"]["I2"].value, "Conferido")

    def test_texto_grande_nao_e_truncado_silenciosamente(self):
        item = {"id": 1, "linha_origem": 2, "data": date(2026, 5, 1), "conta_contabil": "1",
                "valor_centavos": 100, "tipo": "D", "historico": "x" * 32768, "filial": ""}
        resultado = conciliar([item])
        with self.assertRaisesRegex(ValueError, "limite"):
            gerar_excel_conferencia("Empresa", {"competencia": "2026-05", "arquivo": "a.csv", "aba": "Dados"},
                                    [item], resultado, auditar([item], resultado), [])


if __name__ == "__main__":
    unittest.main()
