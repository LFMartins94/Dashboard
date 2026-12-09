"""Consultas mínimas do Assistente usando uma conexão dedicada somente leitura."""
from sqlalchemy import select
from sqlalchemy.engine import make_url

from contaview_v2.adaptadores.banco import criar_motor
from contaview_v2.adaptadores.configuracao import ConfiguracaoBanco

from contaview_v2.adaptadores.tabelas import importacoes, lancamentos, revisoes_pares, revisoes_auditoria


def criar_repositorio_assistente_staging(url_leitura, url_aplicacao):
    try:
        leitura = make_url(url_leitura)
        aplicacao = make_url(url_aplicacao)
        if (leitura.get_backend_name() != "postgresql" or
                leitura.username != "contaview_v2_staging_leitor.ylxdlhthcocznmwajbfy" or
                not leitura.password or leitura.database != "postgres" or
                not leitura.host or not leitura.host.endswith(".pooler.supabase.com") or
                leitura.host != aplicacao.host or leitura.port != 5432 or
                leitura.query.get("sslmode") != "require"):
            raise ValueError
    except Exception:
        raise ValueError("Configure a conexão exclusiva de leitura do Assistente para o staging.") from None
    return RepositorioAssistente(criar_motor(ConfiguracaoBanco(ambiente="staging", database_url=url_leitura)))


class RepositorioAssistente:
    def __init__(self, motor):
        self.motor = motor

    def _consultar(self, consulta):
        with self.motor.connect() as conexao:
            return [dict(item) for item in conexao.execute(consulta).mappings()]

    def listar_importacoes_confirmadas(self, empresa_id):
        return self._consultar(select(importacoes.c.id).where(
            importacoes.c.empresa_id == empresa_id, importacoes.c.status == "confirmada"))

    def listar_lancamentos(self, empresa_id, importacao_id, somente_confirmada=True):
        if not somente_confirmada:
            raise ValueError("O Assistente consulta apenas importações confirmadas.")
        colunas = (lancamentos.c.id, lancamentos.c.linha_origem, lancamentos.c.data,
                   lancamentos.c.conta_contabil, lancamentos.c.valor_centavos, lancamentos.c.tipo,
                   lancamentos.c.historico, lancamentos.c.filial)
        return self._consultar(select(*colunas).join(importacoes).where(
            importacoes.c.empresa_id == empresa_id, importacoes.c.id == importacao_id,
            importacoes.c.status == "confirmada").order_by(lancamentos.c.linha_origem))

    def listar_revisoes(self, empresa_id, importacao_id):
        return self._consultar(select(revisoes_pares.c.debito_id, revisoes_pares.c.credito_id).join(importacoes).where(
            importacoes.c.empresa_id == empresa_id, importacoes.c.id == importacao_id,
            importacoes.c.status == "confirmada"))

    def historico_auditoria(self, empresa_id, importacao_id):
        return self._consultar(select(revisoes_auditoria.c.lancamento_id, revisoes_auditoria.c.tipo,
            revisoes_auditoria.c.estado).join(importacoes).where(
            importacoes.c.empresa_id == empresa_id, importacoes.c.id == importacao_id,
            importacoes.c.status == "confirmada").order_by(revisoes_auditoria.c.id.desc()))
