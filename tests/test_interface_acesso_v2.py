"""Testa a barreira Streamlit sem publicar nem usar credenciais reais."""
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

from streamlit.testing.v1 import AppTest
from contaview_v2.servicos.exportacao import gerar_excel_conferencia


class InterfaceAcessoV2Test(unittest.TestCase):
    def _criar_app(self):
        caminho = Path(__file__).resolve().parents[1] / "contaview_v2" / "streamlit_app.py"
        app = AppTest.from_file(str(caminho), default_timeout=30)
        app.secrets["APP_SENHA_HASH"] = "hash-ficticio"
        app.secrets["CONTAVIEW_V2_STAGING_URL"] = "postgresql://contaview_v2_staging_app.ylxdlhthcocznmwajbfy:senha@teste.pooler.supabase.com/postgres"
        return app

    def test_bloqueia_ate_autenticar_e_expira_por_inatividade(self):
        app = self._criar_app().run()
        self.assertEqual(app.title[0].value, "Acesso ao ContaView")
        with patch("contaview_v2.interface.acesso.criar_motor", return_value=MagicMock()), \
             patch("contaview_v2.interface.acesso.autenticar", return_value=True):
            app.text_input[0].set_value("senha fictícia")
            app.button[0].click().run()
        self.assertEqual(app.title[0].value, "ContaView")
        app.session_state["v2_ultimo_acesso"] = datetime.now(timezone.utc) - timedelta(hours=9)
        app.run()
        self.assertEqual(app.title[0].value, "Acesso ao ContaView")

    def test_falha_no_banco_nao_libera_acesso(self):
        app = self._criar_app().run()
        with patch("contaview_v2.interface.acesso.criar_motor", side_effect=RuntimeError("falha")):
            app.text_input[0].set_value("senha fictícia")
            app.button[0].click().run()
        self.assertEqual(app.title[0].value, "Acesso ao ContaView")
        self.assertEqual(len(app.error), 1)

    def test_conferencia_usa_lote_confirmado_da_empresa(self):
        app = self._criar_app().run()
        app.session_state["v2_autenticado"] = True
        app.session_state["v2_ultimo_acesso"] = datetime.now(timezone.utc)
        repo = MagicMock()
        repo.listar_empresas.return_value = [{"id": 1, "nome": "Empresa fictícia"}]
        repo.listar_importacoes_confirmadas.return_value = [{"id": 2, "competencia": "2026-05", "arquivo": "dados.csv", "aba": "Dados"}]
        base = {"data": date(2026, 5, 1), "valor_centavos": 1000, "conta_contabil": "1.1", "historico": "Exemplo", "filial": ""}
        repo.listar_lancamentos.return_value = [{**base, "id": 3, "linha_origem": 2, "tipo": "D"},
                                                 {**base, "id": 4, "linha_origem": 3, "tipo": "C"}]
        repo.historico_auditoria.return_value = []
        with patch("contaview_v2.adaptadores.banco.criar_motor", return_value=MagicMock()), \
             patch("contaview_v2.adaptadores.repositorio.Repositorio", return_value=repo), \
             patch("contaview_v2.servicos.exportacao.gerar_excel_conferencia", wraps=gerar_excel_conferencia) as exportar:
            app.run()
            next(botao for botao in app.button if botao.label == "Executar conferência").click().run()
        repo.listar_lancamentos.assert_called_with(1, 2, somente_confirmada=True)
        repo.historico_auditoria.assert_called_with(1, 2)
        self.assertEqual(exportar.call_args.args[:3], ("Empresa fictícia", repo.listar_importacoes_confirmadas.return_value[0], repo.listar_lancamentos.return_value))
        self.assertEqual(len(app.get("download_button")), 1)
        self.assertTrue(any("Pares automáticos: 1" in item.value for item in app.markdown))

    def test_confirmacao_manual_envia_par_da_empresa_validada(self):
        app = self._criar_app().run()
        app.session_state["v2_autenticado"] = True
        app.session_state["v2_ultimo_acesso"] = datetime.now(timezone.utc)
        repo = MagicMock()
        repo.listar_empresas.return_value = [{"id": 1, "nome": "Empresa fictícia"}]
        repo.listar_importacoes_confirmadas.return_value = [{"id": 2, "competencia": "2026-05", "arquivo": "dados.csv", "aba": "Dados"}]
        repo.listar_revisoes.return_value = []
        base = {"data": date(2026, 5, 1), "valor_centavos": 1000, "conta_contabil": "1.1", "filial": ""}
        repo.listar_lancamentos.return_value = [{**base, "id": 3, "linha_origem": 2, "tipo": "D", "historico": "Primeiro"},
                                                 {**base, "id": 4, "linha_origem": 3, "tipo": "C", "historico": "Segundo"}]
        with patch("contaview_v2.adaptadores.banco.criar_motor", return_value=MagicMock()), \
             patch("contaview_v2.adaptadores.repositorio.Repositorio", return_value=repo):
            app.run()
            next(x for x in app.button if x.label == "Executar conferência").click().run()
            next(x for x in app.button if x.label == "Confirmar par selecionado").click().run()
        repo.confirmar_sugestao.assert_called_once_with(1, 2, 3, 4)
        self.assertEqual(len(app.success), 1)

    def test_escolha_manual_em_grupo_ambiguo(self):
        app = self._criar_app().run()
        app.session_state["v2_autenticado"] = True
        app.session_state["v2_ultimo_acesso"] = datetime.now(timezone.utc)
        repo = MagicMock()
        repo.listar_empresas.return_value = [{"id": 1, "nome": "Empresa fictícia"}]
        repo.listar_importacoes_confirmadas.return_value = [{"id": 2, "competencia": "2026-05", "arquivo": "dados.csv", "aba": "Dados"}]
        repo.listar_revisoes.return_value = []
        base = {"data": date(2026, 5, 1), "valor_centavos": 1000, "conta_contabil": "1.1", "filial": "", "historico": "Mesmo"}
        repo.listar_lancamentos.return_value = [{**base, "id": 3, "linha_origem": 2, "tipo": "D"},
                                                 {**base, "id": 5, "linha_origem": 4, "tipo": "D"},
                                                 {**base, "id": 4, "linha_origem": 3, "tipo": "C"}]
        with patch("contaview_v2.adaptadores.banco.criar_motor", return_value=MagicMock()), \
             patch("contaview_v2.adaptadores.repositorio.Repositorio", return_value=repo):
            app.run()
            next(x for x in app.button if x.label == "Executar conferência").click().run()
            next(x for x in app.button if x.label == "Confirmar escolha manual").click().run()
        repo.confirmar_sugestao.assert_called_once_with(1, 2, 3, 4)

    def test_registra_revisao_da_ocorrencia_selecionada(self):
        app = self._criar_app().run()
        app.session_state["v2_autenticado"] = True
        app.session_state["v2_ultimo_acesso"] = datetime.now(timezone.utc)
        repo = MagicMock()
        repo.listar_empresas.return_value = [{"id": 1, "nome": "Empresa fictícia"}]
        repo.listar_importacoes_confirmadas.return_value = [{"id": 2, "competencia": "2026-05", "arquivo": "dados.csv", "aba": "Dados"}]
        repo.listar_revisoes.return_value = []
        repo.historico_auditoria.return_value = []
        repo.listar_lancamentos.return_value = [{"id": 3, "linha_origem": 2, "data": date(2026, 5, 1),
            "valor_centavos": 1000, "conta_contabil": "1.1", "tipo": "D", "filial": "", "historico": ""}]
        with patch("contaview_v2.adaptadores.banco.criar_motor", return_value=MagicMock()), \
             patch("contaview_v2.adaptadores.repositorio.Repositorio", return_value=repo):
            app.run()
            next(x for x in app.button if x.label == "Executar conferência").click().run()
            app.text_area[0].set_value("Conferido")
            next(x for x in app.button if x.label == "Marcar como revisada").click().run()
        repo.registrar_revisao_auditoria.assert_called_once_with(1, 2, 3, "historico_vazio", "revisada", "Conferido")

    def test_assistente_respeita_contexto_e_limpa_resposta_ao_trocar_lote(self):
        app = self._criar_app().run()
        app.session_state["v2_autenticado"] = True
        app.session_state["v2_ultimo_acesso"] = datetime.now(timezone.utc)
        app.secrets["OPENAI_API_KEY"] = "chave-ficticia"
        app.secrets["CONTAVIEW_V2_STAGING_LEITURA_URL"] = "postgresql://leitor-ficticio"
        repo = MagicMock()
        repo_leitura = MagicMock()
        repo.listar_empresas.return_value = [{"id": 1, "nome": "Empresa fictícia"}]
        repo.listar_importacoes_confirmadas.return_value = [
            {"id": 2, "competencia": "2026-05", "arquivo": "dados.csv", "aba": "Dados"},
            {"id": 5, "competencia": "2026-06", "arquivo": "outro.csv", "aba": "Dados"}]
        with patch("contaview_v2.adaptadores.banco.criar_motor", return_value=MagicMock()), \
             patch("contaview_v2.adaptadores.repositorio.Repositorio", return_value=repo), \
             patch("contaview_v2.adaptadores.repositorio_assistente.criar_repositorio_assistente_staging", return_value=repo_leitura), \
             patch("contaview_v2.servicos.assistente.responder", return_value=("Resposta fictícia", {"total": 2})) as consulta:
            app.run()
            next(x for x in app.button if x.label == "Consultar assistente").click().run()
            self.assertTrue(any("Resposta fictícia" in x.value for x in app.markdown))
            consulta.assert_called_once_with(repo_leitura, 1, 2, "Quais são os totais de débito e crédito?", "chave-ficticia")
            repo_leitura.motor.dispose.assert_called_once()
            next(x for x in app.selectbox if x.label == "Importação para consulta").set_value(5).run()
            self.assertFalse(any("Resposta fictícia" in x.value for x in app.markdown))


if __name__ == "__main__":
    unittest.main()
