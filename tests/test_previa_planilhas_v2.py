"""Exercita a leitura em memória e a rastreabilidade da prévia."""
from io import BytesIO
from pathlib import Path
import unittest

from openpyxl import Workbook

from contaview_v2.servicos.planilhas import conferir, inspecionar, preparar_lancamentos, sugerir_em_cascata, valor_exato


class PreviaPlanilhasV2Test(unittest.TestCase):
    def test_csv_e_xlsx_preservam_linha_de_origem(self):
        livro = Workbook()
        aba = livro.active
        aba.append(["Data", "Valor", "Histórico"])
        aba.append(["20/11/2026", "10,00", "Exemplo fictício"])
        saida = BytesIO()
        livro.save(saida)
        for nome, conteudo in (("dados.csv", "Data;Valor;Histórico\n20/11/2026;10,00;Exemplo fictício\n".encode()),
                               ("dados.xlsx", saida.getvalue())):
            with self.subTest(nome=nome):
                resultado = inspecionar(nome, conteudo)
                self.assertTrue(resultado["sucesso"])
                self.assertEqual(resultado["abas"][0]["linhas"][0]["numero_linha"], 2)

    def test_formato_invalido_e_vazio(self):
        self.assertFalse(inspecionar("dados.txt", b"texto")["sucesso"])
        self.assertFalse(inspecionar("dados.csv", b"")["sucesso"])

    def test_cabecalhos_duplicados_nao_sobrescrevem_celulas(self):
        resultado = inspecionar("a.csv", b"Data;Valor;Valor;Valor (2)\n20/11/2026;1;2;3\n")
        aba = resultado["abas"][0]
        self.assertEqual(len(aba["cabecalhos"]), len(set(aba["cabecalhos"])))
        self.assertEqual(list(aba["linhas"][0]["valores"].values()), ["20/11/2026", "1", "2", "3"])

    def test_xls_xml_legado(self):
        conteudo = b'''<?xml version="1.0"?><Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet" xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet"><Worksheet ss:Name="Dados"><Table><Row><Cell><Data ss:Type="String">Data</Data></Cell><Cell><Data ss:Type="String">Valor</Data></Cell></Row><Row><Cell><Data ss:Type="String">20/11/2026</Data></Cell><Cell><Data ss:Type="String">10,00</Data></Cell></Row></Table></Worksheet></Workbook>'''
        resultado = inspecionar("dados.xls", conteudo)
        self.assertTrue(resultado["sucesso"])
        self.assertEqual(resultado["abas"][0]["linhas"][0]["numero_linha"], 2)

    def test_xls_binario_ficticio(self):
        caminho = Path(__file__).parent / "fixtures" / "aceitacao" / "planilha_ficticia.xls"
        resultado = inspecionar("planilha_ficticia.xls", caminho.read_bytes())
        self.assertTrue(resultado["sucesso"])
        self.assertEqual(resultado["abas"][0]["linhas"][0]["numero_linha"], 2)

    def test_data_ambigua_exige_competencia_e_mapeamento_unico(self):
        resultado = inspecionar("dados.csv", "Data;Valor;Conta;Tipo\n05/06/2026;10,00;1.1;D\n".encode())
        aba = resultado["abas"][0]
        mapa = {"data": "Data", "valor": "Valor", "conta_contabil": "Conta", "tipo": "Tipo"}
        self.assertEqual(conferir(aba, mapa, None)[0]["status"], "pendente")
        self.assertEqual(conferir(aba, mapa, "2026-06")[0]["data"].isoformat(), "2026-06-05")
        with self.assertRaises(ValueError):
            conferir(aba, {**mapa, "tipo": "Conta"}, None)

    def test_valores_nao_sao_arredondados(self):
        self.assertEqual(str(valor_exato("1.234,56")), "1234.56")
        for valor in ("0,001", "1.234", "-10,00", "texto"):
            self.assertIsNone(valor_exato(valor))
        aba = inspecionar("dados.csv", b"Data;Valor;Conta;Tipo\n20/11/2026;0,001;1.1;D\n")["abas"][0]
        mapa = {"data": "Data", "valor": "Valor", "conta_contabil": "Conta", "tipo": "Tipo"}
        with self.assertRaises(ValueError):
            preparar_lancamentos("dados.csv", aba, mapa, "2026-11")

    def test_cascata_de_sugestoes(self):
        livro = Workbook()
        folha = livro.active
        folha.append(["Data;Valor;Conta;Tipo"])
        folha.append(["20/11/2026;10,00;1.1;D"])
        saida = BytesIO()
        livro.save(saida)
        delimitado = inspecionar("a.xlsx", saida.getvalue())["abas"][0]
        nomeado = inspecionar("a.csv", b"Data;Valor;Conta;Tipo\n20/11/2026;10,00;1.1;D\n")["abas"][0]
        posicional = inspecionar("a.csv", b"20/11/2026;10,00;1.1;D\n21/11/2026;20,00;1.2;C\n")["abas"][0]
        similar = {"cabecalhos": ["data", "quantia"], "linha_cabecalho": 1, "linhas": [], "celula_delimitada": False}
        self.assertEqual(sugerir_em_cascata(delimitado)[0], "delimitado em célula")
        self.assertEqual(sugerir_em_cascata(nomeado)[0], "cabeçalho nomeado")
        self.assertEqual(sugerir_em_cascata(posicional)[0], "posicional")
        self.assertEqual(sugerir_em_cascata(similar)[0], "mapeamento por similaridade")

    def test_debito_credito_em_colunas_separadas(self):
        arquivo = b"Data;Conta;Debito;Credito\n20/11/2026;1.1;15,32;0\n21/11/2026;1.2;0;15,32\n"
        aba = inspecionar("a.csv", arquivo)["abas"][0]
        mapa = {"data": "Data", "conta_contabil": "Conta", "debito": "Debito", "credito": "Credito"}
        itens = preparar_lancamentos("a.csv", aba, mapa, "2026-11")
        self.assertEqual([(x.tipo, x.valor_centavos) for x in itens], [("D", 1532), ("C", 1532)])
        self.assertEqual(itens[0].dados_originais["colunas"]["Debito"], "15,32")
        com_dois = inspecionar("b.csv", b"Data;Conta;Debito;Credito\n20/11/2026;1.1;10,00;5,00\n")["abas"][0]
        with self.assertRaises(ValueError):
            preparar_lancamentos("b.csv", com_dois, mapa, "2026-11")

    def test_importacao_dos_tres_arquivos_de_aceite(self):
        pasta = Path(__file__).parent / "fixtures" / "aceitacao"
        for nome in ("cap_anonimizada_colunas.csv", "cap_anonimizada_delimitada.xlsx", "cap_anonimizada_multiplas_abas.xlsx"):
            with self.subTest(nome=nome):
                arquivo = pasta / nome
                if "multiplas" in nome:
                    resultado = inspecionar(nome, arquivo.read_bytes(), 1, "Movimentos")
                    aba = next(a for a in resultado["abas"] if a["nome"] == "Movimentos")
                    mapa = {"data": "Dia", "valor": "Montante", "conta_contabil": "Conta", "tipo": "Natureza", "descricao": "Memo", "filial": "Unidade"}
                else:
                    aba = inspecionar(nome, arquivo.read_bytes())["abas"][0]
                    _, mapa = sugerir_em_cascata(aba)
                itens = preparar_lancamentos(nome, aba, mapa, "2026-05")
                self.assertEqual(len(itens), 42)
                self.assertEqual(sum(x.valor_centavos for x in itens if x.tipo == "D"), 1124372)
                self.assertEqual(sum(x.valor_centavos for x in itens if x.tipo == "C"), 1124372)

    def test_duplicidade_exige_aceitacao_explicita(self):
        conteudo = b"Data;Valor;Conta;Tipo\n20/11/2026;10,00;1.1;D\n20/11/2026;10,00;1.1;D\n"
        aba = inspecionar("a.csv", conteudo)["abas"][0]
        mapa = {"data": "Data", "valor": "Valor", "conta_contabil": "Conta", "tipo": "Tipo"}
        with self.assertRaises(ValueError):
            preparar_lancamentos("a.csv", aba, mapa, "2026-11")
        itens = preparar_lancamentos("a.csv", aba, mapa, "2026-11", True)
        self.assertTrue(all(x.dados_originais["duplicidade_confirmada"] for x in itens))
