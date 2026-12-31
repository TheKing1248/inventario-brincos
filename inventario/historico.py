"""O Histórico de manejos: os dias de curral, o que cada animal recebeu num dia e a vida de um animal.

Um "dia de curral" são os manejos feitos juntos (as vacinas e a pesagem do mesmo trabalho): aparece como um só.
As mesmas regras estão no aplicativo do celular (Past.kt): mudou aqui, mudar lá.
"""

from datetime import date, datetime

from inventario import manejo as M
from inventario import rebanho as R

DIAS_DO_FALTARAM = 7        # depois disto, o lote de hoje já não diz quem devia ter passado naquele dia
_SEMANA = ("Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom")


def _dia(texto):
    return datetime.strptime(texto[:10], "%Y-%m-%d").date()


def dia_falado(texto, hoje=None):
    """'Hoje', 'Ontem', 'Seg 28/12' na última semana, '18/12' neste ano e '27/09/25' nos outros."""
    try:
        d = _dia(texto)
    except (ValueError, TypeError):
        return texto or ""
    hoje = hoje or date.today()
    dias = (hoje - d).days
    if dias == 0:
        return "Hoje"
    if dias == 1:
        return "Ontem"
    if 2 <= dias <= 6:
        return f"{_SEMANA[d.weekday()]} {d:%d/%m}"
    return f"{d:%d/%m}" if d.year == hoje.year else f"{d:%d/%m/%y}"


def curto(m):
    """O manejo dentro de um dia de curral: só o produto na vacina e no remédio ("Raiva"), o título no resto."""
    return m["produto"] if m["tipo"] in (M.VACINA, M.REMEDIO) and m["produto"] else M.titulo(m)


def kg(valor):
    """'385,5' -> 385.5; None quando não é um peso."""
    try:
        return float((valor or "").split(" ")[0].replace(",", "."))
    except ValueError:
        return None


def kg_texto(peso):
    return (f"{peso:.0f}" if peso == int(peso) else f"{peso:.1f}".replace(".", ",")) + " kg"


def trabalhos(banco):
    """Os dias de curral que têm animal, o mais recente primeiro: [[manejo, ...], ...]."""
    juntos = {}
    for m in M.listar(banco):
        if m["animais"]:
            juntos.setdefault(m["lote"] or f"só {m['id']}", []).append(m)
    return [sorted(grupo, key=lambda m: m["id"]) for grupo in juntos.values()]


def cartao(banco, juntos, hoje=None):
    """Um dia de curral numa linha da lista."""
    m = juntos[0]
    animais = m["animais"] if len(juntos) == 1 else len(M.animais_do_trabalho(banco, juntos))
    nomes = list(dict.fromkeys((M.titulo(x) if len(juntos) == 1 else curto(x)) for x in juntos))
    return {"id": m["id"], "dia": dia_falado(m["data"], hoje), "fazenda": m["fazenda"] or "", "animais": animais,
            "tipos": sorted({x["tipo"] for x in juntos}), "partes": " · ".join(nomes), "aberto": any(not x["fim"] for x in juntos)}


def do_dia(banco, manejo_id, hoje=None):
    """O dia de curral por inteiro: resumo, quem passou com o que recebeu e quem faltou. None se foi apagado."""
    m = M.manejo(banco, manejo_id)
    if m is None:
        return None
    juntos = M.do_trabalho(banco, m)
    passaram = M.animais_do_trabalho(banco, juntos)
    linhas, pesos, prenhas, vazias = [], [], 0, 0
    for a in passaram:
        recebeu = []
        for x in juntos:
            item = a["itens"].get(x["id"])
            if item is None:
                continue
            valor = item["valor"] or ""
            if x["tipo"] == M.PESAGEM and kg(valor) is not None:
                pesos.append(kg(valor))
                recebeu.append(kg_texto(kg(valor)))
            elif x["tipo"] == M.DIAGNOSTICO:
                texto = M.valor_por_extenso(x["tipo"], valor)
                prenhas += texto.lower().startswith("prenh")
                vazias += texto.lower().startswith("vazi")
                recebeu.append(texto)
            elif x["tipo"] in M.COM_VALOR:
                recebeu.append(M.feito(x, valor))
        linhas.append({"animal_id": a["animal"]["animal_id"], "animal": a["animal"], "recebeu": " · ".join(p for p in recebeu if p),
                       "falta": " · ".join(curto(x) for x in juntos if x["id"] not in a["itens"] and x["tipo"] != M.TROCA)})
    resumo = [f"média {kg_texto(round(sum(pesos) / len(pesos)))}" if pesos else "",
              f"{prenhas} {'prenha' if prenhas == 1 else 'prenhas'}" if prenhas else "",
              f"{vazias} {'vazia' if vazias == 1 else 'vazias'}" if vazias else ""]
    return {"id": juntos[0]["id"], "manejos": juntos, "dia": dia_falado(m["data"], hoje), "fazenda": m["fazenda"] or "",
            "animais": linhas, "resumo": " · ".join(p for p in resumo if p),
            "partes": " · ".join(dict.fromkeys(M.titulo(x) if len(juntos) == 1 else curto(x) for x in juntos)),
            "faltaram": faltaram(banco, juntos, {a["animal_id"] for a in linhas}, hoje)}


def faltaram(banco, juntos, passaram, hoje=None):
    """Quem não passou: os do rebanho, na fazenda do trabalho, nos lotes em que pelo menos a metade passou.

    Uma vacina em sete bezerras de três lotes não acusa o resto do rebanho. É o lote de HOJE, por isso só vale
    nos primeiros dias. Devolve {"animais": [linhas de animal], "lotes": [nomes]}."""
    nada = {"animais": [], "lotes": []}
    m = juntos[0]
    try:
        velho = ((hoje or date.today()) - _dia(m["data"])).days > DIAS_DO_FALTARAM
    except (ValueError, TypeError):
        return nada
    if velho or not m["fazenda_id"] or not passaram:
        return nada
    lotes = {}
    so_femeas = any(x["tipo"] in M.SO_FEMEA for x in juntos)       # manejo só de fêmea compara com fêmeas
    for a in banco.con.execute(R._SELECT_ANIMAL + " WHERE a.situacao='rebanho' AND a.fazenda_id=? AND a.lote<>'' ORDER BY a.id",
                               (m["fazenda_id"],)):
        if so_femeas and a["sexo"] == "M":
            continue
        lotes.setdefault(a["lote"].lower(), []).append(a)
    incompletos = [todos for todos in lotes.values()
                   if 0 < sum(a["id"] in passaram for a in todos) < len(todos)
                   and 2 * sum(a["id"] in passaram for a in todos) >= len(todos)]
    return {"animais": [a for todos in incompletos for a in todos if a["id"] not in passaram],
            "lotes": [todos[0]["lote"] for todos in incompletos]}


def faltaram_texto(falta):
    """'Faltaram 2 do lote Engorda'; vazio quando ninguém faltou."""
    n = len(falta["animais"])
    if not n:
        return ""
    lotes = falta["lotes"]
    onde = f"do lote {lotes[0]}" if len(lotes) == 1 else f"dos lotes {', '.join(lotes[:-1])} e {lotes[-1]}"
    return f"{'Faltou' if n == 1 else 'Faltaram'} {n} {onde}"


def do_animal(banco, animal_id, hoje=None):
    """A vida do animal, um cartão por dia: {"dias": [{dia, texto}], "peso": "390 kg", "ganho": "ganhou 60 kg em 59 dias"}."""
    dias = {}
    for m in M.do_animal(banco, animal_id):
        d = dias.setdefault(m["data"][:10], {"data": m["data"][:10], "textos": [], "kg": None})
        if m["tipo"] == M.PESAGEM and kg(m["valor"]) is not None:
            d["kg"] = kg(m["valor"])
            d["textos"].append(kg_texto(d["kg"]))
        elif m["tipo"] == M.DIAGNOSTICO:
            d["textos"].append(M.valor_por_extenso(m["tipo"], m["valor"] or "") or M.titulo(m))
        elif m["tipo"] in M.COM_VALOR:
            d["textos"].append(M.feito(m, m["valor"] or ""))
        else:
            d["textos"].append(curto(m) if m["tipo"] in (M.VACINA, M.REMEDIO) else M.titulo(m))
    ordem = sorted(dias.values(), key=lambda d: d["data"], reverse=True)
    pesados = [d for d in ordem if d["kg"] is not None]
    return {"dias": [{"dia": dia_falado(d["data"], hoje), "texto": " · ".join(dict.fromkeys(reversed(d["textos"])))} for d in ordem],
            "peso": kg_texto(pesados[0]["kg"]) if pesados else "", "ganho": ganho(pesados)}


def ganho(pesados):
    """'ganhou 60 kg em 59 dias', comparando as duas últimas pesagens; vazio com uma só."""
    if len(pesados) < 2:
        return ""
    quilos = round(pesados[0]["kg"] - pesados[1]["kg"])
    dias = (_dia(pesados[0]["data"]) - _dia(pesados[1]["data"])).days
    if dias <= 0:
        return ""
    if quilos == 0:
        return f"mesmo peso de {dias} dias atrás"
    return f"{'ganhou' if quilos > 0 else 'perdeu'} {abs(quilos)} kg em {dias} {'dia' if dias == 1 else 'dias'}"
