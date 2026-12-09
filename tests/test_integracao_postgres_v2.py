"""Integração opt-in, exclusivamente contra banco local de teste dedicado."""
import os
import secrets
import unittest
from datetime import date
from concurrent.futures import ThreadPoolExecutor

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError, IntegrityError, OperationalError
import psycopg

from contaview_v2.adaptadores.repositorio import Repositorio
from contaview_v2.dominio.modelos import Lancamento, OrigemLinha
from contaview_v2.servicos.acesso import autenticar
from contaview_v2.servicos.senhas import gerar_hash_senha
from contaview_v2.servicos.planilhas import inspecionar, preparar_lancamentos, assinatura_estrutura
from contaview_v2.servicos.assistente import consultar_ferramenta
from contaview_v2.adaptadores.acesso_assistente import configurar_papel, gerar_verificador_senha
from contaview_v2.adaptadores.repositorio_assistente import RepositorioAssistente


URL = os.environ.get("CONTAVIEW_V2_TESTE_URL", "")


def validar_url_teste(url: str) -> None:
    alvo = make_url(url)
    if (alvo.get_backend_name() != "postgresql" or alvo.host not in {"localhost", "127.0.0.1", "::1"}
            or alvo.database != "contaview_v2_teste"):
        raise ValueError("A integração exige o banco local contaview_v2_teste.")


@unittest.skipUnless(URL, "Defina CONTAVIEW_V2_TESTE_URL para teste local isolado.")
class IntegracaoPostgresV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        validar_url_teste(URL)
        cls.motor = create_engine(URL)
        with cls.motor.begin() as conexao:
            existe = conexao.execute(text("SELECT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname='contaview_v2')")).scalar_one()
            if existe:
                raise RuntimeError("O banco de teste deve estar vazio; o esquema v2 já existe.")
            conexao.execute(text('CREATE SCHEMA contaview_v2'))
        os.environ["CONTAVIEW_V2_MIGRACAO_URL"] = URL
        command.upgrade(Config("contaview_v2/alembic.ini"), "head")
        cls.repositorio = Repositorio(cls.motor)

    @classmethod
    def tearDownClass(cls):
        cls.motor.dispose()

    def test_assistente_credencial_limitada_a_leitura(self):
        empresa = self.repositorio.criar_empresa("Empresa fictícia credencial assistente")
        outra = self.repositorio.criar_empresa("Empresa fictícia credencial outra")
        aba = inspecionar("leitor.csv", b"Data;Valor;Conta;Tipo;Historico\n20/11/2026;12,34;1.1;D;Exemplo\n20/11/2026;12,34;2.1;C;Exemplo\n")["abas"][0]
        mapa = {"data":"Data", "valor":"Valor", "conta_contabil":"Conta", "tipo":"Tipo", "descricao":"Historico"}
        lote = self.repositorio.importar_confirmado(empresa, "2026-11", "leitor.csv", aba["nome"], "teste", assinatura_estrutura(aba), mapa,
            preparar_lancamentos("leitor.csv", aba, mapa, "2026-11"))
        senha = secrets.token_urlsafe(48)
        url_pg = URL.replace("postgresql+psycopg://", "postgresql://", 1)
        with psycopg.connect(url_pg) as conexao:
            conexao.execute("CREATE SCHEMA legado_restrito")
            conexao.execute("CREATE TABLE legado_restrito.dados (id integer)")
            configurar_papel(conexao, "contaview_v2", "cv2_assistente_teste", gerar_verificador_senha(senha))
        url_leitor = make_url(URL).set(username="cv2_assistente_teste", password=senha)
        motor_leitor = create_engine(url_leitor)
        try:
            repo_leitor = RepositorioAssistente(motor_leitor)
            self.assertEqual(consultar_ferramenta(repo_leitor, empresa, lote, "resumo_lancamentos")["total_debitos"], "R$ 12,34")
            self.assertEqual(consultar_ferramenta(repo_leitor, empresa, lote, "resumo_conciliacao")["pares_automaticos"], 1)
            self.assertEqual(consultar_ferramenta(repo_leitor, empresa, lote, "resumo_auditoria")["ocorrencias_pendentes_por_tipo"], {})
            with self.assertRaises(ValueError):
                consultar_ferramenta(repo_leitor, outra, lote, "resumo_lancamentos")
            for comando in ("INSERT INTO contaview_v2.empresas (nome) VALUES ('teste')",
                            "UPDATE contaview_v2.lancamentos SET tipo='C'",
                            "DELETE FROM contaview_v2.lancamentos",
                            "SELECT dados_originais FROM contaview_v2.lancamentos",
                            "SELECT * FROM legado_restrito.dados"):
                with self.assertRaises(DBAPIError):
                    with motor_leitor.begin() as conexao:
                        conexao.execute(text("SET transaction_read_only = off"))
                        conexao.execute(text(comando))
        finally:
            motor_leitor.dispose()

    def test_persistencia_isolamento_e_restricoes(self):
        empresa = self.repositorio.criar_empresa("Empresa sintética A")
        outra = self.repositorio.criar_empresa("Empresa sintética B")
        lote = self.repositorio.criar_importacao(empresa, "2026-11", "exemplo.csv", "Dados")
        item = Lancamento(origem=OrigemLinha(arquivo="exemplo.csv", aba="Dados", numero_linha=2),
                          data=date(2026, 11, 1), conta_contabil="1.1", valor_centavos=12345,
                          tipo="D", dados_originais={"referencia": "fictícia"})
        self.repositorio.salvar_lancamentos(lote, [item])
        linhas = self.repositorio.listar_lancamentos(empresa, lote)
        self.assertEqual(linhas[0]["valor_centavos"], 12345)
        self.assertEqual(linhas[0]["dados_originais"], {"referencia": "fictícia"})
        self.assertEqual(self.repositorio.listar_lancamentos(outra, lote), [])
        with self.assertRaises(IntegrityError):
            self.repositorio.salvar_lancamentos(lote, [item])
        self.assertEqual(len(self.repositorio.listar_lancamentos(empresa, lote)), 1)
        with self.motor.begin() as conexao:
            self.assertEqual(conexao.execute(text("SELECT data_type FROM information_schema.columns WHERE table_schema='contaview_v2' AND table_name='lancamentos' AND column_name='valor_centavos'")).scalar_one(), "bigint")

    def test_insercoes_concorrentes_nao_duplicam_linha(self):
        empresa = self.repositorio.criar_empresa("Empresa sintética concorrência")
        lote = self.repositorio.criar_importacao(empresa, "2026-11", "concorrencia.csv", "Dados")
        item = Lancamento(origem=OrigemLinha(arquivo="concorrencia.csv", aba="Dados", numero_linha=2),
                          data=date(2026, 11, 1), conta_contabil="1.1", valor_centavos=500,
                          tipo="C")

        def inserir():
            try:
                self.repositorio.salvar_lancamentos(lote, [item])
                return True
            except IntegrityError:
                return False

        with ThreadPoolExecutor(max_workers=2) as executor:
            resultados = list(executor.map(lambda _: inserir(), range(2)))
        self.assertEqual(sorted(resultados), [False, True])
        self.assertEqual(len(self.repositorio.listar_lancamentos(empresa, lote)), 1)

    def test_importacao_atomica_mapeamento_e_periodo_concorrente(self):
        empresa = self.repositorio.criar_empresa("Empresa sintética importação")
        outra = self.repositorio.criar_empresa("Empresa sintética outra importação")
        aba = inspecionar("dados.csv", b"Data;Valor;Conta;Tipo\n20/11/2026;12,34;1.1;D\n")["abas"][0]
        mapa = {"data": "Data", "valor": "Valor", "conta_contabil": "Conta", "tipo": "Tipo"}
        itens = preparar_lancamentos("dados.csv", aba, mapa, "2026-11")
        estrutura = assinatura_estrutura(aba)
        def importar():
            try:
                return self.repositorio.importar_confirmado(empresa, "2026-11", "dados.csv", aba["nome"], "CAP", estrutura, mapa, itens)
            except ValueError:
                return None
        with ThreadPoolExecutor(max_workers=2) as executor:
            resultados = list(executor.map(lambda _: importar(), range(2)))
        lotes = [x for x in resultados if x is not None]
        self.assertEqual(len(lotes), 1)
        linha = self.repositorio.listar_lancamentos(empresa, lotes[0])[0]
        self.assertEqual(linha["valor_centavos"], 1234)
        self.assertEqual(linha["dados_originais"]["celulas"][1], "12,34")
        self.assertEqual(self.repositorio.buscar_mapeamento(empresa, "CAP", estrutura), mapa)
        self.assertIsNone(self.repositorio.buscar_mapeamento(outra, "CAP", estrutura))
        self.assertIsNone(self.repositorio.buscar_mapeamento(empresa, "Outra fonte", estrutura))
        self.assertEqual(len(self.repositorio.listar_importacoes_confirmadas(empresa)), 1)
        self.assertEqual(self.repositorio.listar_importacoes_confirmadas(outra), [])
        self.assertEqual(self.repositorio.listar_lancamentos(outra, lotes[0], somente_confirmada=True), [])
        resumo = consultar_ferramenta(self.repositorio, empresa, lotes[0], "resumo_lancamentos")
        self.assertEqual(resumo["total_debitos"], "R$ 12,34")
        with self.assertRaises(ValueError):
            consultar_ferramenta(self.repositorio, outra, lotes[0], "resumo_lancamentos")

    def test_confirmacao_de_par_isolada_e_concorrente(self):
        empresa = self.repositorio.criar_empresa("Empresa fictícia revisão")
        outra = self.repositorio.criar_empresa("Empresa fictícia revisão outra")
        aba = inspecionar("pares.csv", b"Data;Valor;Conta;Tipo;Historico\n20/11/2026;12,34;1.1;D;Primeiro\n20/11/2026;12,34;2.1;C;Segundo\n")["abas"][0]
        mapa = {"data":"Data", "valor":"Valor", "conta_contabil":"Conta", "tipo":"Tipo", "descricao":"Historico"}
        itens = preparar_lancamentos("pares.csv", aba, mapa, "2026-11")
        lote = self.repositorio.importar_confirmado(empresa, "2026-11", "pares.csv", aba["nome"], "teste", assinatura_estrutura(aba), mapa, itens)
        linhas = self.repositorio.listar_lancamentos(empresa, lote, True)
        debito, credito = linhas[0]["id"], linhas[1]["id"]
        with self.assertRaises(ValueError):
            self.repositorio.confirmar_sugestao(outra, lote, debito, credito)
        def confirmar():
            try:
                self.repositorio.confirmar_sugestao(empresa, lote, debito, credito)
                return True
            except ValueError:
                return False
        with ThreadPoolExecutor(max_workers=2) as executor:
            resultados = list(executor.map(lambda _: confirmar(), range(2)))
        self.assertEqual(sorted(resultados), [False, True])
        self.assertEqual(len(self.repositorio.listar_revisoes(empresa, lote)), 1)
        self.assertEqual(self.repositorio.listar_revisoes(outra, lote), [])

    def test_confirmacao_de_candidato_ambiguo_exige_escolha_valida(self):
        empresa = self.repositorio.criar_empresa("Empresa fictícia candidatos")
        aba = inspecionar("ambiguo.csv", b"Data;Valor;Conta;Tipo;Historico\n20/11/2026;12,34;1.1;D;Mesmo\n20/11/2026;12,34;1.2;D;Mesmo\n20/11/2026;12,34;2.1;C;Mesmo\n20/11/2026;12,34;2.2;C;Mesmo\n21/11/2026;12,34;2.3;C;Outro\n")["abas"][0]
        mapa = {"data":"Data", "valor":"Valor", "conta_contabil":"Conta", "tipo":"Tipo", "descricao":"Historico"}
        itens = preparar_lancamentos("ambiguo.csv", aba, mapa, "2026-11", aceitar_duplicidades=True)
        lote = self.repositorio.importar_confirmado(empresa, "2026-11", "ambiguo.csv", aba["nome"], "teste", assinatura_estrutura(aba), mapa, itens)
        linhas = self.repositorio.listar_lancamentos(empresa, lote, True)
        with self.assertRaises(ValueError):
            self.repositorio.confirmar_sugestao(empresa, lote, linhas[0]["id"], linhas[4]["id"])
        self.repositorio.confirmar_sugestao(empresa, lote, linhas[0]["id"], linhas[2]["id"])
        with self.assertRaises(ValueError):
            self.repositorio.confirmar_sugestao(empresa, lote, linhas[1]["id"], linhas[2]["id"])
        self.repositorio.confirmar_sugestao(empresa, lote, linhas[1]["id"], linhas[3]["id"])
        self.assertEqual(len(self.repositorio.listar_revisoes(empresa, lote)), 2)

    def test_revisao_auditoria_persistente_e_isolada(self):
        empresa = self.repositorio.criar_empresa("Empresa fictícia auditoria")
        outra = self.repositorio.criar_empresa("Empresa fictícia auditoria outra")
        aba = inspecionar("auditoria.csv", b"Data;Valor;Conta;Tipo\n20/11/2026;12,34;1.1;D\n20/11/2026;12,34;2.1;C\n")["abas"][0]
        mapa = {"data":"Data", "valor":"Valor", "conta_contabil":"Conta", "tipo":"Tipo"}
        itens = preparar_lancamentos("auditoria.csv", aba, mapa, "2026-11")
        lote = self.repositorio.importar_confirmado(empresa, "2026-11", "auditoria.csv", aba["nome"], "teste", assinatura_estrutura(aba), mapa, itens)
        linhas = self.repositorio.listar_lancamentos(empresa, lote, True)
        with self.assertRaises(ValueError):
            self.repositorio.registrar_revisao_auditoria(outra, lote, linhas[0]["id"], "historico_vazio", "revisada")
        with self.assertRaises(ValueError):
            self.repositorio.registrar_revisao_auditoria(empresa, lote, linhas[0]["id"], "valor_atipico", "revisada")
        self.repositorio.registrar_revisao_auditoria(empresa, lote, linhas[0]["id"], "historico_vazio", "revisada", "Conferido")
        self.repositorio.registrar_revisao_auditoria(empresa, lote, linhas[0]["id"], "historico_vazio", "pendente", "Reaberto")
        historico = self.repositorio.historico_auditoria(empresa, lote)
        self.assertEqual([x["estado"] for x in historico], ["pendente", "revisada"])
        self.assertEqual(historico[1]["observacao"], "Conferido")
        self.assertEqual(self.repositorio.historico_auditoria(outra, lote), [])
        with self.motor.begin() as bloqueio:
            bloqueio.execute(text("SELECT id FROM contaview_v2.importacoes WHERE id=:id FOR UPDATE"), {"id": lote})
            with ThreadPoolExecutor(max_workers=1) as executor:
                futuro = executor.submit(self.repositorio.registrar_revisao_auditoria, empresa, lote,
                    linhas[0]["id"], "historico_vazio", "revisada", "Não deve ser gravado")
                with self.assertRaises(OperationalError):
                    futuro.result(timeout=12)
        self.assertEqual(len(self.repositorio.historico_auditoria(empresa, lote)), 2)
        self.repositorio.confirmar_sugestao(empresa, lote, linhas[0]["id"], linhas[1]["id"])
        with self.assertRaises(ValueError):
            self.repositorio.registrar_revisao_auditoria(empresa, lote, linhas[0]["id"], "sugestao", "revisada")

    def test_bloqueio_login_persistente_e_concorrente(self):
        senha_hash = gerar_hash_senha("senha fictícia de teste")
        with ThreadPoolExecutor(max_workers=5) as executor:
            resultados = list(executor.map(lambda _: autenticar(self.motor, "incorreta", senha_hash), range(5)))
        self.assertEqual(resultados, [False] * 5)
        self.assertFalse(autenticar(self.motor, "senha fictícia de teste", senha_hash))
        with self.motor.begin() as conexao:
            linha = conexao.execute(text("SELECT falhas, bloqueado_ate > clock_timestamp() FROM contaview_v2.tentativas_login WHERE chave=1")).one()
            self.assertEqual(tuple(linha), (5, True))
            conexao.execute(text("UPDATE contaview_v2.tentativas_login SET bloqueado_ate=clock_timestamp()-interval '1 second' WHERE chave=1"))
        self.assertTrue(autenticar(self.motor, "senha fictícia de teste", senha_hash))
        with self.motor.connect() as conexao:
            self.assertEqual(tuple(conexao.execute(text("SELECT falhas, bloqueado_ate FROM contaview_v2.tentativas_login WHERE chave=1")).one()), (0, None))

    def test_papel_leitura_nao_escreve_nem_acessa_tabela_legada(self):
        with self.motor.begin() as conexao:
            conexao.execute(text("CREATE TABLE public.tabela_legada_sintetica (id integer)"))
            conexao.execute(text("CREATE ROLE cv2_leitor_teste NOLOGIN"))
            conexao.execute(text("GRANT USAGE ON SCHEMA contaview_v2 TO cv2_leitor_teste"))
            conexao.execute(text("GRANT SELECT ON ALL TABLES IN SCHEMA contaview_v2 TO cv2_leitor_teste"))
            privilegios = conexao.execute(text("""
                SELECT has_table_privilege('cv2_leitor_teste', 'contaview_v2.lancamentos', 'SELECT'),
                       has_table_privilege('cv2_leitor_teste', 'contaview_v2.lancamentos', 'INSERT'),
                       has_table_privilege('cv2_leitor_teste', 'public.tabela_legada_sintetica', 'SELECT')
            """)).one()
            self.assertEqual(tuple(privilegios), (True, False, False))

    def test_migracao_staging_local_fica_no_esquema_separado(self):
        with self.motor.begin() as conexao:
            conexao.execute(text("CREATE SCHEMA contaview_v2_staging"))
            conexao.execute(text("CREATE ROLE cv2_staging_teste LOGIN NOINHERIT NOCREATEDB NOCREATEROLE NOBYPASSRLS"))
            conexao.execute(text("CREATE ROLE cv2_legado_teste NOLOGIN"))
            conexao.execute(text("GRANT USAGE ON SCHEMA public TO cv2_legado_teste"))
            conexao.execute(text("REVOKE USAGE ON SCHEMA public FROM PUBLIC"))
        os.environ["CONTAVIEW_V2_MIGRACAO_ESQUEMA"] = "contaview_v2_staging"
        try:
            command.upgrade(Config("contaview_v2/alembic.ini"), "head")
        finally:
            del os.environ["CONTAVIEW_V2_MIGRACAO_ESQUEMA"]
        with self.motor.connect() as conexao:
            versao = conexao.execute(text("SELECT version_num FROM contaview_v2_staging.alembic_version")).scalar_one()
            tabelas = conexao.execute(text("SELECT count(*) FROM information_schema.tables WHERE table_schema='contaview_v2_staging' AND table_name IN ('empresas','importacoes','lancamentos')")).scalar_one()
            self.assertEqual(versao, "0005_revisoes_auditoria")
            self.assertEqual(tabelas, 3)
        with self.motor.begin() as conexao:
            conexao.execute(text("REVOKE ALL ON SCHEMA contaview_v2_staging FROM PUBLIC"))
            conexao.execute(text("GRANT USAGE ON SCHEMA contaview_v2_staging TO cv2_staging_teste"))
            for tabela in ("empresas", "importacoes", "lancamentos", "tentativas_login", "mapeamentos", "revisoes_pares", "revisoes_auditoria"):
                conexao.execute(text(f"ALTER TABLE contaview_v2_staging.{tabela} ENABLE ROW LEVEL SECURITY"))
                privilegios = "SELECT, INSERT" if tabela == "revisoes_auditoria" else "SELECT, INSERT, UPDATE, DELETE"
                conexao.execute(text(f"GRANT {privilegios} ON contaview_v2_staging.{tabela} TO cv2_staging_teste"))
                conexao.execute(text(f"CREATE POLICY acesso_staging ON contaview_v2_staging.{tabela} TO cv2_staging_teste USING (true) WITH CHECK (true)"))
            conexao.execute(text("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA contaview_v2_staging TO cv2_staging_teste"))
            self.assertFalse(conexao.execute(text("SELECT has_schema_privilege('cv2_staging_teste','public','USAGE')")).scalar_one())
            self.assertFalse(conexao.execute(text("SELECT has_table_privilege('cv2_staging_teste','contaview_v2_staging.revisoes_auditoria','UPDATE')")).scalar_one())
            self.assertTrue(conexao.execute(text("SELECT has_schema_privilege('cv2_legado_teste','public','USAGE')")).scalar_one())
            conexao.execute(text("SET LOCAL ROLE cv2_staging_teste"))
            conexao.execute(text("INSERT INTO contaview_v2_staging.empresas (nome) VALUES ('Empresa fictícia staging')"))
            self.assertEqual(conexao.execute(text("SELECT count(*) FROM contaview_v2_staging.empresas")).scalar_one(), 1)


if __name__ == "__main__":
    unittest.main()
