"""Consultas fictícias, sem acesso externo nem dados pessoais em chamadas ao modelo."""
import json
import unittest
from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock

from contaview_v2.servicos.assistente import PERGUNTAS, consultar_ferramenta, responder
from contaview_v2.adaptadores.repositorio_assistente import criar_repositorio_assistente_staging


def mensagem(content=None, chamadas=None):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content, tool_calls=chamadas))])


def chamada(nome, argumentos="{}"):
    return SimpleNamespace(id="chamada-ficticia", type="function",
                           function=SimpleNamespace(name=nome, arguments=argumentos))


class AssistenteV2Test(unittest.TestCase):
    def setUp(self):
        self.repo = MagicMock()
        self.repo.listar_importacoes_confirmadas.return_value = [{"id": 2}]
        base = {"data": date(2026, 5, 1), "conta_contabil": "conta 123.456.789-00",
                "historico": "Pagamento para Pessoa Sigilosa CPF 123.456.789-00",
                "filial": "Pessoa Sigilosa", "valor_centavos": 15000}
        self.repo.listar_lancamentos.return_value = [
            {**base, "id": 3, "linha_origem": 2, "tipo": "D"},
            {**base, "id": 4, "linha_origem": 3, "tipo": "C"},
        ]
        self.repo.listar_revisoes.return_value = []
        self.repo.historico_auditoria.return_value = []
        self.cliente = MagicMock()

    def test_ferramenta_restringe_empresa_e_importacao_confirmada(self):
        resumo = consultar_ferramenta(self.repo, 1, 2, "resumo_lancamentos")
        self.repo.listar_lancamentos.assert_called_once_with(1, 2, somente_confirmada=True)
        self.assertEqual(resumo["total_debitos"], "R$ 150,00")
        self.assertEqual(resumo["total_creditos"], "R$ 150,00")
        self.assertEqual(resumo["diferenca_debitos_menos_creditos"], "R$ 0,00")
        with self.assertRaises(ValueError):
            consultar_ferramenta(self.repo, 1, 99, "resumo_lancamentos")
        with self.assertRaises(ValueError):
            consultar_ferramenta(self.repo, 1, 2, "executar_sql")
        self.repo.listar_lancamentos.assert_called_once()

    def test_rejeita_conexao_de_escrita_ou_destino_inesperado(self):
        aplicacao = "postgresql://contaview_v2_staging_app.ylxdlhthcocznmwajbfy:senha@teste.pooler.supabase.com:5432/postgres?sslmode=require"
        for url in (aplicacao, None,
                    "postgresql://contaview_v2_staging_leitor.ylxdlhthcocznmwajbfy:senha@outro.pooler.supabase.com:5432/postgres?sslmode=require",
                    "postgresql://contaview_v2_staging_leitor.ylxdlhthcocznmwajbfy:senha@teste.pooler.supabase.com:5432/postgres"):
            with self.assertRaises(ValueError):
                criar_repositorio_assistente_staging(url, aplicacao)

    def test_acesso_expoe_somente_colunas_minimas(self):
        from contaview_v2.adaptadores.acesso_assistente import COLUNAS
        self.assertNotIn("dados_originais", COLUNAS["lancamentos"])
        self.assertNotIn("observacao", COLUNAS["revisoes_auditoria"])
        self.assertNotIn("empresas", COLUNAS)

    def test_modelo_recebe_apenas_agregados_e_nao_dados_identificaveis(self):
        pergunta = next(iter(PERGUNTAS))
        self.cliente.chat.completions.create.side_effect = [
            mensagem(chamadas=[chamada("resumo_lancamentos")]), mensagem(content="Débitos e créditos: R$ 150,00.")]
        resposta, fontes = responder(self.repo, 1, 2, pergunta, None, cliente=self.cliente)
        self.assertIn("150,00", resposta)
        self.assertEqual(fontes["quantidade_lancamentos"], 2)
        requisicoes = self.cliente.chat.completions.create.call_args_list
        serializado = json.dumps([chamada.kwargs for chamada in requisicoes], ensure_ascii=False)
        for sensivel in ("Pessoa Sigilosa", "123.456.789-00", "Pagamento", "conta 123"):
            self.assertNotIn(sensivel, serializado)
        self.assertTrue(all(item.kwargs["store"] is False for item in requisicoes))
        self.assertTrue(all(item.kwargs["reasoning_effort"] == "none" for item in requisicoes))
        self.assertEqual(requisicoes[1].kwargs["tool_choice"], "none")

    def test_rejeita_ferramenta_ou_parametros_manipulados_sem_consultar_dados(self):
        pergunta = next(iter(PERGUNTAS))
        for tentativa in (chamada("executar_sql"), chamada("resumo_lancamentos", '{"empresa_id": 9}'),
                          chamada("resumo_lancamentos", "inválido")):
            self.cliente.chat.completions.create.return_value = mensagem(chamadas=[tentativa])
            with self.assertRaises(ValueError):
                responder(self.repo, 1, 2, pergunta, None, cliente=self.cliente)
        self.repo.listar_lancamentos.assert_not_called()
        with self.assertRaises(ValueError):
            responder(self.repo, 1, 2, "Pergunta livre com nome", None, cliente=self.cliente)

    def test_conciliacao_e_auditoria_refletem_revisoes_sem_enviar_textos(self):
        self.assertEqual(consultar_ferramenta(self.repo, 1, 2, "resumo_conciliacao")["pares_automaticos"], 1)
        self.repo.listar_lancamentos.return_value[0]["historico"] = ""
        self.repo.historico_auditoria.return_value = [{"lancamento_id": 3, "tipo": "historico_vazio", "estado": "revisada"}]
        resultado = consultar_ferramenta(self.repo, 1, 2, "resumo_auditoria")
        self.assertNotIn("Histórico vazio", resultado["ocorrencias_pendentes_por_tipo"])
        self.assertEqual(resultado["ocorrencias_pendentes_por_tipo"]["Par sugerido para revisão"], 2)


if __name__ == "__main__":
    unittest.main()
