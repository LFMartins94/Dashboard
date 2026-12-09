"""Cobertura das decisões de conciliação e das ocorrências com valores inteiros."""
from datetime import date
import unittest
from pathlib import Path
from contaview_v2.servicos.conferencia import auditar, conciliar
from contaview_v2.servicos.planilhas import inspecionar, sugerir_em_cascata, preparar_lancamentos


def linha(numero, tipo, valor=100, historico="Pagamento", conta="1.1"):
    return {"id": numero, "linha_origem": numero, "data": date(2026, 5, 1), "tipo": tipo,
            "valor_centavos": valor, "conta_contabil": conta, "historico": historico, "filial": ""}


class ConferenciaV2Test(unittest.TestCase):
    def test_pareamento_unico_e_conservador(self):
        itens = [linha(1, "D"), linha(2, "C"), linha(3, "D", 200), linha(4, "C", 300, "")]
        resultado = conciliar(itens)
        self.assertEqual((len(resultado["pares"]), len(resultado["sem_par"])), (1, 2))
        self.assertEqual(len([x for x in auditar(itens, resultado) if x["tipo"] == "Histórico vazio"]), 1)

    def test_grupos_ambiguos_nao_sao_pareados_arbitrariamente(self):
        itens = [linha(1, "D"), linha(2, "D"), linha(3, "C")]
        resultado = conciliar(itens)
        self.assertEqual(len(resultado["pares"]), 0)
        self.assertEqual(len(resultado["ambiguos"]), 3)
        tipos = [x["tipo"] for x in auditar(itens, resultado)]
        self.assertEqual(tipos.count("Possível duplicidade"), 2)
        self.assertEqual(tipos.count("Conciliação ambígua"), 3)

    def test_historico_vazio_nao_confirma_par(self):
        resultado = conciliar([linha(1, "D", historico=""), linha(2, "C", historico="")])
        self.assertEqual(len(resultado["pares"]), 0)
        self.assertEqual(len(resultado["sugestoes"]), 1)

    def test_revisao_existente_ajusta_resultado_e_valida_origem(self):
        itens = [linha(1, "D", historico="Primeiro"), linha(2, "C", historico="Outro")]
        revisao = {"debito_id": 1, "credito_id": 2}
        resultado = conciliar(itens, [revisao])
        self.assertEqual(len(resultado["revisados"]), 1)
        self.assertEqual(len(resultado["sugestoes"]), 0)
        with self.assertRaises(ValueError):
            conciliar(itens, [{"debito_id": 2, "credito_id": 1}])

    def test_candidato_remanescente_de_grupo_ambiguo_ainda_exige_revisao(self):
        itens = [linha(1, "D"), linha(2, "D"), linha(3, "C"), linha(4, "C")]
        resultado = conciliar(itens, [{"debito_id": 1, "credito_id": 3}])
        self.assertEqual(len(resultado["revisados"]), 1)
        self.assertEqual(len(resultado["pares"]), 0)
        self.assertEqual(len(resultado["sugestoes"]), 1)

    def test_valor_atipico_e_amostra_pequena(self):
        itens = [linha(i, "D", 100) for i in range(1, 15)] + [linha(15, "D", 100000)]
        ocorrencias = auditar(itens, conciliar(itens))
        self.assertEqual([o["linha"]["id"] for o in ocorrencias if o["tipo"] == "Valor atípico"], [15])
        poucos = itens[:2]
        self.assertFalse(any(o["tipo"] == "Valor atípico" for o in auditar(poucos, conciliar(poucos))))

    def test_cap_preserva_sugestoes_sem_aprovacao_automatica(self):
        arquivo = Path(__file__).parent / "fixtures" / "aceitacao" / "cap_anonimizada_colunas.csv"
        aba = inspecionar(arquivo.name, arquivo.read_bytes())["abas"][0]
        _, mapa = sugerir_em_cascata(aba)
        itens = preparar_lancamentos(arquivo.name, aba, mapa, "2026-05")
        linhas = [{**x.model_dump(exclude={"origem"}), "id": i, "linha_origem": x.origem.numero_linha}
                  for i, x in enumerate(itens)]
        resultado = conciliar(linhas)
        self.assertEqual(len(resultado["pares"]), 0)
        self.assertEqual(len(resultado["sugestoes"]), 21)
        self.assertEqual(len(resultado["sem_par"]), 0)
