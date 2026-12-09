"""Conferência determinística de lançamentos confirmados, sem gravar decisões."""
from collections import defaultdict

TIPOS_AUDITORIA = {
    "Histórico vazio": "historico_vazio", "Possível duplicidade": "duplicidade",
    "Lançamento sem par": "sem_par", "Conciliação ambígua": "ambiguo",
    "Par sugerido para revisão": "sugestao", "Valor atípico": "valor_atipico",
}


def _texto(valor):
    return " ".join(str(valor or "").split()).casefold()


def conciliar(linhas: list[dict], revisoes: list[dict] | None = None) -> dict:
    """Pares únicos por data, centavos, histórico e filial; ambiguidades são manuais."""
    por_id = {x["id"]: x for x in linhas}
    usados, manuais = set(), []
    for revisao in revisoes or []:
        debito, credito = por_id.get(revisao["debito_id"]), por_id.get(revisao["credito_id"])
        if (not debito or not credito or debito["tipo"] != "D" or credito["tipo"] != "C"
                or debito["id"] in usados or credito["id"] in usados
                or debito["data"] != credito["data"] or debito["valor_centavos"] != credito["valor_centavos"]
                or _texto(debito.get("filial")) != _texto(credito.get("filial"))):
            raise ValueError("Revisão de conciliação inconsistente.")
        usados.update((debito["id"], credito["id"]))
        manuais.append({"debito": debito, "credito": credito})
    grupos = defaultdict(lambda: {"D": [], "C": []})
    contagem_original = defaultdict(lambda: {"D": 0, "C": 0})
    for linha in linhas:
        if linha["tipo"] not in ("D", "C") or not isinstance(linha["valor_centavos"], int):
            raise ValueError("Lançamento sem tipo ou valor válido para conciliação.")
        chave = (linha["data"], linha["valor_centavos"], _texto(linha.get("historico")), _texto(linha.get("filial")))
        contagem_original[chave][linha["tipo"]] += 1
        if linha["id"] in usados:
            continue
        grupos[chave][linha["tipo"]].append(linha)
    pares, restantes = [], []
    for chave, grupo in grupos.items():
        debitos, creditos = grupo["D"], grupo["C"]
        if (len(debitos) == len(creditos) == 1 and chave[2]
                and contagem_original[chave] == {"D": 1, "C": 1}):
            pares.append({"debito": debitos[0], "credito": creditos[0]})
        else:
            restantes.extend(debitos + creditos)
    candidatos = defaultdict(lambda: {"D": [], "C": []})
    for linha in restantes:
        chave = (linha["data"], linha["valor_centavos"], _texto(linha.get("filial")))
        candidatos[chave][linha["tipo"]].append(linha)
    sugestoes, sem_par, ambiguos = [], [], []
    for grupo in candidatos.values():
        debitos, creditos = grupo["D"], grupo["C"]
        if len(debitos) == len(creditos) == 1:
            sugestoes.append({"debito": debitos[0], "credito": creditos[0]})
        elif debitos and creditos:
            ambiguos.extend(debitos + creditos)
        else:
            sem_par.extend(debitos + creditos)
    return {"pares": pares, "revisados": manuais, "sugestoes": sugestoes, "sem_par": sem_par, "ambiguos": ambiguos}


def auditar(linhas: list[dict], resultado: dict) -> list[dict]:
    """Sinaliza ocorrências; os avisos não determinam irregularidade contábil."""
    ocorrencias = []
    agrupados = defaultdict(list)
    for linha in linhas:
        chave = (linha["data"], linha["conta_contabil"], linha["valor_centavos"], linha["tipo"])
        agrupados[chave].append(linha)
        if not _texto(linha.get("historico")):
            ocorrencias.append({"tipo": "Histórico vazio", "linha": linha})
    for grupo in agrupados.values():
        if len(grupo) > 1:
            ocorrencias.extend({"tipo": "Possível duplicidade", "linha": linha} for linha in grupo)
    ocorrencias.extend({"tipo": "Lançamento sem par", "linha": linha} for linha in resultado["sem_par"])
    ocorrencias.extend({"tipo": "Conciliação ambígua", "linha": linha} for linha in resultado["ambiguos"])
    for sugestao in resultado["sugestoes"]:
        ocorrencias.extend({"tipo": "Par sugerido para revisão", "linha": sugestao[tipo]} for tipo in ("debito", "credito"))
    if len(linhas) >= 10:
        n = len(linhas)
        soma = sum(linha["valor_centavos"] for linha in linhas)
        dispersao = n * sum(linha["valor_centavos"] ** 2 for linha in linhas) - soma ** 2
        if dispersao > 0:
            for linha in linhas:
                if (n * linha["valor_centavos"] - soma) ** 2 > 9 * dispersao:
                    ocorrencias.append({"tipo": "Valor atípico", "linha": linha})
    return ocorrencias
