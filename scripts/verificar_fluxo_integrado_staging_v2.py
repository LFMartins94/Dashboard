"""Exercita serviços integrados apenas no staging com lançamentos fictícios."""
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path

from dotenv import dotenv_values
from openpyxl import load_workbook
from sqlalchemy.engine import make_url

from contaview_v2.adaptadores.banco import criar_motor
from contaview_v2.adaptadores.configuracao import ConfiguracaoBanco
from contaview_v2.adaptadores.repositorio import Repositorio
from contaview_v2.adaptadores.repositorio_assistente import criar_repositorio_assistente_staging
from contaview_v2.servicos.assistente import responder
from contaview_v2.servicos.conferencia import auditar, conciliar
from contaview_v2.servicos.exportacao import gerar_excel_conferencia
from contaview_v2.servicos.planilhas import inspecionar, preparar_lancamentos, assinatura_estrutura

RAIZ = Path(__file__).resolve().parents[1]
app_url = dotenv_values(RAIZ / ".env.staging")["CONTAVIEW_V2_STAGING_URL"]
leitor_url = dotenv_values(RAIZ / ".env.staging.assistente")["CONTAVIEW_V2_STAGING_LEITURA_URL"]
chave = dotenv_values(RAIZ / ".env")["OPENAI_API_KEY"]
url = make_url(app_url)
if (url.username != "contaview_v2_staging_app.ylxdlhthcocznmwajbfy" or
        not url.host or not url.host.endswith(".pooler.supabase.com") or url.database != "postgres"):
    raise SystemExit("Destino diferente do staging autorizado.")

dados_csv = (b"Data;Valor;Conta;Tipo;Historico\n"
             b"20/11/2099;12,34;1.1;D;Exemplo ficticio\n"
             b"20/11/2099;12,34;2.1;C;Exemplo ficticio\n"
             b"21/11/2099;23,45;1.2;D;\n"
             b"21/11/2099;23,45;2.2;C;Revisao ficticia\n")
nome = "Teste integrado fictício " + datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
motor = criar_motor(ConfiguracaoBanco(ambiente="staging", database_url=app_url))
leitor = criar_repositorio_assistente_staging(leitor_url, app_url)
try:
    repo = Repositorio(motor)
    empresa = repo.criar_empresa(nome)
    aba = inspecionar("teste_ficticio.csv", dados_csv)["abas"][0]
    mapa = {"data": "Data", "valor": "Valor", "conta_contabil": "Conta", "tipo": "Tipo", "descricao": "Historico"}
    itens = preparar_lancamentos("teste_ficticio.csv", aba, mapa, "2099-11")
    lote = repo.importar_confirmado(empresa, "2099-11", "teste_ficticio.csv", aba["nome"],
                                    "teste fictício", assinatura_estrutura(aba), mapa, itens)
    linhas = repo.listar_lancamentos(empresa, lote, somente_confirmada=True)
    resultado = conciliar(linhas, repo.listar_revisoes(empresa, lote))
    assert len(resultado["pares"]) == len(resultado["sugestoes"]) == 1
    ocorrencias = auditar(linhas, resultado)
    vazio = next(o for o in ocorrencias if o["tipo"] == "Histórico vazio")
    repo.registrar_revisao_auditoria(empresa, lote, vazio["linha"]["id"], "historico_vazio", "revisada", "Fictício conferido")
    par = resultado["sugestoes"][0]
    repo.confirmar_sugestao(empresa, lote, par["debito"]["id"], par["credito"]["id"])
    resultado = conciliar(linhas, repo.listar_revisoes(empresa, lote))
    ocorrencias = auditar(linhas, resultado)
    historico = repo.historico_auditoria(empresa, lote)
    excel = gerar_excel_conferencia(nome, {"competencia": "2099-11", "arquivo": "teste_ficticio.csv", "aba": aba["nome"]},
                                     linhas, resultado, ocorrencias, historico)
    planilha = load_workbook(BytesIO(excel))
    assert planilha.sheetnames == ["Resumo", "Lançamentos", "Conciliação", "Auditoria"]
    assert len(resultado["revisados"]) == 1
    resposta, agregado = responder(leitor, empresa, lote, "Quais são os totais de débito e crédito?", chave)
    assert resposta and agregado["total_debitos"] == agregado["total_creditos"] == "R$ 35,79"
    print("Fluxo fictício em staging: importação, conciliação, auditoria, Excel e Assistente aprovados.")
finally:
    leitor.motor.dispose()
    motor.dispose()
