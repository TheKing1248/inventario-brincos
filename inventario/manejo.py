"""Manejos do rebanho: o que foi feito em cada animal, com a data.

Escolhe-se o que vai ser feito uma vez e depois é só passar o bastão nos animais. Cada animal que passa fica
gravado na hora (manejo_animais) e ganha um evento na linha do tempo dele.

Num trabalho podem ser feitos vários manejos de uma vez: são os que têm o mesmo "lote". Cada um continua sendo
um manejo inteiro, com os animais dele, e um animal fica só nos que foram feitos nele.

    a lista    os manejos que o próximo animal recebe (na_lista). Muda no meio do trabalho, sem mexer em quem passou
    as telas   as listas já usadas neste trabalho, para voltar a uma delas com um toque

    iatf      inseminação em etapas. O protocolo guarda o dia do D0 e as etapas (0, 8 e 10, por exemplo);
              cada etapa é um manejo. Da segunda em diante, os esperados são os animais que passaram no D0.
    remedio   remédio, com produto, dose e motivo
    vacina    vacina, com produto e dose
    cura      o que foi curado (umbigo, bicheira, casco) e, se houver, o produto
    pesagem   o peso de cada animal, em kg
    diagnostico  diagnóstico de gestação: prenha ou vazia
    lugar     entrada num lote da fazenda do trabalho; o animal de outra fazenda é transferido
    troca     brinco perdido ou estragado: o animal ganha um brinco novo e continua o mesmo. Pode ser feita em
              qualquer trabalho, num animal só, e nunca fica na lista
    parto     as crias da vaca, uma ou duas
    monta     monta natural, com o touro (no campo produto)
    escore, tonus, ovarios, muco, genetica, ordenha   o que mais o Fertili 360 guarda de cada animal
    outro     qualquer outro, com o nome que se quiser; cio, aborto, castração e desmame são destes

Nos que estão em VALORES, cada animal tem um valor, informado depois de passar o bastão.

O número do brinco, o chip e a marca de fogo apontam para um animal só: o perfil. Um chip lido que
ainda não está em nenhum animal cria o perfil na hora, na fazenda do manejo, para o curral não parar.

Só pode haver um trabalho em andamento. A data pode ser anterior, para lançar o que já foi feito.
"""

import json
import logging
import re
import uuid
from collections import namedtuple
from datetime import date, datetime, timedelta

from inventario import identificacao as ID
from inventario import rebanho as R
from inventario.armazenamento.banco import agora

log = logging.getLogger("inventario.rebanho")

IATF, REMEDIO, VACINA, CURA, OUTRO = "iatf", "remedio", "vacina", "cura", "outro"
PESAGEM, DIAGNOSTICO = "pesagem", "diagnostico"
LUGAR, TROCA = "lugar", "troca"
PARTO, MONTA, ESCORE, TONUS, OVARIOS = "parto", "monta", "escore", "tonus", "ovarios"
MUCO, GENETICA, ORDENHA = "muco", "genetica", "ordenha"
PRENHA, VAZIA, SEM_NUMERO = "Prenha", "Vazia", "Sem número"

# Uma parte do valor de cada animal. limites: (mínimo, máximo) de um número, ou None se é texto. mostrar: como se lê
Parte = namedtuple("Parte", "rotulo limites obrigatoria mostrar")
VALORES = {
    PESAGEM: (Parte("Peso em kg", (10, 1500), True, "{} kg"),),
    DIAGNOSTICO: (Parte("Prenha ou vazia", None, True, "{}"),),
    PARTO: (Parte("Número da cria", None, False, "cria {}"), Parte("Segunda cria", None, False, "cria {}")),
    ESCORE: (Parte("Escore, de 1 a 5", (1, 5), True, "{}"),),
    TONUS: (Parte("Tônus, de 1 a 5", (1, 5), True, "{}"),),
    OVARIOS: (Parte("Ovário esquerdo", None, False, "esquerdo {}"), Parte("Ovário direito", None, False, "direito {}")),
    MUCO: (Parte("Muco", None, False, "muco {}"), Parte("Marca de bastão", None, False, "marca {}")),
    GENETICA: (Parte("Escore ou resultado", None, True, "{}"),),
    ORDENHA: (Parte("1ª ordenha, em kg", (0, 80), True, "{} kg"), Parte("2ª ordenha", (0, 80), False, "{} kg"),
              Parte("3ª ordenha", (0, 80), False, "{} kg"))}
COM_VALOR = tuple(VALORES)
SO_FEMEA = (IATF, DIAGNOSTICO, PARTO, MONTA, TONUS, OVARIOS, MUCO, ORDENHA)
TIPOS = {IATF: "IATF", REMEDIO: "Remédio", VACINA: "Vacina", CURA: "Cura", PESAGEM: "Pesagem",
         DIAGNOSTICO: "Diagnóstico", PARTO: "Parto", LUGAR: "Lote", MONTA: "Monta natural", ESCORE: "Escore corporal",
         TONUS: "Tônus uterino", OVARIOS: "Ovários", MUCO: "Muco e marca de bastão", GENETICA: "Genética", ORDENHA: "Ordenha",
         OUTRO: "Outro", TROCA: "Troca de brinco"}
PRINCIPAIS = (IATF, REMEDIO, VACINA, CURA, PESAGEM, DIAGNOSTICO, PARTO, LUGAR)      # os que a tela mostra de cara
PRONTOS = ("Cio", "Aborto", "Castração", "Desmame")                                 # nomes do tipo outro, a um toque
DA_LISTA = tuple(t for t in TIPOS if t != TROCA)
PERDIDO, ESTRAGADO = "Perdido", "Estragado"
MOTIVOS_DA_TROCA = {PERDIDO: "perdido", ESTRAGADO: "removido"}      # motivo: situação do brinco antigo no estoque
CHIP, NUMERO = "chip", "número"
OBRIGATORIO = {REMEDIO: ("produto", "Informe o remédio."), VACINA: ("produto", "Informe a vacina."),
               CURA: ("motivo", "Informe o que foi curado."), OUTRO: ("nome", "Informe o nome do manejo."),
               LUGAR: ("nome", "Informe o lote."), MONTA: ("produto", "Informe o touro."),
               GENETICA: ("produto", "Informe o procedimento.")}
CAMPOS = ("nome", "produto", "dose", "motivo", "semen", "inseminador", "observacao")
DIAS_PADRAO = "0, 8, 10"

# resposta de cada leitura
FEITO = "feito"
PERFIL_NOVO = "perfil_novo"         # feito, e o perfil do animal foi criado agora
FORA_DO_D0 = "fora_do_d0"           # feito, mas o animal não passou no D0
JA_FEITO = "ja_feito"               # leitura repetida: nada muda

ErroManejo = R.ErroRebanho
_limpo = lambda t: " ".join(str(t or "").split())


# ------------------------- datas e etapas -------------------------
def ler_data(texto):
    """'22/12/2026' (ou 'AAAA-MM-DD', ou vazio = hoje) -> 'AAAA-MM-DD'. Data futura é recusada."""
    texto = _limpo(texto)
    if not texto:
        return date.today().isoformat()
    for formato in ("%d/%m/%Y", "%Y-%m-%d", "%d/%m/%y"):
        try:
            data = datetime.strptime(texto, formato).date()
            break
        except ValueError:
            continue
    else:
        raise ErroManejo("Escreva a data assim: 22/12/2026.")
    if data > date.today():
        raise ErroManejo("A data não pode ser no futuro: o manejo é lançado depois de feito.")
    if data.year < 2000:
        raise ErroManejo("Confira o ano da data.")
    return data.isoformat()


def ler_dias(texto):
    """'D0, D8 e D10' -> [0, 8, 10]"""
    dias = sorted({int(n) for n in re.findall(r"\d+", texto or "")})
    if len(dias) < 2 or dias[0] != 0 or dias[-1] > 90:
        raise ErroManejo("Informe os dias das etapas, começando do 0. Por exemplo: 0, 8, 10.")
    return dias


def dias_de(protocolo):
    return [int(d) for d in protocolo["dias"].split(",")]


def data_prevista(protocolo, dia):
    return (date.fromisoformat(protocolo["d0"]) + timedelta(days=dia)).isoformat()


# ------------------------- consultas -------------------------
_SELECT = """SELECT m.*, f.nome AS fazenda, p.nome AS protocolo,
                    (SELECT COUNT(*) FROM manejo_animais x WHERE x.manejo_id=m.id) AS animais
             FROM manejos m LEFT JOIN fazendas f ON f.id=m.fazenda_id LEFT JOIN iatf p ON p.id=m.iatf_id"""


def manejo(banco, manejo_id):
    return banco.con.execute(_SELECT + " WHERE m.id=?", (manejo_id,)).fetchone()


def abertos(banco):
    """Os manejos do trabalho em andamento, na ordem em que entraram nele."""
    return banco.con.execute(_SELECT + " WHERE m.fim IS NULL ORDER BY m.id").fetchall()


def aberto(banco):
    """O primeiro manejo do trabalho em andamento, ou None."""
    return next(iter(abertos(banco)), None)


def do_trabalho(banco, m):
    """Os manejos feitos junto com este, ele inclusive."""
    if not m["lote"]:
        return [m]
    return banco.con.execute(_SELECT + " WHERE m.lote=? ORDER BY m.id", (m["lote"],)).fetchall()


def listar(banco):
    return banco.con.execute(_SELECT + " ORDER BY m.data DESC, m.id DESC").fetchall()


def protocolo(banco, iatf_id):
    return banco.con.execute("SELECT * FROM iatf WHERE id=?", (iatf_id,)).fetchone()


def titulo(m):
    """O manejo em poucas palavras: "IATF D8", "Vacina Aftosa", "Cura umbigo"."""
    if m["tipo"] == IATF:
        return f"IATF D{m['dia']}"
    if m["tipo"] == OUTRO:
        return m["nome"]
    if m["tipo"] in COM_VALOR and m["tipo"] != GENETICA:
        return TIPOS[m["tipo"]]
    if m["tipo"] == LUGAR:
        return f"Lote {m['nome']}"
    if m["tipo"] == TROCA:
        return f"Troca de {'brinco' if m['nome'] == NUMERO else 'chip'}"
    return f"{TIPOS[m['tipo']]} {m['motivo'] if m['tipo'] == CURA else m['produto']}"


def titulos(manejos):
    return " + ".join(titulo(m) for m in manejos)


def ler_valor(tipo, texto):
    """'402,5 kg' -> '402,5'; 'p' -> 'Prenha'. O que tem mais de uma parte vem como lista ou 'CL / folículo'; a parte
    vazia no meio vira '-'."""
    if tipo == DIAGNOSTICO:
        achado = re.fullmatch(r"(?:(p|prenha|prenhe)(?:,? (\d{1,3})(?: dias?)?)?|(v|vazia))", _limpo(texto).lower())
        if not achado or achado[2] and not 1 <= int(achado[2]) <= 300:
            raise ErroManejo("Responda prenha ou vazia. Na prenha, a gestação vai até 300 dias.")
        return VAZIA if achado[3] else PRENHA + (f" {int(achado[2])} dias" if achado[2] else "")
    partes = VALORES[tipo]
    escritos = texto if isinstance(texto, list) else str(texto or "").split("/")
    escritos = [t if t not in ("-", SEM_NUMERO) else "" for t in (_limpo(str(e or "").replace("/", " ")) for e in escritos)]
    if len(escritos) > len(partes):
        raise ErroManejo("Há respostas a mais.")
    escritos += [""] * (len(partes) - len(escritos))
    lidos = [_ler_parte(p, t) for p, t in zip(partes, escritos)]
    if not any(lidos):
        if tipo == PARTO:                           # a cria ainda sem brinco
            return SEM_NUMERO
        raise ErroManejo("Preencha ao menos um campo.")
    while not lidos[-1]:
        lidos.pop()
    return " / ".join(t or "-" for t in lidos)


def _ler_parte(parte, texto):
    if not texto and not parte.obrigatoria:
        return ""
    if parte.limites is None:
        if not texto:
            raise ErroManejo(f"Preencha: {parte.rotulo.lower()}.")
        return texto[:60]
    achado = re.fullmatch(r"(\d{1,4})(?:[.,](\d{1,2}))?\s*(?:kg)?", texto.lower())
    menor, maior = parte.limites
    if not achado or not menor <= float(f"{achado[1]}.{achado[2] or 0}") <= maior:
        raise ErroManejo(f"{parte.rotulo}: digite um número entre {menor} e {maior}.")
    decimais = (achado[2] or "").rstrip("0")
    return str(int(achado[1])) + ("," + decimais if decimais else "")


def partes_do_valor(tipo, valor):
    """'CL / -' -> ['CL', '']: uma para cada parte."""
    lidas = [t if t not in ("-", SEM_NUMERO) else "" for t in valor.split(" / ")]
    return lidas + [""] * (len(VALORES[tipo]) - len(lidas))


def valor_por_extenso(tipo, valor):
    if tipo == TROCA:
        return f"novo: {ID.formatar(valor)}" if valor else ""
    if tipo not in COM_VALOR or not valor or valor == SEM_NUMERO:
        return valor
    return ", ".join(p.mostrar.format(t) for p, t in zip(VALORES[tipo], partes_do_valor(tipo, valor)) if t)


def feito(m, valor):
    """O que ficou gravado num animal, curto: "402 kg", "Prenha", "Escore corporal 3,5", "Vacina Raiva"."""
    if m["tipo"] not in COM_VALOR:
        return titulo(m)
    texto = valor_por_extenso(m["tipo"], valor)
    return texto if m["tipo"] in (PESAGEM, DIAGNOSTICO) else f"{titulo(m)} {texto[:1].lower()}{texto[1:]}"


def descrever(m, valor=""):
    """O manejo por inteiro, para a linha do tempo. valor: o do animal, na pesagem e no diagnóstico."""
    partes = [titulo(m), valor_por_extenso(m["tipo"], valor), m["protocolo"] if m["tipo"] == IATF else "",
              m["fazenda"] if m["tipo"] == LUGAR else "", m["produto"] if m["tipo"] in (IATF, CURA, OUTRO, PESAGEM, DIAGNOSTICO) else "", m["dose"],
              m["motivo"] if m["tipo"] != CURA else "", f"sêmen {m['semen']}" if m["semen"] else "",
              f"inseminador {m['inseminador']}" if m["inseminador"] else "", m["observacao"]]
    return " · ".join(p for p in partes if p)


def valores_usados(banco, coluna, tipo=None):
    """O que já foi digitado (produto, dose, sêmen…), o mais usado primeiro."""
    if coluna not in CAMPOS:
        raise ValueError(coluna)
    return [r[0] for r in banco.con.execute(
        f"SELECT {coluna} FROM manejos WHERE {coluna}<>'' AND CASE WHEN ? IS NULL THEN tipo NOT IN ('{LUGAR}', '{TROCA}') ELSE tipo=? END GROUP BY {coluna} "
        "ORDER BY COUNT(*) DESC, MAX(id) DESC", (tipo, tipo))]


_ANIMAL_DO_ITEM = """a.marca_fogo, a.categoria, a.lote, a.numero_fertili,
    (SELECT ab.tag FROM animal_brincos ab WHERE ab.animal_id=a.id AND ab.retirado_em IS NULL
                                            AND ab.tag NOT LIKE 'V-%' LIMIT 1) AS chip,
    (SELECT ab.tag FROM animal_brincos ab WHERE ab.animal_id=a.id AND ab.retirado_em IS NULL
                                            AND ab.tag LIKE 'V-%' LIMIT 1) AS visual"""


def itens(banco, manejo_id):
    """Os animais que passaram, o mais recente primeiro."""
    return banco.con.execute(
        f"""SELECT i.*, {_ANIMAL_DO_ITEM} FROM manejo_animais i JOIN animais a ON a.id=i.animal_id
            WHERE i.manejo_id=? ORDER BY i.id DESC""", (manejo_id,)).fetchall()


def animais_do_trabalho(banco, manejos):
    """Os animais que passaram, o mais recente primeiro: [{animal, itens: {manejo_id: item}}]. Cada animal uma vez."""
    animais = {}
    linhas = [i for m in manejos for i in itens(banco, m["id"])]
    for i in sorted(linhas, key=lambda i: i["id"]):
        animais.setdefault(i["animal_id"], {"animal": i, "itens": {}})["itens"][i["manejo_id"]] = i
    return list(animais.values())[::-1]


def itens_do_animal(banco, manejos, animal_id):
    """{manejo_id: item} do que este animal recebeu nestes manejos."""
    marcas = ",".join("?" * len(manejos))
    return {i["manejo_id"]: i for i in banco.con.execute(
        f"SELECT * FROM manejo_animais WHERE animal_id=? AND manejo_id IN ({marcas})",
        (animal_id, *(m["id"] for m in manejos)))}


def na_etapa(banco, iatf_id, dia):
    """{animal_id: data} de quem já passou numa etapa, somando todos os manejos dela."""
    return dict(banco.con.execute(
        """SELECT i.animal_id, MIN(m.data) FROM manejo_animais i JOIN manejos m ON m.id=i.manejo_id
           WHERE m.iatf_id=? AND m.dia=? GROUP BY i.animal_id""", (iatf_id, dia)).fetchall())


def faltando(banco, manejo_id):
    """Quem passou no D0 e ainda não passou nesta etapa. Vazio quando o manejo não é IATF, ou é o D0."""
    m = manejo(banco, manejo_id)
    if m["tipo"] != IATF or not m["dia"]:
        return []
    feitos = na_etapa(banco, m["iatf_id"], m["dia"])
    animais = (R.animal(banco, i) for i in na_etapa(banco, m["iatf_id"], 0) if i not in feitos)
    return [a for a in animais if a["situacao"] == "rebanho"]


def etapas(banco, iatf_id):
    """[{dia, prevista, feita, animais, esperados}] do protocolo; 'feita' é a data real ('' = ainda não)."""
    p = protocolo(banco, iatf_id)
    no_d0 = na_etapa(banco, iatf_id, 0)
    lista = []
    for dia in dias_de(p):
        feitos = na_etapa(banco, iatf_id, dia)
        faltam = [i for i in no_d0 if i not in feitos and R.animal(banco, i)["situacao"] == "rebanho"] if dia else []
        lista.append({"dia": dia, "prevista": data_prevista(p, dia), "feita": min(feitos.values(), default=""),
                      "animais": len(feitos), "esperados": len(no_d0), "faltam": len(faltam)})
    return lista


def proxima_etapa(lista):
    """A etapa a fazer agora: a última começada, enquanto faltar animal nela; senão, a primeira ainda não começada."""
    comecadas = [e for e in lista if e["feita"]]
    if comecadas and comecadas[-1]["faltam"]:
        return comecadas[-1]
    return next((e for e in lista if not e["feita"]), lista[-1])


def etapas_puladas(banco, m, animal_id):
    """Os dias da IATF que este animal deveria ter feito antes desta etapa e não fez (passou no D0, faltou no D8)."""
    if m["tipo"] != IATF or not m["dia"] or animal_id not in na_etapa(banco, m["iatf_id"], 0):
        return []
    return [dia for dia in dias_de(protocolo(banco, m["iatf_id"]))
            if 0 < dia < m["dia"] and animal_id not in na_etapa(banco, m["iatf_id"], dia)]


def protocolos(banco, andando=True):
    """As IATFs em andamento (ou todas), a mais nova primeiro."""
    onde = "WHERE encerrado_em IS NULL" if andando else ""
    return banco.con.execute(f"SELECT * FROM iatf {onde} ORDER BY d0 DESC, id DESC").fetchall()


def do_animal(banco, animal_id):
    """Todos os manejos de um animal, o mais recente primeiro."""
    return banco.con.execute(
        """SELECT m.*, i.feito_em, i.tag, i.valor, f.nome AS fazenda, p.nome AS protocolo, p.chave AS iatf_chave
           FROM manejo_animais i JOIN manejos m ON m.id=i.manejo_id LEFT JOIN fazendas f ON f.id=m.fazenda_id LEFT JOIN iatf p ON p.id=m.iatf_id
           WHERE i.animal_id=? ORDER BY m.data DESC, m.id DESC""", (animal_id,)).fetchall()


def iatf_do_animal(banco, animal_id):
    """[{nome, etapas: [(dia, data feita ou '')]}] das IATFs em que o animal passou, a mais nova primeiro."""
    feitas = {}
    for m in do_animal(banco, animal_id):
        if m["tipo"] == IATF:
            feitas.setdefault(m["iatf_id"], {})[m["dia"]] = m["data"]
    lista = []
    for iatf_id, datas in feitas.items():
        p = protocolo(banco, iatf_id)
        lista.append({"nome": p["nome"], "etapas": [(d, datas.get(d, "")) for d in dias_de(p)]})
    return lista


# ------------------------- começar e finalizar -------------------------
def iniciar(banco, tipo, fazenda_id, data="", categoria="", **item):
    """Começa um trabalho com um manejo só. Devolve o id dele."""
    return iniciar_varios(banco, [{"tipo": tipo, **item}], fazenda_id, data, categoria)[0]


def iniciar_varios(banco, itens, fazenda_id, data="", categoria=""):
    """Começa um trabalho com um ou mais manejos. Cada item: tipo, os CAMPOS e, na IATF, iatf_id, dia e dias.
    IATF sem iatf_id cria um protocolo novo, e a data vira o D0. Devolve os ids."""
    if aberto(banco) is not None:
        raise ErroManejo("Já há um manejo em andamento. Finalize-o antes de começar outro.")
    if not itens:
        raise ErroManejo("Escolha o manejo.")
    data, categoria = ler_data(data), R.conferir_perfil({"categoria": _limpo(categoria)})["categoria"]
    lote, ids = uuid.uuid4().hex, []
    with banco.transacao():
        for item in itens:
            ids.append(_criar(banco, item, lote, fazenda_id, data, categoria, ids))
        anotar_tela(banco, lote, ids, usada=False)
    log.info("Trabalho iniciado em %s: %s", data, titulos(abertos(banco)))
    return ids


def acrescentar(banco, item, na_lista=True):
    """Põe mais um manejo no trabalho em andamento. Se ele já está lá, é o mesmo. Devolve o id.
    na_lista: os próximos animais também recebem."""
    manejos = abertos(banco)
    if not manejos:
        raise ErroManejo("Comece um manejo primeiro.")
    m = manejos[0]
    with banco.transacao():
        lote = m["lote"]
        if not lote:                                # começado por uma versão anterior, que só fazia um por vez
            lote = uuid.uuid4().hex
            banco.con.execute("UPDATE manejos SET lote=? WHERE id=?", (lote, m["id"]))
        manejo_id = _criar(banco, item, lote, m["fazenda_id"], m["data"], m["categoria"], [x["id"] for x in manejos], na_lista)
        if na_lista:
            ligar(banco, manejo_id)
    return manejo_id


def _criar(banco, item, lote, fazenda_id, data, categoria, junto, na_lista=True):
    """Confere e grava um manejo. junto: os ids dos que já estão no trabalho; se este é igual a um deles, devolve o dele."""
    tipo, iatf_id, dia = item.get("tipo"), item.get("iatf_id"), item.get("dia") or 0
    if tipo not in TIPOS:
        raise ErroManejo("Escolha o manejo.")
    if R.fazenda(banco, fazenda_id) is None:
        raise ErroManejo("Escolha a fazenda.")
    valores = {c: _limpo(item.get(c)) for c in CAMPOS}
    campo, recado = OBRIGATORIO.get(tipo, (None, ""))
    if campo and not valores[campo]:
        raise ErroManejo(recado)
    junto = [manejo(banco, i) for i in junto]
    protocolo_novo = None
    if tipo == IATF:
        if iatf_id is None:
            protocolo_novo = (valores["nome"] or f"IATF {date.fromisoformat(data):%d/%m/%Y}", ler_dias(item.get("dias", DIAS_PADRAO)))
            dia = 0
        else:
            p = protocolo(banco, iatf_id)
            if p is None or dia not in dias_de(p):
                raise ErroManejo("Essa etapa não existe na IATF.")
            if dia and data <= p["d0"]:
                raise ErroManejo(f"O D{dia} tem de ser depois do D0, que foi em {date.fromisoformat(p['d0']):%d/%m/%Y}.")
        valores["nome"] = ""
        outra = next((m for m in junto if m["tipo"] == IATF), None)
        if outra is not None:
            if iatf_id is not None and (outra["iatf_id"], outra["dia"]) == (iatf_id, dia):
                return outra["id"]
            raise ErroManejo("Já há uma IATF neste trabalho.")
    else:
        iatf_id = dia = None
    if tipo != IATF or protocolo_novo or dia != dias_de(p)[-1]:     # só a inseminação tem sêmen e inseminador
        valores["semen"] = valores["inseminador"] = ""
    igual = next((m for m in junto if m["tipo"] == tipo != IATF and all(
        m[c].casefold() == valores[c].casefold() for c in CAMPOS if c != "observacao")), None)
    if igual is not None:
        return igual["id"]
    if protocolo_novo:
        iatf_id = banco.con.execute(
            "INSERT INTO iatf (chave, nome, dias, d0, criado_em) VALUES (?,?,?,?,?)",
            (uuid.uuid4().hex, protocolo_novo[0], ",".join(map(str, protocolo_novo[1])), data, agora())).lastrowid
    elif iatf_id is not None:
        banco.con.execute("UPDATE iatf SET encerrado_em=NULL WHERE id=?", (iatf_id,))
    return banco.con.execute(
        f"INSERT INTO manejos (chave, tipo, {', '.join(CAMPOS)}, iatf_id, dia, fazenda_id, categoria, data, inicio, lote, na_lista) "
        f"VALUES ({','.join('?' * (len(CAMPOS) + 10))})",
        (uuid.uuid4().hex, tipo, *valores.values(), iatf_id, dia, fazenda_id, categoria, data, agora(), lote, int(na_lista))).lastrowid


# ------------------------- a lista e as telas -------------------------
def lista(manejos):
    """Os que o próximo animal recebe."""
    return [m for m in manejos if m["na_lista"]]


def ligar(banco, manejo_id, ligado=True):
    """Põe ou tira um manejo da lista. Quem já passou fica como está."""
    _conferir_aberto(banco, manejo_id)
    with banco.transacao():
        banco.con.execute("UPDATE manejos SET na_lista=? WHERE id=?", (int(bool(ligado)), manejo_id))


def usar_tela(banco, ids):
    """Troca a lista inteira pela de uma tela."""
    manejos = abertos(banco)
    if not ids or not set(ids) <= {m["id"] for m in manejos}:
        raise ErroManejo("Essa tela não é deste trabalho.")
    with banco.transacao():
        for m in manejos:
            banco.con.execute("UPDATE manejos SET na_lista=? WHERE id=?", (int(m["id"] in ids), m["id"]))


def anotar_tela(banco, lote, ids, usada=True):
    """Guarda a lista entre as telas do trabalho. usada: algum animal passou com ela."""
    if lote and ids:
        banco.con.execute(
            "INSERT INTO manejo_telas (lote, manejos, usada) VALUES (?,?,?) ON CONFLICT(lote, manejos) DO UPDATE SET "
            "usada=MAX(usada, excluded.usada)", (lote, ",".join(map(str, sorted(ids))), int(usada)))


def telas(banco, manejos, usadas=False):
    """As listas deste trabalho, na ordem em que surgiram: [[manejo, ...]]. Sempre inclui a de agora.
    usadas: só aquelas com que algum animal passou."""
    por_id, achadas = {m["id"]: m for m in manejos if m["tipo"] != TROCA}, []
    linhas = banco.con.execute("SELECT manejos FROM manejo_telas WHERE lote=? AND usada>=? ORDER BY rowid",
                               (manejos[0]["lote"], int(usadas))).fetchall() if manejos else []
    listas = [[int(i) for i in l["manejos"].split(",")] for l in linhas]
    if not usadas:
        listas.append([m["id"] for m in lista(manejos)])
    for ids in listas:
        tela = [por_id[i] for i in ids if i in por_id]
        if tela and tela not in achadas:
            achadas.append(tela)
    return achadas


def _conferir_aberto(banco, manejo_id):
    m = manejo(banco, manejo_id)
    if m is None or m["fim"]:
        raise ErroManejo("Esse manejo já foi finalizado.")
    return m


def finalizar(banco, manejo_id):
    """Fecha o trabalho deste manejo. O manejo sem nenhum animal é apagado. A última etapa completa encerra a IATF.
    Devolve quantos animais passaram."""
    from inventario import conjuntos            # ele usa as regras daqui
    manejos = do_trabalho(banco, _conferir_aberto(banco, manejo_id))
    total = len(animais_do_trabalho(banco, manejos))
    with banco.transacao():
        conjuntos.guardar_usados(banco, telas(banco, manejos, usadas=True))
        for m in manejos:
            if not m["animais"]:
                apagar_vazio(banco, m)
                continue
            banco.con.execute("UPDATE manejos SET fim=? WHERE id=?", (agora(), m["id"]))
            if m["tipo"] == IATF and m["dia"] == dias_de(protocolo(banco, m["iatf_id"]))[-1] and not faltando(banco, m["id"]):
                encerrar_iatf(banco, m["iatf_id"])
    log.info("Trabalho finalizado com %d animal(is): %s", total, titulos(manejos))
    return total


def apagar_vazio(banco, m):
    """Apaga um manejo sem nenhum animal, e a IATF se ela ficou sem etapas."""
    banco.con.execute("DELETE FROM manejos WHERE id=?", (m["id"],))
    if m["iatf_id"]:
        banco.con.execute("DELETE FROM iatf WHERE id=? AND id NOT IN (SELECT iatf_id FROM manejos WHERE iatf_id "
                          "IS NOT NULL)", (m["iatf_id"],))


def encerrar_iatf(banco, iatf_id):
    """Tira a IATF da lista das que estão em andamento. Os dados continuam."""
    with banco.transacao():
        banco.con.execute("UPDATE iatf SET encerrado_em=? WHERE id=?", (agora(), iatf_id))


def pode_continuar(banco, m):
    """Uma troca de brinco avulsa não tem lista de manejos: não há o que fazer nos próximos animais."""
    return m["tipo"] != TROCA or any(x["tipo"] != TROCA for x in do_trabalho(banco, m))


def reabrir(banco, manejo_id):
    """Continua um trabalho já finalizado: os próximos animais entram nele."""
    m = manejo(banco, manejo_id)
    if not pode_continuar(banco, m):
        raise ErroManejo("Uma troca de brinco não se continua. Faça outra em Trocar brinco.")
    juntos = [x["id"] for x in do_trabalho(banco, m)]
    if any(m["id"] not in juntos for m in abertos(banco)):
        raise ErroManejo("Já há um manejo em andamento. Finalize-o antes de continuar outro.")
    with banco.transacao():
        banco.con.executemany("UPDATE manejos SET fim=NULL WHERE id=?", [(i,) for i in juntos])


# ------------------------- os animais -------------------------
def ja_passou(banco, manejo_id, animal_id):
    return banco.con.execute("SELECT 1 FROM manejo_animais WHERE manejo_id=? AND animal_id=?",
                             (manejo_id, animal_id)).fetchone() is not None


def conferir_animal(m, animal):
    """Recusa quem não pode entrar neste manejo."""
    if animal["situacao"] != "rebanho":
        raise ErroManejo(f"O animal nº {animal['id']} consta como {animal['situacao']}.")
    if m["tipo"] in SO_FEMEA and animal["sexo"] == "M":
        raise ErroManejo(f"O animal nº {animal['id']} é macho. {TIPOS[m['tipo']]} é só para fêmea.")


def registrar_animal(banco, manejo_id, animal, tag="", perfil_novo="", valor=""):
    """Um animal passou no manejo. Devolve (resposta, id do item); o id é None na leitura repetida.
    valor: o deste animal, obrigatório nos que estão em COM_VALOR."""
    m = _conferir_aberto(banco, manejo_id)
    conferir_animal(m, animal)
    if m["tipo"] != TROCA:
        valor = ler_valor(m["tipo"], valor) if m["tipo"] in COM_VALOR else ""
    resposta = PERFIL_NOVO if perfil_novo else FEITO
    if m["tipo"] == IATF:
        if animal["id"] in na_etapa(banco, m["iatf_id"], m["dia"]):
            return JA_FEITO, None
        if m["dia"] and animal["id"] not in na_etapa(banco, m["iatf_id"], 0):
            resposta = FORA_DO_D0
    elif ja_passou(banco, manejo_id, animal["id"]):
        return JA_FEITO, None
    quando = agora()
    if m["data"] != quando[:10]:                    # lançado depois: vale o dia em que foi feito
        quando = f"{m['data']} 12:00:00"
    return resposta, gravar_animal(banco, m, animal["id"], tag, quando, perfil_novo, valor)


def gravar_animal(banco, m, animal_id, tag, quando, perfil_novo="", valor=""):
    """Grava, sem conferir nada, que o animal passou no manejo, com o evento na linha do tempo. Devolve o id."""
    with banco.transacao():
        antes = ""
        if m["tipo"] == LUGAR:
            antes = R.mudar_de_lote(banco, animal_id, m["fazenda_id"], m["nome"], quando)
        elif m["tipo"] == TROCA:
            antes = R.trocar_brinco(banco, animal_id, valor, m["motivo"], MOTIVOS_DA_TROCA.get(m["motivo"], "removido"), quando)
            if antes is None:
                raise ErroManejo("O animal já está com este brinco.")
        evento_id = banco.con.execute(
            "INSERT INTO eventos_animal (animal_id, data, tipo, descricao, manejo_id, criado_em) VALUES (?,?,?,?,?,?)",
            (animal_id, quando, R.MANEJO, descrever(m, valor), m["id"], agora())).lastrowid
        item_id = banco.con.execute(
            "INSERT INTO manejo_animais (manejo_id, animal_id, tag, feito_em, perfil_novo, evento_id, valor, antes) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (m["id"], animal_id, tag, quando, perfil_novo, evento_id, valor, json.dumps(antes) if antes else "")).lastrowid
    log.info("Manejo %s: animal %s", m["id"], animal_id)
    return item_id


def passar(banco, animal=None, tag=""):
    """Um animal passou: recebe de uma vez a lista inteira, menos os que pedem um valor. Sem animal, o chip lido
    cria o perfil. Quem já passou neste trabalho não recebe de novo: o que mudou nele foi de propósito.

    Devolve {animal_id, respostas: {manejo_id: resposta}, recusas: [(manejo, motivo)], pedem: [manejo], repetido}.
    animal_id é None enquanto o perfil espera o primeiro valor. Levanta ErroManejo se nada pôde ser feito."""
    manejos = abertos(banco)
    da_lista = lista(manejos)
    if not da_lista:
        raise ErroManejo("Nenhum manejo está ligado. Toque em Mudar.")
    animal = animal or R.animal_do_brinco(banco, tag)
    passou = {"animal_id": animal["id"] if animal else None, "respostas": {}, "recusas": [], "pedem": [], "repetido": False}
    # a troca de brinco vem antes de passar o animal: ela não conta
    ja_tem = itens_do_animal(banco, [m for m in manejos if m["tipo"] != TROCA], animal["id"]) if animal else {}
    passou["repetido"] = bool(ja_tem)
    with banco.transacao():
        for m in da_lista:
            if animal is not None:
                try:
                    conferir_animal(m, animal)
                except ErroManejo as e:
                    if not ja_tem:
                        passou["recusas"].append((m, str(e)))
                    continue
            if m["tipo"] in COM_VALOR:
                if m["id"] not in ja_tem:
                    passou["pedem"].append(m)
                continue
            if ja_tem:
                passou["respostas"][m["id"]] = JA_FEITO
                continue
            if animal is None:                      # o perfil e os manejos entram juntos, ou nenhum deles
                sexo = "F" if any(x["tipo"] in SO_FEMEA for x in da_lista) else ""
                resposta, _item = registrar_chip(banco, m["id"], tag, sexo=sexo)
                animal = R.animal_do_brinco(banco, tag)
                passou["animal_id"] = animal["id"]
            else:
                resposta, _item = registrar_animal(banco, m["id"], animal, tag)
            passou["respostas"][m["id"]] = resposta
        if passou["recusas"] and not passou["respostas"] and not passou["pedem"]:
            raise ErroManejo(passou["recusas"][0][1])
        if not ja_tem:
            anotar_tela(banco, manejos[0]["lote"], [m["id"] for m in da_lista])
    return passou


def mudar_animal(banco, manejo_id, animal, ligado, valor="", tag=""):
    """Põe ou tira um manejo de um animal só. A lista que ele passou a ter vira uma tela, para os próximos.
    Devolve True se o perfil dele saiu junto."""
    manejos, sumiu = do_trabalho(banco, _conferir_aberto(banco, manejo_id)), False
    with banco.transacao():
        if ligado:
            registrar_animal(banco, manejo_id, animal, tag, valor=valor)
        else:
            item = itens_do_animal(banco, manejos, animal["id"]).get(manejo_id)
            sumiu = desfazer(banco, item["id"]) if item else False
        anotar_tela(banco, manejos[0]["lote"], list(itens_do_animal(banco, manejos, animal["id"])))
    return sumiu


def tirar_animal(banco, manejos, animal_id):
    """Tira o animal de tudo o que foi feito nele neste trabalho. Devolve True se o perfil dele saiu junto."""
    # do último para o primeiro, para a troca de brinco e o lote voltarem ao que eram
    feitos = sorted((i["id"] for i in itens_do_animal(banco, manejos, animal_id).values()), reverse=True)
    with banco.transacao():
        return any([desfazer(banco, i) for i in feitos])


def trocar_brinco(banco, animal, novo, motivo):
    """Troca o brinco do animal no meio do trabalho. Devolve o id do item. Ele ainda não passou: isso é com passar()."""
    if motivo not in MOTIVOS_DA_TROCA:
        raise ErroManejo("Diga se o brinco foi perdido ou está estragado.")
    qual = NUMERO if ID.e_visual(novo) else CHIP
    with banco.transacao():
        manejo_id = acrescentar(banco, {"tipo": TROCA, "nome": qual, "motivo": motivo}, na_lista=False)
        if any(i["animal_id"] == animal["id"] for m in abertos(banco) if m["tipo"] == TROCA and m["nome"] == qual
               for i in itens(banco, m["id"])):
            raise ErroManejo(f"O {qual} deste animal já foi trocado neste trabalho. Para corrigir, tire a troca antes.")
        return registrar_animal(banco, manejo_id, animal, animal["visual" if qual == NUMERO else "chip"] or "", valor=novo)[1]


def trocar_avulso(banco, animal, novo, motivo):
    """A troca de brinco sem um trabalho aberto: ela vira um manejo inteiro, já finalizado. No meio de um, entra nele.
    Devolve o id do item, para desfazer()."""
    if aberto(banco) is not None:
        return trocar_brinco(banco, animal, novo, motivo)
    if motivo not in MOTIVOS_DA_TROCA:
        raise ErroManejo("Diga se o brinco foi perdido ou está estragado.")
    with banco.transacao():
        manejo_id = _criar(banco, {"tipo": TROCA, "nome": NUMERO if ID.e_visual(novo) else CHIP, "motivo": motivo},
                           uuid.uuid4().hex, animal["fazenda_id"], date.today().isoformat(), "", [], na_lista=False)
        item_id = registrar_animal(banco, manejo_id, animal, animal["visual" if ID.e_visual(novo) else "chip"] or "", valor=novo)[1]
        banco.con.execute("UPDATE manejos SET fim=? WHERE id=?", (agora(), manejo_id))
    return item_id


def criar_animal(banco, visual=None, marca_fogo=""):
    """Cria o perfil de um animal sem chip, achado pelo brinco numerado ou pela marca de fogo, na fazenda do trabalho."""
    m = aberto(banco)
    if m is None:
        raise ErroManejo("Comece um manejo primeiro.")
    sexo = "F" if any(x["tipo"] in SO_FEMEA for x in lista(abertos(banco))) else ""
    feito = R.identificar_animal(banco, m["fazenda_id"], visual=visual, marca_fogo=marca_fogo, categoria=m["categoria"], sexo=sexo)
    return R.animal(banco, feito["animal_id"])


def registrar_chip(banco, manejo_id, tag, valor="", sexo=""):
    """Um chip lido no manejo. Sem animal com ele, cria o perfil na fazenda do manejo."""
    m = _conferir_aberto(banco, manejo_id)
    animal = R.animal_do_brinco(banco, tag)
    if animal is not None:
        return registrar_animal(banco, manejo_id, animal, tag, valor=valor)
    with banco.transacao():                         # o perfil e o manejo entram juntos, ou nenhum dos dois
        feito = R.identificar_animal(banco, m["fazenda_id"], chip=tag, categoria=m["categoria"],
                                     sexo="F" if m["tipo"] in SO_FEMEA else sexo)
        return registrar_animal(banco, manejo_id, R.animal(banco, feito["animal_id"]), tag, feito["brincos"][0][1], valor)


def _desfazer_lugar(banco, item, lote):
    """O animal só volta ao lote de antes se este foi o último. Se ele recebeu outro depois, é o outro que passa a
    voltar para lá quando for desfeito."""
    antes = json.loads(item["antes"])
    depois = banco.con.execute(
        "SELECT i.id, i.antes FROM manejo_animais i JOIN manejos m ON m.id=i.manejo_id "
        "WHERE i.animal_id=? AND i.id>? AND m.tipo=? AND i.antes<>'' ORDER BY i.id LIMIT 1", (item["animal_id"], item["id"], LUGAR)).fetchone()
    if depois is None:
        R.desfazer_lote(banco, item["animal_id"], lote, antes)
        return
    seguinte = json.loads(depois["antes"])
    if seguinte["lote"].casefold() == lote.casefold():      # diferente: foi mudado na ficha entre os dois
        seguinte["lote"] = antes["lote"]
    seguinte["transferencias"] = antes["transferencias"] + seguinte["transferencias"]
    banco.con.execute("UPDATE manejo_animais SET antes=? WHERE id=?", (json.dumps(seguinte), depois["id"]))


def desfazer(banco, item_id):
    """Tira um animal do manejo, com o evento dele. Se a leitura tinha criado o perfil e o animal não tem
    mais nada no histórico, o perfil também sai. Devolve True se o perfil saiu."""
    i = banco.con.execute("SELECT * FROM manejo_animais WHERE id=?", (item_id,)).fetchone()
    if i is None:
        return False
    with banco.transacao():
        feito = manejo(banco, i["manejo_id"])
        tipo = feito["tipo"]
        if i["antes"] and tipo == LUGAR:
            _desfazer_lugar(banco, i, feito["nome"])
        elif i["antes"] and tipo == TROCA:
            R.desfazer_troca(banco, i["animal_id"], i["valor"], json.loads(i["antes"]))
        banco.con.execute("DELETE FROM manejo_animais WHERE id=?", (item_id,))
        banco.con.execute("DELETE FROM eventos_animal WHERE id=?", (i["evento_id"],))
        # só os dois eventos da criação: o perfil não foi completado nem usado em outro lugar
        eventos = [r[0] for r in banco.con.execute("SELECT tipo FROM eventos_animal WHERE animal_id=?", (i["animal_id"],))]
        faltou = banco.con.execute("SELECT 1 FROM contagem_itens WHERE animal_id=? UNION SELECT 1 FROM venda_animais WHERE animal_id=?",
                                   (i["animal_id"], i["animal_id"])).fetchone()
        some = bool(i["perfil_novo"]) and not faltou and sorted(eventos) == sorted((R.ENTRADA, R.IDENTIFICACAO))
        if some:
            R.desfazer_identificacao(banco, {"animal_id": i["animal_id"], "brincos": [(i["tag"], i["perfil_novo"])]})
        elif i["perfil_novo"]:                      # o animal ainda está noutro manejo: é com ele que o perfil sai
            banco.con.execute("UPDATE manejo_animais SET perfil_novo=? WHERE id=(SELECT MIN(id) FROM manejo_animais "
                              "WHERE animal_id=?)", (i["perfil_novo"], i["animal_id"]))
        m = manejo(banco, i["manejo_id"])
        if m["fim"] and not m["animais"]:
            banco.con.execute("INSERT OR IGNORE INTO manejos_apagados VALUES (?)", (m["chave"],))
            apagar_vazio(banco, m)
    log.info("Manejo %s: animal %s desfeito%s", i["manejo_id"], i["animal_id"], ", com o perfil" if some else "")
    return some
