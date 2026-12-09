"""Prévia em memória, sem persistência ou confirmação contábil automática."""
from io import BytesIO
from pathlib import PurePath
import re
import hashlib
import json
import copy
from decimal import Decimal, InvalidOperation

import pandas as pd

from contaview.logic.parsers import inspecionar_planilha
from contaview.logic.importacao import preparar_linhas_mapeadas
from contaview.logic.mapeamento_colunas import mapear_colunas
from contaview.logic.parsers import _resolver_coluna, _detectar_indices_posicionais
from contaview_v2.dominio.modelos import Lancamento, OrigemLinha


def inspecionar(nome: str, conteudo: bytes, linha_cabecalho: int | None = None, aba_alvo: str | None = None) -> dict:
    nome = PurePath(nome).name
    if not nome.lower().endswith((".xlsx", ".xls", ".csv")):
        return {"sucesso": False, "erro": "Selecione uma planilha XLSX, XLS ou CSV."}
    if not conteudo:
        return {"sucesso": False, "erro": "O arquivo está vazio."}
    arquivo = BytesIO(conteudo)
    arquivo.name = nome
    return inspecionar_planilha(arquivo, linha_cabecalho=linha_cabecalho, aba_alvo=aba_alvo)


def sugerir_colunas(cabecalhos: list[str]) -> dict[str, str]:
    sugestoes = {}
    for origem, destino in mapear_colunas(cabecalhos).items():
        destino = "descricao" if destino == "historico" else destino
        if destino in {"data", "valor", "conta_contabil", "tipo", "descricao", "filial", "debito", "credito"}:
            sugestoes.setdefault(destino, origem)
    return sugestoes


def assinatura_estrutura(aba: dict) -> str:
    dados = json.dumps(aba["cabecalhos"], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(dados.encode("utf-8")).hexdigest()


def sugerir_em_cascata(aba: dict) -> tuple[str, dict[str, str]]:
    cabecalhos = aba["cabecalhos"]
    exato = {}
    for campo in ("data", "valor", "conta_contabil", "tipo", "historico", "filial"):
        indice = _resolver_coluna(cabecalhos, campo)
        if indice is not None:
            exato["descricao" if campo == "historico" else campo] = cabecalhos[indice]
    if aba.get("celula_delimitada"):
        if not aba["linha_cabecalho"]:
            dados = pd.DataFrame([[linha["valores"].get(c, "") for c in cabecalhos]
                                  for linha in aba["linhas"][:20]])
            if not dados.empty:
                indices = _detectar_indices_posicionais(dados)
                exato = {("descricao" if k == "historico" else k): cabecalhos[v]
                         for k, v in indices.items() if v is not None and v < len(cabecalhos)}
        return "delimitado em célula", exato
    if aba["linha_cabecalho"] and "data" in exato and "valor" in exato:
        return "cabeçalho nomeado", exato
    if not aba["linha_cabecalho"]:
        amostra = pd.DataFrame([[linha["valores"].get(c, "") for c in cabecalhos]
                                for linha in aba["linhas"][:20]])
        if not amostra.empty:
            indices = _detectar_indices_posicionais(amostra)
            sugestoes = {("descricao" if k == "historico" else k): cabecalhos[v]
                         for k, v in indices.items() if v is not None and v < len(cabecalhos)}
            if sugestoes.get("data") and sugestoes.get("valor"):
                return "posicional", sugestoes
    return "mapeamento por similaridade", sugerir_colunas(cabecalhos)


def valor_exato(valor) -> Decimal | None:
    texto = str(valor if valor is not None else "").strip().replace("R$", "").replace(" ", "")
    if not texto or texto.startswith(("-", "(")):
        return None
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+,\d{1,2}", texto):
        texto = texto.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(?:,\d{3})+\.\d{1,2}", texto):
        texto = texto.replace(",", "")
    elif re.fullmatch(r"\d+(?:[,.]\d{1,2})?", texto):
        texto = texto.replace(",", ".")
    else:
        return None
    try:
        valor_decimal = Decimal(texto)
        return valor_decimal if valor_decimal <= Decimal("92233720368547758.07") else None
    except InvalidOperation:
        return None


def conferir(aba: dict, mapeamento: dict[str, str], periodo: str | None) -> list[dict]:
    if periodo and not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", periodo):
        raise ValueError("Informe a competência no formato AAAA-MM.")
    separado = bool({"debito", "credito"} & set(mapeamento))
    if not {"data", "conta_contabil"}.issubset(mapeamento):
        raise ValueError("Mapeie data e conta contábil.")
    if separado and ({"valor", "tipo"} & set(mapeamento)):
        raise ValueError("Use valor e tipo C/D ou colunas de débito e crédito, sem misturar os dois formatos.")
    if not separado and not {"valor", "tipo"}.issubset(mapeamento):
        raise ValueError("Mapeie valor e tipo C/D ou colunas de débito e crédito.")
    if len(set(mapeamento.values())) != len(mapeamento):
        raise ValueError("Cada coluna pode ser usada em apenas um campo.")
    if any(coluna not in aba["cabecalhos"] for coluna in mapeamento.values()):
        raise ValueError("Há uma coluna de mapeamento fora da aba selecionada.")
    linhas_originais = aba["linhas"]
    if separado:
        linhas_originais = copy.deepcopy(linhas_originais)
        mapa_processamento = {k: v for k, v in mapeamento.items() if k not in {"debito", "credito"}}
        mapa_processamento.update(valor="__v2_valor_derivado", tipo="__v2_tipo_derivado")
        problemas = set()
        for linha in linhas_originais:
            valores = linha["valores"]
            escolhidos = []
            invalido = False
            for campo, tipo in (("debito", "D"), ("credito", "C")):
                bruto = valores.get(mapeamento.get(campo, ""), "")
                if str(bruto).strip():
                    valor = valor_exato(bruto)
                    if valor is None:
                        invalido = True
                    elif valor != 0:
                        escolhidos.append((valor, tipo))
            if invalido or len(escolhidos) != 1:
                problemas.add(linha["numero_linha"])
            valor, tipo = escolhidos[0] if len(escolhidos) == 1 and not invalido else (None, "")
            valores["__v2_valor_derivado"] = str(valor) if valor is not None else ""
            valores["__v2_tipo_derivado"] = tipo
    else:
        mapa_processamento = mapeamento
        problemas = set()
    linhas = preparar_linhas_mapeadas(linhas_originais, mapa_processamento, "lancamentos", periodo)
    for linha in linhas:
        valor = valor_exato(linha["dados_brutos"].get(mapa_processamento["valor"]))
        if linha["numero_linha"] in problemas:
            linha["pendencias"].append("Informe somente um valor válido de débito ou crédito na linha.")
            linha["status"] = "pendente"
        if valor is None:
            linha["pendencias"].append("Valor inválido ou com precisão ambígua; revise a origem.")
            linha["status"] = "pendente"
        linha["valor"] = valor
    return linhas


def preparar_lancamentos(nome: str, aba: dict, mapeamento: dict[str, str], periodo: str,
                         aceitar_duplicidades: bool = False) -> list[Lancamento]:
    if not periodo:
        raise ValueError("Informe a competência antes de importar.")
    linhas = conferir(aba, mapeamento, periodo)
    duplicidade = "Possível duplicidade no arquivo."
    if not linhas or any(any(p != duplicidade or not aceitar_duplicidades for p in linha["pendencias"]) for linha in linhas):
        raise ValueError("Há linhas pendentes; revise o arquivo antes de confirmar.")
    originais = {x["numero_linha"]: x for x in aba["linhas"]}
    return [Lancamento(origem=OrigemLinha(arquivo=nome, aba=aba["nome"], numero_linha=x["numero_linha"]),
        data=x["data"], conta_contabil=x["conta_contabil"], valor_centavos=int(x["valor"] * 100), tipo=x["tipo"],
        historico=x["descricao"], filial=x["filial"] or "", dados_originais={"colunas": originais[x["numero_linha"]]["valores"],
            "celulas": originais[x["numero_linha"]].get("celulas_originais", []),
            "duplicidade_confirmada": duplicidade in x["pendencias"] and aceitar_duplicidades}) for x in linhas]
