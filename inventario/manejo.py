"""Manejos do rebanho: o que foi feito em cada animal, com a data.

Escolhe-se o manejo uma vez e depois é só passar o bastão nos animais. Cada animal que passa fica
gravado na hora (manejo_animais) e ganha um evento na linha do tempo dele.

    iatf      inseminação em etapas. O protocolo guarda o dia do D0 e as etapas (0, 8 e 10, por exemplo);
              cada etapa é um manejo. Da segunda em diante, os esperados são os animais que passaram no D0.
    remedio   remédio, com produto, dose e motivo
    vacina    vacina, com produto e dose
    cura      o que foi curado (umbigo, bicheira, casco) e, se houver, o produto
    pesagem   o peso de cada animal, em kg
    diagnostico  diagnóstico de gestação: prenha ou vazia
    outro     qualquer outro, com o nome que se quiser

Na pesagem e no diagnóstico, cada animal tem um valor, informado depois de passar o bastão.

O número do brinco, o chip e a marca de fogo apontam para um animal só: o perfil. Um chip lido que
ainda não está em nenhum animal cria o perfil na hora, na fazenda do manejo, para o curral não parar.

Só pode haver um manejo em andamento. A data pode ser anterior, para lançar o que já foi feito.
"""

import logging
import re
import uuid
from datetime import date, datetime, timedelta

from inventario import identificacao as ID
from inventario import rebanho as R
from inventario.armazenamento.banco import agora

log = logging.getLogger("inventario.rebanho")

IATF, REMEDIO, VACINA, CURA, OUTRO = "iatf", "remedio", "vacina", "cura", "outro"
PESAGEM, DIAGNOSTICO = "pesagem", "diagnostico"
COM_VALOR = (PESAGEM, DIAGNOSTICO)          # cada animal tem o seu valor
PRENHA, VAZIA = "Prenha", "Vazia"
SO_FEMEA = (IATF, DIAGNOSTICO)
TIPOS = {IATF: "IATF", REMEDIO: "Remédio", VACINA: "Vacina", CURA: "Cura", PESAGEM: "Pesagem",
         DIAGNOSTICO: "Diagnóstico", OUTRO: "Outro"}
OBRIGATORIO = {REMEDIO: ("produto", "Informe o remédio."), VACINA: ("produto", "Informe a vacina."),
               CURA: ("motivo", "Informe o que foi curado."), OUTRO: ("nome", "Informe o nome do manejo.")}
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


def aberto(banco):
    """O manejo em andamento, ou None."""
    return banco.con.execute(_SELECT + " WHERE m.fim IS NULL ORDER BY m.id DESC LIMIT 1").fetchone()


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
    if m["tipo"] in COM_VALOR:
        return TIPOS[m["tipo"]]
    return f"{TIPOS[m['tipo']]} {m['motivo'] if m['tipo'] == CURA else m['produto']}"


def ler_valor(tipo, texto):
    """'402,5 kg' -> '402,5'; 'p' -> 'Prenha'."""
    texto = _limpo(texto).lower()
    if tipo == DIAGNOSTICO:
        valor = {"p": PRENHA, "prenha": PRENHA, "prenhe": PRENHA, "v": VAZIA, "vazia": VAZIA}.get(texto)
        if valor is None:
            raise ErroManejo("Responda prenha ou vazia.")
        return valor
    achado = re.fullmatch(r"(\d{1,4})(?:[.,](\d{1,2}))?\s*(?:kg)?", texto)
    if not achado or not 10 <= int(achado[1]) <= 1500:
        raise ErroManejo("Digite o peso em kg, entre 10 e 1500.")
    decimais = (achado[2] or "").rstrip("0")
    return str(int(achado[1])) + ("," + decimais if decimais else "")


def valor_por_extenso(tipo, valor):
    return f"{valor} kg" if tipo == PESAGEM and valor else valor


def descrever(m, valor=""):
    """O manejo por inteiro, para a linha do tempo. valor: o do animal, na pesagem e no diagnóstico."""
    partes = [titulo(m), valor_por_extenso(m["tipo"], valor), m["protocolo"] if m["tipo"] == IATF else "",
              m["produto"] if m["tipo"] in (IATF, CURA, OUTRO, *COM_VALOR) else "", m["dose"],
              m["motivo"] if m["tipo"] != CURA else "", f"sêmen {m['semen']}" if m["semen"] else "",
              f"inseminador {m['inseminador']}" if m["inseminador"] else "", m["observacao"]]
    return " · ".join(p for p in partes if p)


def valores_usados(banco, coluna, tipo=None):
    """O que já foi digitado (produto, dose, sêmen…), o mais usado primeiro."""
    if coluna not in CAMPOS:
        raise ValueError(coluna)
    return [r[0] for r in banco.con.execute(
        f"SELECT {coluna} FROM manejos WHERE {coluna}<>'' AND (? IS NULL OR tipo=?) GROUP BY {coluna} "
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
        lista.append({"dia": dia, "prevista": data_prevista(p, dia), "feita": min(feitos.values(), default=""),
                      "animais": len(feitos), "esperados": len(no_d0)})
    return lista


def protocolos(banco, andando=True):
    """As IATFs em andamento (ou todas), a mais nova primeiro."""
    onde = "WHERE encerrado_em IS NULL" if andando else ""
    return banco.con.execute(f"SELECT * FROM iatf {onde} ORDER BY d0 DESC, id DESC").fetchall()


def do_animal(banco, animal_id):
    """Todos os manejos de um animal, o mais recente primeiro."""
    return banco.con.execute(
        """SELECT m.*, i.feito_em, i.tag, i.valor, p.nome AS protocolo, p.chave AS iatf_chave
           FROM manejo_animais i JOIN manejos m ON m.id=i.manejo_id LEFT JOIN iatf p ON p.id=m.iatf_id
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
def iniciar(banco, tipo, fazenda_id, data="", categoria="", iatf_id=None, dia=0, dias=DIAS_PADRAO, **campos):
    """Começa um manejo. IATF sem iatf_id cria um protocolo novo, e a data vira o D0. Devolve o id."""
    if aberto(banco) is not None:
        raise ErroManejo("Já há um manejo em andamento. Finalize-o antes de começar outro.")
    if tipo not in TIPOS:
        raise ErroManejo("Escolha o manejo.")
    if R.fazenda(banco, fazenda_id) is None:
        raise ErroManejo("Escolha a fazenda.")
    valores = {c: _limpo(campos.get(c)) for c in CAMPOS}
    campo, recado = OBRIGATORIO.get(tipo, (None, ""))
    if campo and not valores[campo]:
        raise ErroManejo(recado)
    data = ler_data(data)
    categoria = R.conferir_perfil({"categoria": _limpo(categoria)})["categoria"]
    protocolo_novo = None
    if tipo == IATF:
        if iatf_id is None:
            protocolo_novo = (valores["nome"] or f"IATF {date.fromisoformat(data):%d/%m/%Y}", ler_dias(dias))
            dia = 0
        else:
            p = protocolo(banco, iatf_id)
            if p is None or dia not in dias_de(p):
                raise ErroManejo("Essa etapa não existe na IATF.")
            if dia and data <= p["d0"]:
                raise ErroManejo(f"O D{dia} tem de ser depois do D0, que foi em {date.fromisoformat(p['d0']):%d/%m/%Y}.")
        valores["nome"] = ""
    else:
        iatf_id = dia = None
    if tipo != IATF or protocolo_novo or dia != dias_de(p)[-1]:     # só a inseminação tem sêmen e inseminador
        valores["semen"] = valores["inseminador"] = ""
    with banco.transacao():
        if protocolo_novo:
            iatf_id = banco.con.execute(
                "INSERT INTO iatf (chave, nome, dias, d0, criado_em) VALUES (?,?,?,?,?)",
                (uuid.uuid4().hex, protocolo_novo[0], ",".join(map(str, protocolo_novo[1])), data, agora())).lastrowid
        elif iatf_id is not None:
            banco.con.execute("UPDATE iatf SET encerrado_em=NULL WHERE id=?", (iatf_id,))
        manejo_id = banco.con.execute(
            f"INSERT INTO manejos (chave, tipo, {', '.join(CAMPOS)}, iatf_id, dia, fazenda_id, categoria, data, inicio) "
            f"VALUES ({','.join('?' * (len(CAMPOS) + 8))})",
            (uuid.uuid4().hex, tipo, *valores.values(), iatf_id, dia, fazenda_id, categoria, data, agora())).lastrowid
    log.info("Manejo %s iniciado: %s em %s", manejo_id, titulo(manejo(banco, manejo_id)), data)
    return manejo_id


def _conferir_aberto(banco, manejo_id):
    m = manejo(banco, manejo_id)
    if m is None or m["fim"]:
        raise ErroManejo("Esse manejo já foi finalizado.")
    return m


def finalizar(banco, manejo_id):
    """Fecha o manejo. Sem nenhum animal, ele é apagado. A última etapa completa encerra a IATF.
    Devolve quantos animais passaram."""
    m = _conferir_aberto(banco, manejo_id)
    with banco.transacao():
        if m["animais"]:
            banco.con.execute("UPDATE manejos SET fim=? WHERE id=?", (agora(), manejo_id))
            if m["tipo"] == IATF and m["dia"] == dias_de(protocolo(banco, m["iatf_id"]))[-1] and not faltando(banco, manejo_id):
                encerrar_iatf(banco, m["iatf_id"])
        else:
            apagar_vazio(banco, m)
    log.info("Manejo %s finalizado com %d animal(is)", manejo_id, m["animais"])
    return m["animais"]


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


def reabrir(banco, manejo_id):
    """Continua um manejo já finalizado: os próximos animais entram nele."""
    andando = aberto(banco)
    if andando is not None and andando["id"] != manejo_id:
        raise ErroManejo("Já há um manejo em andamento. Finalize-o antes de continuar outro.")
    with banco.transacao():
        banco.con.execute("UPDATE manejos SET fim=NULL WHERE id=?", (manejo_id,))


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
    valor: o peso ou o resultado, obrigatório na pesagem e no diagnóstico."""
    m = _conferir_aberto(banco, manejo_id)
    conferir_animal(m, animal)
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
        evento_id = banco.con.execute(
            "INSERT INTO eventos_animal (animal_id, data, tipo, descricao, manejo_id, criado_em) VALUES (?,?,?,?,?,?)",
            (animal_id, quando, R.MANEJO, descrever(m, valor), m["id"], agora())).lastrowid
        item_id = banco.con.execute(
            "INSERT INTO manejo_animais (manejo_id, animal_id, tag, feito_em, perfil_novo, evento_id, valor) "
            "VALUES (?,?,?,?,?,?,?)",
            (m["id"], animal_id, tag, quando, perfil_novo, evento_id, valor)).lastrowid
    log.info("Manejo %s: animal %s", m["id"], animal_id)
    return item_id


def registrar_chip(banco, manejo_id, tag, valor=""):
    """Um chip lido no manejo. Sem animal com ele, cria o perfil na fazenda do manejo."""
    m = _conferir_aberto(banco, manejo_id)
    animal = R.animal_do_brinco(banco, tag)
    if animal is not None:
        return registrar_animal(banco, manejo_id, animal, tag, valor=valor)
    with banco.transacao():                         # o perfil e o manejo entram juntos, ou nenhum dos dois
        feito = R.identificar_animal(banco, m["fazenda_id"], chip=tag, categoria=m["categoria"],
                                     sexo="F" if m["tipo"] in SO_FEMEA else "")
        return registrar_animal(banco, manejo_id, R.animal(banco, feito["animal_id"]), tag, feito["brincos"][0][1], valor)


def desfazer(banco, item_id):
    """Tira um animal do manejo, com o evento dele. Se a leitura tinha criado o perfil e o animal não tem
    mais nada no histórico, o perfil também sai. Devolve True se o perfil saiu."""
    i = banco.con.execute("SELECT * FROM manejo_animais WHERE id=?", (item_id,)).fetchone()
    if i is None:
        return False
    with banco.transacao():
        banco.con.execute("DELETE FROM manejo_animais WHERE id=?", (item_id,))
        banco.con.execute("DELETE FROM eventos_animal WHERE id=?", (i["evento_id"],))
        # só os dois eventos da criação: o perfil não foi completado nem usado em outro lugar
        eventos = [r[0] for r in banco.con.execute("SELECT tipo FROM eventos_animal WHERE animal_id=?", (i["animal_id"],))]
        faltou = banco.con.execute("SELECT 1 FROM contagem_itens WHERE animal_id=?", (i["animal_id"],)).fetchone()
        some = bool(i["perfil_novo"]) and not faltou and sorted(eventos) == sorted((R.ENTRADA, R.IDENTIFICACAO))
        if some:
            R.desfazer_identificacao(banco, {"animal_id": i["animal_id"], "brincos": [(i["tag"], i["perfil_novo"])]})
        m = manejo(banco, i["manejo_id"])
        if m["fim"] and not m["animais"]:
            banco.con.execute("INSERT OR IGNORE INTO manejos_apagados VALUES (?)", (m["chave"],))
            apagar_vazio(banco, m)
    log.info("Manejo %s: animal %s desfeito%s", i["manejo_id"], i["animal_id"], ", com o perfil" if some else "")
    return some
