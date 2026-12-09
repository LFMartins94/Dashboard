"""Tabelas do v2; nomes sempre qualificados no esquema dedicado."""

from sqlalchemy import (
    BigInteger, CheckConstraint, Column, Date, ForeignKey, Identity, MetaData,
    String, Table, Text, UniqueConstraint, Integer, DateTime,
)
from sqlalchemy.dialects.postgresql import JSONB

ESQUEMA = "contaview_v2"
metadados = MetaData(schema=ESQUEMA)

empresas = Table(
    "empresas", metadados,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("nome", String(200), nullable=False),
    UniqueConstraint("nome", name="uq_v2_empresa_nome"),
)

importacoes = Table(
    "importacoes", metadados,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("empresa_id", BigInteger, ForeignKey(f"{ESQUEMA}.empresas.id"), nullable=False),
    Column("competencia", String(7), nullable=False),
    Column("arquivo", String(255), nullable=False),
    Column("aba", String(255), nullable=False),
    Column("status", String(20), nullable=False),
    CheckConstraint("competencia ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'", name="ck_v2_competencia"),
    CheckConstraint("status IN ('rascunho', 'confirmada')", name="ck_v2_importacao_status"),
)

lancamentos = Table(
    "lancamentos", metadados,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("importacao_id", BigInteger, ForeignKey(f"{ESQUEMA}.importacoes.id"), nullable=False, index=True),
    Column("linha_origem", BigInteger, nullable=False),
    Column("data", Date, nullable=False),
    Column("conta_contabil", String(50), nullable=False),
    Column("valor_centavos", BigInteger, nullable=False),
    Column("tipo", String(1), nullable=False),
    Column("historico", Text, nullable=False),
    Column("filial", Text, nullable=False),
    Column("dados_originais", JSONB, nullable=False),
    CheckConstraint("linha_origem > 0", name="ck_v2_linha_positiva"),
    CheckConstraint("valor_centavos >= 0", name="ck_v2_valor_nao_negativo"),
    CheckConstraint("tipo IN ('C', 'D')", name="ck_v2_tipo"),
    UniqueConstraint("importacao_id", "linha_origem", name="uq_v2_importacao_linha"),
)

tentativas_login = Table(
    "tentativas_login", metadados,
    Column("chave", Integer, primary_key=True),
    Column("falhas", Integer, nullable=False, server_default="0"),
    Column("bloqueado_ate", DateTime(timezone=True)),
    CheckConstraint("chave = 1", name="ck_v2_login_chave_unica"),
    CheckConstraint("falhas >= 0", name="ck_v2_login_falhas"),
)

mapeamentos = Table(
    "mapeamentos", metadados,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("empresa_id", BigInteger, ForeignKey(f"{ESQUEMA}.empresas.id"), nullable=False),
    Column("origem", String(120), nullable=False),
    Column("estrutura", String(64), nullable=False),
    Column("colunas", JSONB(), nullable=False),
    UniqueConstraint("empresa_id", "origem", "estrutura", name="uq_v2_mapeamento_origem"),
)

revisoes_pares = Table(
    "revisoes_pares", metadados,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("importacao_id", BigInteger, ForeignKey(f"{ESQUEMA}.importacoes.id"), nullable=False),
    Column("debito_id", BigInteger, ForeignKey(f"{ESQUEMA}.lancamentos.id"), nullable=False, unique=True),
    Column("credito_id", BigInteger, ForeignKey(f"{ESQUEMA}.lancamentos.id"), nullable=False, unique=True),
    Column("confirmado_em", DateTime(timezone=True), nullable=False, server_default="now()"),
    CheckConstraint("debito_id <> credito_id", name="ck_v2_revisao_lancamentos_distintos"),
)

revisoes_auditoria = Table(
    "revisoes_auditoria", metadados,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("importacao_id", BigInteger, ForeignKey(f"{ESQUEMA}.importacoes.id"), nullable=False),
    Column("lancamento_id", BigInteger, ForeignKey(f"{ESQUEMA}.lancamentos.id"), nullable=False),
    Column("tipo", String(40), nullable=False),
    Column("estado", String(12), nullable=False),
    Column("observacao", Text, nullable=False, server_default=""),
    Column("criado_em", DateTime(timezone=True), nullable=False, server_default="now()"),
    CheckConstraint("estado IN ('revisada', 'pendente')", name="ck_v2_auditoria_estado"),
    CheckConstraint("tipo IN ('historico_vazio', 'duplicidade', 'sem_par', 'ambiguo', 'sugestao', 'valor_atipico')", name="ck_v2_auditoria_tipo"),
)
