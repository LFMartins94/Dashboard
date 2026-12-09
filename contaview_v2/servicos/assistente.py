"""Consultas agregadas e ferramentas somente de leitura para o assistente."""
import json

from openai import OpenAI

from contaview_v2.servicos.conferencia import auditar, conciliar

MODELO_PADRAO = "gpt-6-luna"
PERGUNTAS = {
    "Quais são os totais de débito e crédito?": "resumo_lancamentos",
    "Como está a conciliação deste lote?": "resumo_conciliacao",
    "Quais tipos de ocorrência precisam de revisão?": "resumo_auditoria",
}


def _reais(centavos):
    sinal = "-" if centavos < 0 else ""
    centavos = abs(centavos)
    return f"{sinal}R$ {centavos // 100:,}".replace(",", ".") + f",{centavos % 100:02d}"


def consultar_ferramenta(repositorio, empresa_id, lote_id, nome):
    """Busca dados do contexto confirmado; retorna somente contagens e valores agregados."""
    if nome not in PERGUNTAS.values():
        raise ValueError("Ferramenta indisponível.")
    lotes = repositorio.listar_importacoes_confirmadas(empresa_id)
    if not any(lote["id"] == lote_id for lote in lotes):
        raise ValueError("Importação confirmada não encontrada para a empresa selecionada.")
    linhas = repositorio.listar_lancamentos(empresa_id, lote_id, somente_confirmada=True)
    if not linhas:
        return {"situacao": "Não há lançamentos disponíveis para o lote selecionado."}
    if nome == "resumo_lancamentos":
        debitos = sum(linha["valor_centavos"] for linha in linhas if linha["tipo"] == "D")
        creditos = sum(linha["valor_centavos"] for linha in linhas if linha["tipo"] == "C")
        return {"quantidade_lancamentos": len(linhas), "total_debitos": _reais(debitos),
                "total_creditos": _reais(creditos), "diferenca_debitos_menos_creditos": _reais(debitos - creditos)}
    resultado = conciliar(linhas, repositorio.listar_revisoes(empresa_id, lote_id))
    if nome == "resumo_conciliacao":
        return {"pares_automaticos": len(resultado["pares"]), "pares_confirmados_manualmente": len(resultado["revisados"]),
                "pares_sugeridos_pendentes": len(resultado["sugestoes"]), "lancamentos_sem_par": len(resultado["sem_par"]),
                "lancamentos_ambiguos": len(resultado["ambiguos"])}
    ocorrencias = auditar(linhas, resultado)
    historico = repositorio.historico_auditoria(empresa_id, lote_id)
    from contaview_v2.servicos.conferencia import TIPOS_AUDITORIA
    estados = {}
    for evento in historico:
        estados.setdefault((evento["lancamento_id"], evento["tipo"]), evento["estado"])
    tipos = {}
    for ocorrencia in ocorrencias:
        chave = (ocorrencia["linha"]["id"], TIPOS_AUDITORIA[ocorrencia["tipo"]])
        if estados.get(chave) != "revisada":
            tipos[ocorrencia["tipo"]] = tipos.get(ocorrencia["tipo"], 0) + 1
    return {"ocorrencias_pendentes_por_tipo": tipos,
            "aviso": "Ocorrências são indicações para revisão, não prova de irregularidade."}


def responder(repositorio, empresa_id, lote_id, pergunta, chave_api, *, cliente=None, modelo=MODELO_PADRAO):
    """Força uma ferramenta sem parâmetros, valida a chamada e só envia agregados."""
    nome = PERGUNTAS.get(pergunta)
    if not nome:
        raise ValueError("Selecione uma consulta disponível.")
    if not chave_api and cliente is None:
        raise ValueError("Configure a chave da OpenAI nos segredos do aplicativo.")
    cliente = cliente or OpenAI(api_key=chave_api, timeout=30.0, max_retries=0)
    ferramenta = {"type": "function", "function": {"name": nome,
        "description": "Consulta agregados do lote já selecionado no servidor, sem dados identificáveis.",
        "parameters": {"type": "object", "properties": {}, "additionalProperties": False}, "strict": True}}
    mensagens = [
        {"role": "system", "content": "Responda em português usando somente a ferramenta disponível. Não invente dados nem conclua irregularidades. Valores financeiros são em reais. Não execute ações ou aprove lançamentos."},
        {"role": "user", "content": pergunta},
    ]
    comum = {"model": modelo, "reasoning_effort": "none", "store": False, "max_completion_tokens": 500}
    primeira = cliente.chat.completions.create(**comum, messages=mensagens, tools=[ferramenta],
        tool_choice={"type": "function", "function": {"name": nome}}, parallel_tool_calls=False)
    mensagem = primeira.choices[0].message
    chamadas = mensagem.tool_calls or []
    if len(chamadas) != 1 or chamadas[0].type != "function" or chamadas[0].function.name != nome:
        raise ValueError("A consulta solicitada pelo assistente não é permitida.")
    try:
        argumentos = json.loads(chamadas[0].function.arguments)
    except (TypeError, ValueError) as exc:
        raise ValueError("A consulta solicitada pelo assistente é inválida.") from exc
    if argumentos != {}:
        raise ValueError("A consulta solicitada pelo assistente contém parâmetros não permitidos.")
    dados = consultar_ferramenta(repositorio, empresa_id, lote_id, nome)
    mensagens.extend([
        {"role": "assistant", "content": None, "tool_calls": [{"id": chamadas[0].id, "type": "function",
            "function": {"name": nome, "arguments": "{}"}}]},
        {"role": "tool", "tool_call_id": chamadas[0].id, "content": json.dumps(dados, ensure_ascii=False)},
    ])
    final = cliente.chat.completions.create(**comum, messages=mensagens, tools=[ferramenta], tool_choice="none")
    resposta = final.choices[0].message.content
    if not isinstance(resposta, str) or not resposta.strip():
        raise ValueError("O assistente não retornou uma resposta.")
    return resposta.strip(), dados
