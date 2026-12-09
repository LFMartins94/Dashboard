"""Tela inicial da base v2, sem acesso a dados ou serviços externos."""

import streamlit as st
import hashlib
import os
from datetime import timezone
from dotenv import dotenv_values
from contaview_v2.interface.acesso import exigir_login
from contaview_v2.servicos.planilhas import conferir, inspecionar, sugerir_em_cascata, assinatura_estrutura, preparar_lancamentos
from contaview_v2.adaptadores.banco import criar_motor
from contaview_v2.adaptadores.configuracao import ConfiguracaoBanco
from contaview_v2.adaptadores.repositorio import Repositorio
from contaview_v2.adaptadores.repositorio_assistente import criar_repositorio_assistente_staging
from contaview_v2.servicos.conferencia import conciliar, auditar, TIPOS_AUDITORIA
from contaview_v2.servicos.exportacao import gerar_excel_conferencia
from contaview_v2.servicos.assistente import PERGUNTAS, responder


def _formatar_centavos(valor: int) -> str:
    return f"R$ {valor // 100:,}".replace(",", ".") + f",{valor % 100:02d}"

st.set_page_config(page_title="ContaView", layout="wide")
exigir_login()
st.title("ContaView")
st.info("Ambiente de testes: utilize somente arquivos fictícios.")
motor = criar_motor(ConfiguracaoBanco(ambiente="staging", database_url=st.secrets["CONTAVIEW_V2_STAGING_URL"]))
repositorio = Repositorio(motor)
try:
    empresas = repositorio.listar_empresas()
except Exception:
    st.error("Não foi possível carregar as empresas. Tente novamente mais tarde.")
    st.stop()
if not empresas:
    st.warning("Cadastre uma empresa de teste para importar.")
with st.expander("Cadastrar empresa fictícia"):
    with st.form("nova_empresa_v2"):
        nome_empresa = st.text_input("Nome da empresa fictícia")
        cadastrar = st.form_submit_button("Cadastrar empresa")
    if cadastrar:
        try:
            repositorio.criar_empresa(nome_empresa)
        except Exception:
            st.error("Não foi possível cadastrar a empresa. Verifique o nome informado.")
        else:
            st.success("Empresa cadastrada.")
            st.rerun()
if not empresas:
    st.stop()
empresa_nome = st.selectbox("Empresa", [x["nome"] for x in empresas])
empresa_id = next(x["id"] for x in empresas if x["nome"] == empresa_nome)
with st.expander("Conciliação e auditoria"):
    try:
        lotes = repositorio.listar_importacoes_confirmadas(empresa_id)
    except Exception:
        st.error("Não foi possível carregar as importações confirmadas.")
        lotes = []
    if lotes:
        rotulos = {lote["id"]: f"{lote['competencia'][5:7]}/{lote['competencia'][:4]} — {lote['arquivo']} — {lote['aba']}" for lote in lotes}
        lote_id = st.selectbox("Importação confirmada", list(rotulos), format_func=rotulos.get)
        if st.button("Executar conferência"):
            st.session_state["v2_conferencia"] = (empresa_id, lote_id)
        if st.session_state.get("v2_conferencia") == (empresa_id, lote_id):
            try:
                if st.session_state.pop("v2_par_confirmado", None) == (empresa_id, lote_id):
                    st.success("Par confirmado e salvo.")
                if st.session_state.pop("v2_auditoria_atualizada", None) == (empresa_id, lote_id):
                    st.success("Revisão da ocorrência registrada.")
                dados = repositorio.listar_lancamentos(empresa_id, lote_id, somente_confirmada=True)
                if not dados:
                    raise ValueError("A importação não contém lançamentos disponíveis.")
                revisoes = repositorio.listar_revisoes(empresa_id, lote_id)
                resultado = conciliar(dados, revisoes)
                ocorrencias = auditar(dados, resultado)
                historico = repositorio.historico_auditoria(empresa_id, lote_id)
                lote_selecionado = next(lote for lote in lotes if lote["id"] == lote_id)
                try:
                    excel = gerar_excel_conferencia(empresa_nome, lote_selecionado, dados, resultado, ocorrencias, historico)
                    st.download_button("Baixar conferência e auditoria em Excel", excel,
                        file_name="contaview_conferencia.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
                except ValueError as exc:
                    st.warning(f"Não foi possível gerar o Excel: {exc}")
                except Exception:
                    st.warning("Não foi possível gerar o Excel. Tente executar a conferência novamente.")
                st.write(f"Pares automáticos: {len(resultado['pares'])}. Confirmados manualmente: {len(resultado['revisados'])}. Sugestões: {len(resultado['sugestoes'])}. Sem par: {len(resultado['sem_par'])}. Ambíguos: {len(resultado['ambiguos'])}.")
                st.caption("Pares confirmados são salvos. Múltiplos candidatos exigem escolha manual.")
                if resultado["sugestoes"]:
                    st.write("Sugestões para conferência manual")
                    st.dataframe([{"Linha débito": p["debito"]["linha_origem"], "Linha crédito": p["credito"]["linha_origem"],
                                   "Histórico débito": p["debito"]["historico"], "Histórico crédito": p["credito"]["historico"]}
                                  for p in resultado["sugestoes"]], hide_index=True)
                    opcoes_pares = {(p["debito"]["id"], p["credito"]["id"]):
                                    f"Débito linha {p['debito']['linha_origem']} / crédito linha {p['credito']['linha_origem']}"
                                    for p in resultado["sugestoes"]}
                    par = st.selectbox("Sugestão revisada", list(opcoes_pares), format_func=opcoes_pares.get)
                    if st.button("Confirmar par selecionado"):
                        repositorio.confirmar_sugestao(empresa_id, lote_id, par[0], par[1])
                        st.session_state["v2_par_confirmado"] = (empresa_id, lote_id)
                        st.rerun()
                if resultado["ambiguos"]:
                    st.write("Revisão de múltiplos candidatos")
                    debitos = [x for x in resultado["ambiguos"] if x["tipo"] == "D"]
                    creditos = [x for x in resultado["ambiguos"] if x["tipo"] == "C"]
                    if debitos and creditos:
                        opcoes_debito = {x["id"]: x for x in debitos}
                        debito_id = st.selectbox("Débito para revisão", list(opcoes_debito),
                            format_func=lambda i: f"Linha {opcoes_debito[i]['linha_origem']} — {opcoes_debito[i]['data'].strftime('%d/%m/%Y')} — {_formatar_centavos(opcoes_debito[i]['valor_centavos'])} — Conta {opcoes_debito[i]['conta_contabil']} — {opcoes_debito[i]['historico']}")
                        selecionado = opcoes_debito[debito_id]
                        compat = {x["id"]: x for x in creditos if x["data"] == selecionado["data"]
                            and x["valor_centavos"] == selecionado["valor_centavos"]
                            and " ".join((x.get("filial") or "").split()).casefold() ==
                                " ".join((selecionado.get("filial") or "").split()).casefold()}
                        if compat:
                            credito_id = st.selectbox("Crédito correspondente", list(compat),
                                format_func=lambda i: f"Linha {compat[i]['linha_origem']} — Conta {compat[i]['conta_contabil']} — {compat[i]['historico']}")
                            if st.button("Confirmar escolha manual"):
                                repositorio.confirmar_sugestao(empresa_id, lote_id, debito_id, credito_id)
                                st.session_state["v2_par_confirmado"] = (empresa_id, lote_id)
                                st.rerun()
                if ocorrencias:
                    estados = {}
                    for evento in historico:
                        estados.setdefault((evento["lancamento_id"], evento["tipo"]), evento)
                    st.dataframe([{"Ocorrência": o["tipo"], "Linha de origem": o["linha"]["linha_origem"],
                                   "Data": o["linha"]["data"].strftime("%d/%m/%Y"), "Conta": o["linha"]["conta_contabil"],
                                   "Tipo": o["linha"]["tipo"],
                                   "Valor": _formatar_centavos(o['linha']['valor_centavos']),
                                   "Revisão": "Revisada" if estados.get((o["linha"]["id"], TIPOS_AUDITORIA[o["tipo"]]), {}).get("estado") == "revisada" else "Pendente"}
                                  for o in ocorrencias], hide_index=True)
                    opcoes = {(o["linha"]["id"], TIPOS_AUDITORIA[o["tipo"]]): o for o in ocorrencias}
                    with st.form("revisao_auditoria_v2"):
                        selecionada = st.selectbox("Ocorrência para revisão", list(opcoes),
                            format_func=lambda k: f"Linha {opcoes[k]['linha']['linha_origem']} — {opcoes[k]['tipo']}")
                        observacao = st.text_area("Observação da revisão (opcional)", max_chars=1000)
                        revisar = st.form_submit_button("Marcar como revisada")
                        reabrir = st.form_submit_button("Reabrir como pendente")
                    if revisar or reabrir:
                        repositorio.registrar_revisao_auditoria(empresa_id, lote_id, selecionada[0], selecionada[1],
                            "revisada" if revisar else "pendente", observacao)
                        st.session_state["v2_auditoria_atualizada"] = (empresa_id, lote_id)
                        st.rerun()
                    if historico:
                        st.write("Histórico de revisões")
                        linhas_origem = {linha["id"]: linha["linha_origem"] for linha in dados}
                        nomes_tipos = {codigo: nome for nome, codigo in TIPOS_AUDITORIA.items()}
                        st.dataframe([{"Linha de origem": linhas_origem.get(e["lancamento_id"], ""),
                            "Ocorrência": nomes_tipos.get(e["tipo"], e["tipo"]),
                            "Estado": "Revisada" if e["estado"] == "revisada" else "Pendente",
                            "Registrado em (UTC)": e["criado_em"].astimezone(timezone.utc).strftime("%d/%m/%Y %H:%M"),
                            "Observação": e["observacao"]} for e in historico], hide_index=True)
                else:
                    st.success("Nenhuma ocorrência foi identificada pelas verificações disponíveis.")
            except Exception:
                st.error("Não foi possível concluir a conferência. Tente novamente mais tarde.")
    else:
        st.info("Nenhuma importação confirmada disponível para esta empresa.")
with st.expander("Assistente de consulta"):
    st.caption("Consultas somente de leitura. A IA recebe apenas resultados agregados; não recebe nomes, históricos ou documentos dos lançamentos.")
    if lotes:
        lote_assistente = st.selectbox("Importação para consulta", list(rotulos), format_func=rotulos.get,
                                      key="v2_lote_assistente")
        contexto = (empresa_id, lote_assistente)
        if st.session_state.get("v2_contexto_assistente") != contexto:
            st.session_state.pop("v2_resposta_assistente", None)
            st.session_state["v2_contexto_assistente"] = contexto
        pergunta = st.selectbox("O que deseja consultar?", list(PERGUNTAS))
        if st.button("Consultar assistente"):
            st.session_state.pop("v2_resposta_assistente", None)
            repositorio_leitura = None
            try:
                chave = st.secrets.get("OPENAI_API_KEY") or os.getenv("OPENAI_API_KEY") or dotenv_values(".env").get("OPENAI_API_KEY")
                url_leitura = (st.secrets.get("CONTAVIEW_V2_STAGING_LEITURA_URL") or
                               os.getenv("CONTAVIEW_V2_STAGING_LEITURA_URL") or
                               dotenv_values(".env.staging.assistente").get("CONTAVIEW_V2_STAGING_LEITURA_URL"))
                repositorio_leitura = criar_repositorio_assistente_staging(url_leitura, st.secrets["CONTAVIEW_V2_STAGING_URL"])
                resposta, fontes = responder(repositorio_leitura, empresa_id, lote_assistente, pergunta, chave)
                st.session_state["v2_resposta_assistente"] = (pergunta, resposta, fontes)
            except ValueError as exc:
                st.error(str(exc))
            except Exception:
                st.error("Não foi possível consultar o assistente. Verifique a chave, o acesso ao modelo e a conexão.")
            finally:
                if repositorio_leitura is not None:
                    repositorio_leitura.motor.dispose()
        if st.session_state.get("v2_resposta_assistente"):
            pergunta_anterior, resposta, fontes = st.session_state["v2_resposta_assistente"]
            st.write(pergunta_anterior)
            st.write(resposta)
            st.write("Dados consultados")
            st.json(fontes)
            st.caption("Confira os dados consultados antes de tomar decisões contábeis.")
    else:
        st.info("Importe e confirme um lote para consultar o assistente.")
competencia = st.text_input("Competência da importação (AAAA-MM)")
origem = st.text_input("Origem do arquivo", help="Informe o sistema ou modelo de planilha para reaproveitar o mapeamento.")
arquivo = st.file_uploader("Selecionar planilha para prévia", type=["xlsx", "xls", "csv"])
if arquivo is not None:
    resultado = inspecionar(arquivo.name, arquivo.getvalue())
    if not resultado["sucesso"]:
        st.error(resultado["erro"])
    else:
        abas = resultado["abas"]
        nome = st.selectbox("Aba", [aba["nome"] for aba in abas])
        aba = next(aba for aba in abas if aba["nome"] == nome)
        ajuste = st.checkbox("Definir manualmente a linha de cabeçalho")
        if ajuste:
            linha_cabecalho = st.number_input("Linha do cabeçalho (0 para arquivo sem cabeçalho)", min_value=0, value=1, step=1)
            ajustada = inspecionar(arquivo.name, arquivo.getvalue(), int(linha_cabecalho), nome)
            if not ajustada["sucesso"]:
                st.error(ajustada["erro"])
                st.stop()
            aba = next(item for item in ajustada["abas"] if item["nome"] == nome)
        st.caption(f"Cabeçalho sugerido: linha {aba['linha_cabecalho']}. Registros: {aba['total_linhas']}.")
        rotulo_linha = "Linha de origem"
        while rotulo_linha in aba["cabecalhos"]:
            rotulo_linha += " (planilha)"
        st.dataframe([{rotulo_linha: linha["numero_linha"], **linha["valores"]}
                      for linha in aba["linhas"][:100]], hide_index=True)
        st.info("Confira os dados e o mapeamento antes de confirmar a importação.")
        metodo, sugestoes = sugerir_em_cascata(aba)
        estrutura = assinatura_estrutura(aba)
        if origem.strip():
            try:
                salvo = repositorio.buscar_mapeamento(empresa_id, origem.strip(), estrutura)
                if salvo:
                    sugestoes = salvo
                    metodo = "mapeamento confirmado anteriormente"
            except Exception:
                st.error("Não foi possível consultar o mapeamento salvo.")
                st.stop()
        st.caption(f"Sugestão de leitura: {metodo}. Confirme os campos abaixo.")
        campos = {"data": "Data", "valor": "Valor", "conta_contabil": "Conta contábil",
                  "tipo": "Tipo C/D", "debito": "Débito", "credito": "Crédito", "descricao": "Histórico", "filial": "Filial"}
        with st.form("mapeamento_v2"):
            opcoes = ["Não mapear", *aba["cabecalhos"]]
            escolhas = {}
            for campo, titulo in campos.items():
                sugerida = sugestoes.get(campo)
                indice = opcoes.index(sugerida) if sugerida in opcoes else 0
                escolhas[campo] = st.selectbox(titulo, opcoes, index=indice)
            aceitar_duplicidades = st.checkbox("Revisei e aceito as possíveis duplicidades deste arquivo")
            confirmado = st.form_submit_button("Conferir mapeamento")
        if confirmado:
            try:
                mapeamento = {k: v for k, v in escolhas.items() if v != "Não mapear"}
                linhas = conferir(aba, mapeamento, competencia.strip() or None)
                pendentes = sum(bool(linha["pendencias"]) for linha in linhas)
                st.write(f"Linhas para revisão: {pendentes} de {len(linhas)}.")
                st.dataframe([{"Linha de origem": linha["numero_linha"], "Data": linha["data"],
                               "Valor": str(linha["valor"]) if linha["valor"] is not None else "", "Tipo": linha["tipo"],
                               "Pendências": "; ".join(linha["pendencias"])}
                              for linha in linhas[:100]], hide_index=True)
                outras_pendencias = any(any(p != "Possível duplicidade no arquivo." or not aceitar_duplicidades
                                             for p in linha["pendencias"]) for linha in linhas)
                if outras_pendencias:
                    st.session_state.pop("v2_importacao_revisada", None)
                else:
                    st.session_state["v2_importacao_revisada"] = {
                        "chave": (hashlib.sha256(arquivo.getvalue()).hexdigest(), aba["nome"], aba["linha_cabecalho"], empresa_id,
                                  competencia.strip(), origem.strip()), "mapa": mapeamento,
                        "aceitar_duplicidades": aceitar_duplicidades}
            except ValueError as exc:
                st.session_state.pop("v2_importacao_revisada", None)
                st.error(str(exc))
        chave = (hashlib.sha256(arquivo.getvalue()).hexdigest(), aba["nome"], aba["linha_cabecalho"], empresa_id,
                 competencia.strip(), origem.strip())
        revisada = st.session_state.get("v2_importacao_revisada")
        if revisada and revisada["chave"] == chave:
            st.write("Mapeamento revisado:", revisada["mapa"])
            if revisada["aceitar_duplicidades"]:
                st.warning("A revisão incluiu a aceitação explícita de possíveis duplicidades.")
            if st.button("Confirmar e gravar importação", type="primary"):
                try:
                    if not origem.strip():
                        raise ValueError("Informe a origem do arquivo.")
                    itens = preparar_lancamentos(arquivo.name, aba, revisada["mapa"], competencia.strip(),
                                                  revisada["aceitar_duplicidades"])
                    lote = repositorio.importar_confirmado(empresa_id, competencia.strip(), arquivo.name,
                        aba["nome"], origem.strip(), estrutura, revisada["mapa"], itens)
                except ValueError as exc:
                    st.error(str(exc))
                except Exception:
                    st.error("Não foi possível gravar a importação. Verifique os dados e tente novamente.")
                else:
                    st.session_state.pop("v2_importacao_revisada", None)
                    st.success(f"Importação {lote} confirmada com {len(itens)} lançamentos.")
