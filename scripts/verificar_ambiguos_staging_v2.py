"""Exercita revisão humana com dados fictícios no staging isolado."""
from pathlib import Path
from uuid import uuid4
from dotenv import dotenv_values
from sqlalchemy.engine import make_url
from contaview_v2.adaptadores.banco import criar_motor
from contaview_v2.adaptadores.configuracao import ConfiguracaoBanco
from contaview_v2.adaptadores.repositorio import Repositorio
from contaview_v2.servicos.conferencia import conciliar
from contaview_v2.servicos.planilhas import inspecionar, preparar_lancamentos, assinatura_estrutura

raiz = Path(__file__).resolve().parents[1]
endereco = dotenv_values(raiz / ".env.staging")["CONTAVIEW_V2_STAGING_URL"]
url = make_url(endereco)
if (url.username != "contaview_v2_staging_app.ylxdlhthcocznmwajbfy" or
        not url.host or not url.host.endswith(".pooler.supabase.com")):
    raise SystemExit("Conexão de staging inválida.")
motor = criar_motor(ConfiguracaoBanco(ambiente="staging", database_url=endereco))
try:
    repo = Repositorio(motor)
    empresa = repo.criar_empresa("Empresa fictícia ambígua " + uuid4().hex[:8])
    arquivo = b"Data;Valor;Conta;Tipo;Historico\n20/12/2099;12,34;1.1;D;Mesmo\n20/12/2099;12,34;1.2;D;Mesmo\n20/12/2099;12,34;2.1;C;Mesmo\n20/12/2099;12,34;2.2;C;Mesmo\n"
    aba = inspecionar("ambiguo.csv", arquivo)["abas"][0]
    mapa = {"data":"Data", "valor":"Valor", "conta_contabil":"Conta", "tipo":"Tipo", "descricao":"Historico"}
    itens = preparar_lancamentos("ambiguo.csv", aba, mapa, "2099-12", aceitar_duplicidades=True)
    lote = repo.importar_confirmado(empresa, "2099-12", "ambiguo.csv", aba["nome"], "fictícia", assinatura_estrutura(aba), mapa, itens)
    linhas = repo.listar_lancamentos(empresa, lote, somente_confirmada=True)
    if len(conciliar(linhas)["ambiguos"]) != 4:
        raise RuntimeError("Os quatro candidatos não foram identificados como ambíguos.")
    repo.confirmar_sugestao(empresa, lote, linhas[0]["id"], linhas[2]["id"])
    resultado = conciliar(linhas, repo.listar_revisoes(empresa, lote))
    if len(resultado["revisados"]) != 1 or len(resultado["sugestoes"]) != 1 or resultado["pares"]:
        raise RuntimeError("O candidato remanescente não ficou pendente de revisão.")
    print("Escolha manual e pendência do par remanescente confirmadas no staging.")
finally:
    motor.dispose()
