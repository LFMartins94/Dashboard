"""Persistência transacional no esquema dedicado; nenhuma migração implícita."""

import re

from sqlalchemy import insert, select, text
from sqlalchemy.dialects.postgresql import insert as inserir_postgres
from sqlalchemy.engine import Engine

from contaview_v2.adaptadores.tabelas import empresas, importacoes, lancamentos, mapeamentos, revisoes_pares, revisoes_auditoria
from contaview_v2.dominio.modelos import Lancamento
from contaview_v2.servicos.conferencia import conciliar, auditar, TIPOS_AUDITORIA


class Repositorio:
    def __init__(self, motor: Engine):
        self.motor = motor

    def criar_empresa(self, nome: str) -> int:
        nome = nome.strip()
        if not nome:
            raise ValueError("Informe o nome da empresa.")
        with self.motor.begin() as conexao:
            return conexao.execute(insert(empresas).values(nome=nome).returning(empresas.c.id)).scalar_one()

    def listar_empresas(self) -> list[dict]:
        with self.motor.connect() as conexao:
            return [dict(linha) for linha in conexao.execute(select(empresas).order_by(empresas.c.nome)).mappings()]

    def listar_importacoes_confirmadas(self, empresa_id: int) -> list[dict]:
        consulta = select(importacoes).where(importacoes.c.empresa_id == empresa_id,
            importacoes.c.status == "confirmada").order_by(importacoes.c.competencia.desc())
        with self.motor.connect() as conexao:
            return [dict(linha) for linha in conexao.execute(consulta).mappings()]

    def listar_revisoes(self, empresa_id: int, importacao_id: int) -> list[dict]:
        consulta = (select(revisoes_pares).join(importacoes)
                    .where(importacoes.c.empresa_id == empresa_id, importacoes.c.id == importacao_id,
                           importacoes.c.status == "confirmada"))
        with self.motor.connect() as conexao:
            return [dict(linha) for linha in conexao.execute(consulta).mappings()]

    def historico_auditoria(self, empresa_id: int, importacao_id: int) -> list[dict]:
        consulta = (select(revisoes_auditoria).join(importacoes)
                    .where(importacoes.c.empresa_id == empresa_id, importacoes.c.id == importacao_id,
                           importacoes.c.status == "confirmada").order_by(revisoes_auditoria.c.id.desc()))
        with self.motor.connect() as conexao:
            return [dict(linha) for linha in conexao.execute(consulta).mappings()]

    def registrar_revisao_auditoria(self, empresa_id: int, importacao_id: int, lancamento_id: int,
                                     tipo: str, estado: str, observacao: str = "") -> None:
        if tipo not in TIPOS_AUDITORIA.values() or estado not in {"pendente", "revisada"}:
            raise ValueError("Tipo ou estado de auditoria inválido.")
        if not isinstance(observacao, str) or len(observacao.strip()) > 1000:
            raise ValueError("A observação deve conter no máximo 1.000 caracteres.")
        with self.motor.begin() as conexao:
            conexao.execute(text("SET LOCAL lock_timeout = '5s'"))
            lote = conexao.execute(select(importacoes.c.id).where(importacoes.c.id == importacao_id,
                importacoes.c.empresa_id == empresa_id, importacoes.c.status == "confirmada").with_for_update()).scalar_one_or_none()
            if lote is None:
                raise ValueError("Importação confirmada não encontrada para a empresa.")
            linhas = [dict(x) for x in conexao.execute(select(lancamentos).where(
                lancamentos.c.importacao_id == importacao_id)).mappings()]
            revisadas = conexao.execute(select(revisoes_pares.c.debito_id, revisoes_pares.c.credito_id).where(
                revisoes_pares.c.importacao_id == importacao_id)).all()
            resultado = conciliar(linhas, [{"debito_id": x.debito_id, "credito_id": x.credito_id} for x in revisadas])
            ocorrencias = auditar(linhas, resultado)
            if not any(x["linha"]["id"] == lancamento_id and TIPOS_AUDITORIA[x["tipo"]] == tipo for x in ocorrencias):
                raise ValueError("A ocorrência não está mais disponível para revisão.")
            conexao.execute(insert(revisoes_auditoria).values(importacao_id=importacao_id,
                lancamento_id=lancamento_id, tipo=tipo, estado=estado, observacao=observacao.strip()))

    def confirmar_sugestao(self, empresa_id: int, importacao_id: int, debito_id: int, credito_id: int) -> None:
        with self.motor.begin() as conexao:
            conexao.execute(text("SET LOCAL lock_timeout = '5s'"))
            lote = conexao.execute(select(importacoes.c.id).where(importacoes.c.id == importacao_id,
                importacoes.c.empresa_id == empresa_id, importacoes.c.status == "confirmada").with_for_update()).scalar_one_or_none()
            if lote is None:
                raise ValueError("Importação confirmada não encontrada para a empresa.")
            linhas = [dict(x) for x in conexao.execute(select(lancamentos).where(
                lancamentos.c.importacao_id == importacao_id)).mappings()]
            revisadas = conexao.execute(select(revisoes_pares.c.debito_id, revisoes_pares.c.credito_id).where(
                revisoes_pares.c.importacao_id == importacao_id)).all()
            resultado = conciliar(linhas, [{"debito_id": par.debito_id, "credito_id": par.credito_id}
                                          for par in revisadas])
            candidatos = resultado["sugestoes"]
            sugerido = any(p["debito"]["id"] == debito_id and p["credito"]["id"] == credito_id for p in candidatos)
            ambiguos = {x["id"]: x for x in resultado["ambiguos"]}
            debito, credito = ambiguos.get(debito_id), ambiguos.get(credito_id)
            escolhido = bool(debito and credito and debito["tipo"] == "D" and credito["tipo"] == "C"
                and debito["data"] == credito["data"] and debito["valor_centavos"] == credito["valor_centavos"]
                and " ".join((debito.get("filial") or "").split()).casefold() ==
                    " ".join((credito.get("filial") or "").split()).casefold())
            if not sugerido and not escolhido:
                raise ValueError("O par não está mais disponível para confirmação.")
            conexao.execute(insert(revisoes_pares).values(importacao_id=importacao_id,
                debito_id=debito_id, credito_id=credito_id))

    def buscar_mapeamento(self, empresa_id: int, origem: str, estrutura: str) -> dict | None:
        with self.motor.connect() as conexao:
            return conexao.execute(select(mapeamentos.c.colunas).where(
                mapeamentos.c.empresa_id == empresa_id, mapeamentos.c.origem == origem,
                mapeamentos.c.estrutura == estrutura)).scalar_one_or_none()

    def importar_confirmado(self, empresa_id: int, competencia: str, arquivo: str, aba: str,
                            origem: str, estrutura: str, colunas: dict, itens: list[Lancamento]) -> int:
        if (not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", competencia or "")
                or not origem.strip() or len(origem) > 120 or not re.fullmatch(r"[0-9a-f]{64}", estrutura)
                or not itens):
            raise ValueError("Dados de importação incompletos ou inválidos.")
        if any(x.origem.arquivo != arquivo or x.origem.aba != aba or x.data.strftime("%Y-%m") != competencia for x in itens):
            raise ValueError("A origem ou a competência de um lançamento não corresponde ao lote.")
        if len({x.origem.numero_linha for x in itens}) != len(itens):
            raise ValueError("Há linhas de origem repetidas no lote.")
        with self.motor.begin() as conexao:
            empresa = conexao.execute(select(empresas.c.id).where(empresas.c.id == empresa_id).with_for_update()).scalar_one_or_none()
            if empresa is None:
                raise ValueError("Empresa não encontrada.")
            existente = conexao.execute(select(importacoes.c.id).where(
                importacoes.c.empresa_id == empresa_id, importacoes.c.competencia == competencia,
                importacoes.c.status == "confirmada")).first()
            if existente:
                raise ValueError("Já existe importação confirmada para esta empresa e competência.")
            lote = conexao.execute(insert(importacoes).values(empresa_id=empresa_id, competencia=competencia,
                arquivo=arquivo, aba=aba, status="confirmada").returning(importacoes.c.id)).scalar_one()
            conexao.execute(insert(lancamentos), [dict(importacao_id=lote, linha_origem=x.origem.numero_linha,
                data=x.data, conta_contabil=x.conta_contabil, valor_centavos=x.valor_centavos, tipo=x.tipo,
                historico=x.historico, filial=x.filial, dados_originais=x.dados_originais) for x in itens])
            instrucao = inserir_postgres(mapeamentos).values(empresa_id=empresa_id, origem=origem,
                estrutura=estrutura, colunas=colunas)
            conexao.execute(instrucao.on_conflict_do_update(
                index_elements=[mapeamentos.c.empresa_id, mapeamentos.c.origem, mapeamentos.c.estrutura],
                set_={"colunas": instrucao.excluded.colunas}))
            return lote

    def criar_importacao(self, empresa_id: int, competencia: str, arquivo: str, aba: str) -> int:
        with self.motor.begin() as conexao:
            return conexao.execute(insert(importacoes).values(
                empresa_id=empresa_id, competencia=competencia, arquivo=arquivo,
                aba=aba, status="rascunho",
            ).returning(importacoes.c.id)).scalar_one()

    def salvar_lancamentos(self, importacao_id: int, itens: list[Lancamento]) -> None:
        with self.motor.begin() as conexao:
            origem = conexao.execute(select(importacoes.c.arquivo, importacoes.c.aba, importacoes.c.status)
                                     .where(importacoes.c.id == importacao_id).with_for_update()).first()
            if origem is None or origem.status != "rascunho":
                raise ValueError("A importação não está disponível para revisão.")
            if any(item.origem.arquivo != origem.arquivo or item.origem.aba != origem.aba for item in itens):
                raise ValueError("A origem do lançamento difere da importação.")
            if itens:
                conexao.execute(insert(lancamentos), [
                    {"importacao_id": importacao_id, "linha_origem": item.origem.numero_linha,
                     "data": item.data, "conta_contabil": item.conta_contabil,
                     "valor_centavos": item.valor_centavos, "tipo": item.tipo,
                     "historico": item.historico, "filial": item.filial,
                     "dados_originais": item.dados_originais}
                    for item in itens
                ])

    def listar_lancamentos(self, empresa_id: int, importacao_id: int, somente_confirmada: bool = False) -> list[dict]:
        consulta = (select(lancamentos).join(importacoes)
                    .where(importacoes.c.empresa_id == empresa_id, importacoes.c.id == importacao_id)
                    .order_by(lancamentos.c.linha_origem))
        if somente_confirmada:
            consulta = consulta.where(importacoes.c.status == "confirmada")
        with self.motor.connect() as conexao:
            return [dict(linha) for linha in conexao.execute(consulta).mappings()]
