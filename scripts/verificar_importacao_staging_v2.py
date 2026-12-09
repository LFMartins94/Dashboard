"""Reverifica importação sintética já existente, sem criar empresa nem lote."""
from pathlib import Path
import sys
from dotenv import dotenv_values
from sqlalchemy.engine import make_url

from contaview_v2.adaptadores.banco import criar_motor
from contaview_v2.adaptadores.configuracao import ConfiguracaoBanco
from contaview_v2.adaptadores.repositorio import Repositorio
from contaview_v2.servicos.planilhas import inspecionar, preparar_lancamentos, assinatura_estrutura

raiz = Path(__file__).resolve().parents[1]
endereco = dotenv_values(raiz / ".env.staging")["CONTAVIEW_V2_STAGING_URL"]
url = make_url(endereco)
if (url.username != "contaview_v2_staging_app.ylxdlhthcocznmwajbfy" or
        not url.host or not url.host.endswith(".pooler.supabase.com")):
    raise SystemExit("Conexão de staging inválida.")
if "--pooler-transacao" in sys.argv:
    endereco = url.set(port=6543).render_as_string(hide_password=False)
motor = criar_motor(ConfiguracaoBanco(ambiente="staging", database_url=endereco))
try:
    repo = Repositorio(motor)
    empresa = next(x["id"] for x in repo.listar_empresas() if x["nome"] == "Empresa fictícia importação 2099")
    aba = inspecionar("ficticio.csv", b"Data;Valor;Conta;Tipo\n20/12/2099;12,34;1.1;D\n21/12/2099;12,34;1.1;C\n")["abas"][0]
    mapa = {"data": "Data", "valor": "Valor", "conta_contabil": "Conta", "tipo": "Tipo"}
    itens = preparar_lancamentos("ficticio.csv", aba, mapa, "2099-12")
    estrutura = assinatura_estrutura(aba)
    if repo.buscar_mapeamento(empresa, "teste fictício", estrutura) != mapa:
        raise RuntimeError("Mapeamento salvo não confere.")
    try:
        repo.importar_confirmado(empresa, "2099-12", "ficticio.csv", aba["nome"], "teste fictício", estrutura, mapa, itens)
    except ValueError as exc:
        if "Já existe importação" not in str(exc):
            raise
    else:
        raise RuntimeError("Uma segunda importação foi aceita indevidamente.")
    print("Mapeamento e rejeição de duplicidade confirmados no staging.")
finally:
    motor.dispose()
