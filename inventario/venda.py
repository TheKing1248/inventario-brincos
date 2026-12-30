"""Regras da venda de gado: quem embarcou, com que peso e por quanto.

    iniciar() -> registrar_chip()/registrar_animal() + pesar(), animal por animal -> finalizar()

O animal entra na venda assim que o brinco é lido, mesmo sem peso: nenhum se perde porque a balança não respondeu.
Enquanto a venda está aberta ninguém sai do rebanho. Ao finalizar, todos recebem a baixa "vendido" de uma vez, com o
comprador, o peso e o valor na linha do tempo. Reabrir traz todos de volta. Só há uma venda aberta por vez, e ela
sobrevive ao fechamento do programa. As contas do preço ficam em inventario/preco.py.
"""

import logging
import re
import uuid
from datetime import date
from decimal import Decimal

from inventario import manejo as M
from inventario import preco as P
from inventario import rebanho as R
from inventario.armazenamento.banco import agora

log = logging.getLogger("inventario.app")

PESO_MINIMO, PESO_MAXIMO = 20, 2000
NA_VENDA, PERFIL_NOVO, JA_NA_VENDA = "na_venda", "perfil_novo", "ja_na_venda"
CAMPOS = ("comprador", "documento", "observacao")


class ErroVenda(R.ErroRebanho):
    """Recusado; a mensagem é para o usuário."""


_limpo = lambda t: " ".join(str(t or "").split())


def ler_peso(texto):
    """'402,5 kg' -> '402,5'. Guardado assim, com vírgula e sem zeros a mais."""
    t = _limpo(texto).lower().removesuffix("kg").strip().replace(".", ",")
    if not re.fullmatch(r"\d{1,4}(,\d{1,2})?", t) or not PESO_MINIMO <= (kg := Decimal(t.replace(",", "."))) <= PESO_MAXIMO:
        raise ErroVenda(f"Escreva o peso em kg, de {PESO_MINIMO} a {PESO_MAXIMO}.")
    return peso_escrito(kg)


def peso_escrito(kg):
    texto = f"{Decimal(str(kg)).quantize(Decimal('0.01')):f}"
    return texto.rstrip("0").rstrip(".").replace(".", ",")


# ------------------------- a venda -------------------------
_SELECT = "SELECT v.*, f.nome AS fazenda FROM vendas v LEFT JOIN fazendas f ON f.id=v.fazenda_id"


def venda(banco, venda_id):
    return banco.con.execute(_SELECT + " WHERE v.id=?", (venda_id,)).fetchone()


def aberta(banco):
    return banco.con.execute(_SELECT + " WHERE v.fim IS NULL ORDER BY v.id DESC LIMIT 1").fetchone()


def listar(banco):
    """As vendas, da mais nova para a mais antiga."""
    return banco.con.execute(_SELECT + " ORDER BY v.data DESC, v.id DESC").fetchall()


def compradores(banco):
    return [r[0] for r in banco.con.execute("SELECT DISTINCT comprador FROM vendas WHERE comprador<>'' ORDER BY comprador COLLATE NOCASE")]


def iniciar(banco, fazenda_id, comprador="", preco=None, data="", documento="", observacao=""):
    """Abre uma venda e devolve o id. preco: um Preco, ou None para combinar depois."""
    if fazenda_id is None or R.fazenda(banco, fazenda_id) is None:
        raise ErroVenda("Escolha a fazenda de onde o gado sai.")
    if aberta(banco) is not None:
        raise ErroVenda("Já há uma venda em andamento. Finalize-a antes de começar outra.")
    with banco.transacao():
        venda_id = banco.con.execute(
            "INSERT INTO vendas (chave, fazenda_id, comprador, documento, preco, data, observacao, inicio) VALUES (?,?,?,?,?,?,?,?)",
            (uuid.uuid4().hex, fazenda_id, _limpo(comprador), _limpo(documento), P.guardar(preco), M.ler_data(data),
             _limpo(observacao), agora())).lastrowid
    log.info("Venda %s iniciada", venda_id)
    return venda_id


def alterar(banco, venda_id, preco=None, data="", **campos):
    """Muda comprador, documento, data, observação e preço da venda aberta. O preço vale para todos os animais dela."""
    _conferir_aberta(banco, venda_id)
    valores = {c: _limpo(campos[c]) for c in CAMPOS if c in campos}
    valores.update(preco=P.guardar(preco), data=M.ler_data(data))
    with banco.transacao():
        banco.con.execute(f"UPDATE vendas SET {', '.join(f'{c}=?' for c in valores)} WHERE id=?", (*valores.values(), venda_id))


def _conferir_aberta(banco, venda_id):
    v = venda(banco, venda_id)
    if v is None or v["fim"]:
        raise ErroVenda("Esta venda não está aberta.")
    return v


# ------------------------- os animais -------------------------
def itens(banco, venda_id):
    """Os animais da venda, o último que entrou primeiro, com o perfil de cada um."""
    return banco.con.execute(
        """SELECT i.*, a.marca_fogo, a.nome, a.sexo, a.raca, a.categoria, a.lote, a.nascimento, a.situacao,
                  (SELECT ab.tag FROM animal_brincos ab WHERE ab.animal_id=a.id AND ab.retirado_em IS NULL
                                                          AND ab.tag NOT LIKE 'V-%' LIMIT 1) AS chip,
                  (SELECT ab.tag FROM animal_brincos ab WHERE ab.animal_id=a.id AND ab.retirado_em IS NULL
                                                          AND ab.tag LIKE 'V-%' LIMIT 1) AS visual
           FROM venda_animais i JOIN animais a ON a.id=i.animal_id WHERE i.venda_id=? ORDER BY i.id DESC""", (venda_id,)).fetchall()


def item(banco, item_id):
    return banco.con.execute("SELECT * FROM venda_animais WHERE id=?", (item_id,)).fetchone()


def registrar_animal(banco, venda_id, animal, tag="", perfil_novo=""):
    """Um animal entra na venda, ainda sem peso. Devolve (resposta, id do item); o que já estava devolve o item dele."""
    _conferir_aberta(banco, venda_id)
    if animal["situacao"] != "rebanho":
        raise ErroVenda({"vendido": "Já foi vendido", "morto": "Consta como morto"}.get(animal["situacao"], "Consta como desaparecido"))
    ja = banco.con.execute("SELECT id FROM venda_animais WHERE venda_id=? AND animal_id=?", (venda_id, animal["id"])).fetchone()
    if ja:
        return JA_NA_VENDA, ja["id"]
    with banco.transacao():
        item_id = banco.con.execute(
            "INSERT INTO venda_animais (venda_id, animal_id, tag, passou_em, perfil_novo) VALUES (?,?,?,?,?)",
            (venda_id, animal["id"], tag, agora(), perfil_novo)).lastrowid
    log.info("Venda %s: animal %s", venda_id, animal["id"])
    return (PERFIL_NOVO if perfil_novo else NA_VENDA), item_id


def registrar_chip(banco, venda_id, tag):
    """Um chip lido. Sem animal com ele, cria o perfil na fazenda da venda."""
    v = _conferir_aberta(banco, venda_id)
    animal = R.animal_do_brinco(banco, tag)
    if animal is not None:
        return registrar_animal(banco, venda_id, animal, tag)
    with banco.transacao():
        feito = R.identificar_animal(banco, v["fazenda_id"], chip=tag)
        return registrar_animal(banco, venda_id, R.animal(banco, feito["animal_id"]), tag, feito["brincos"][0][1])


def pesar(banco, item_id, texto, da_balanca=False):
    """Grava o peso de um animal da venda; o de antes é trocado. Devolve o peso como ficou escrito."""
    i = item(banco, item_id)
    if i is None:
        raise ErroVenda("Este animal não está mais na venda.")
    _conferir_aberta(banco, i["venda_id"])
    kg = ler_peso(peso_escrito(texto) if da_balanca else texto)
    with banco.transacao():
        banco.con.execute("UPDATE venda_animais SET kg=?, da_balanca=? WHERE id=?", (kg, int(da_balanca), item_id))
    log.info("Venda %s: animal %s com %s kg%s", i["venda_id"], i["animal_id"], kg, " (balança)" if da_balanca else "")
    return kg


def tirar(banco, item_id):
    """Tira um animal da venda aberta. O perfil criado na leitura some junto, se ele não teve mais nada."""
    i = item(banco, item_id)
    if i is None:
        return
    _conferir_aberta(banco, i["venda_id"])
    with banco.transacao():
        banco.con.execute("DELETE FROM venda_animais WHERE id=?", (item_id,))
        # só os dois eventos da criação: o perfil não foi completado nem usado em outro lugar
        eventos = sorted(r[0] for r in banco.con.execute("SELECT tipo FROM eventos_animal WHERE animal_id=?", (i["animal_id"],)))
        faltou = banco.con.execute("SELECT 1 FROM contagem_itens WHERE animal_id=?", (i["animal_id"],)).fetchone()
        if i["perfil_novo"] and not faltou and eventos == sorted((R.ENTRADA, R.IDENTIFICACAO)):
            R.desfazer_identificacao(banco, {"animal_id": i["animal_id"], "brincos": [(i["tag"], i["perfil_novo"])]})


# ------------------------- as contas -------------------------
def valor_do_item(preco, i):
    """Os centavos deste animal; None se falta o preço ou o peso."""
    if preco is None or not i["kg"] and preco.tipo != P.CABECA:
        return None
    return P.valor(preco, i["kg"])


def resumo(banco, venda_id):
    """{animais, sem_peso, kg, media, arrobas, valor}. valor é None sem preço; arrobas, quando o preço não é por arroba."""
    preco, lista = P.abrir(venda(banco, venda_id)["preco"]), itens(banco, venda_id)
    pesos = [Decimal(i["kg"].replace(",", ".")) for i in lista if i["kg"]]
    kg = sum(pesos, Decimal(0))
    return {"animais": len(lista), "sem_peso": len(lista) - len(pesos), "kg": kg,
            "media": kg / len(pesos) if pesos else None,
            "arrobas": P.arrobas(kg, preco.rendimento) if preco and preco.tipo == P.ARROBA else None,
            "valor": None if preco is None else sum(valor_do_item(preco, i) or 0 for i in lista)}


# ------------------------- fim -------------------------
def _motivo(v, preco, i):
    valor = valor_do_item(preco, i)
    return " · ".join(p for p in (f"para {v['comprador']}" if v["comprador"] else "", i["kg"] and f"{i['kg']} kg",
                                  P.reais(valor) if valor is not None else "") if p)


def dar_baixa(banco, venda_id):
    """Os animais da venda saem do rebanho. Quem já saiu por outro motivo fica como está. Devolve quantos ficaram."""
    v, ficaram = venda(banco, venda_id), 0
    preco = P.abrir(v["preco"])
    for i in reversed(itens(banco, venda_id)):
        if i["situacao"] == "rebanho":
            R.mudar_situacao(banco, i["animal_id"], "vendido", v["data"], _motivo(v, preco, i))
        elif i["situacao"] != "vendido":
            ficaram += 1
    return ficaram


def finalizar(banco, venda_id):
    """Fecha a venda e dá baixa em todos: ou saem todos, ou nenhum. Devolve o resumo."""
    _conferir_aberta(banco, venda_id)
    if not itens(banco, venda_id):
        raise ErroVenda("Nenhum animal nesta venda ainda.")
    with banco.transacao():
        dar_baixa(banco, venda_id)
        banco.con.execute("UPDATE vendas SET fim=? WHERE id=?", (agora(), venda_id))
    log.info("Venda %s finalizada", venda_id)
    return resumo(banco, venda_id)


def reabrir(banco, venda_id):
    """Desfaz o fim: os animais voltam ao rebanho e a venda fica aberta para corrigir."""
    v = venda(banco, venda_id)
    if v is None or not v["fim"]:
        raise ErroVenda("Esta venda já está aberta.")
    if aberta(banco) is not None:
        raise ErroVenda("Finalize a venda em andamento antes de reabrir outra.")
    with banco.transacao():
        for i in itens(banco, venda_id):
            if i["situacao"] == "vendido":
                R.mudar_situacao(banco, i["animal_id"], "rebanho", "", "venda reaberta")
        banco.con.execute("UPDATE vendas SET fim=NULL WHERE id=?", (venda_id,))
    log.info("Venda %s reaberta", venda_id)


def cancelar(banco, venda_id):
    """Apaga a venda aberta. Os animais nunca saíram do rebanho; a que veio do celular não volta a entrar."""
    v = _conferir_aberta(banco, venda_id)
    with banco.transacao():
        for i in itens(banco, venda_id):
            tirar(banco, i["id"])
        banco.con.execute("INSERT OR IGNORE INTO manejos_apagados VALUES (?)", (v["chave"],))
        banco.con.execute("DELETE FROM vendas WHERE id=?", (venda_id,))
    log.info("Venda %s cancelada", venda_id)


# ------------------------- celular -------------------------
def chaves_recebidas(banco):
    """As vendas que o celular não precisa mais mandar."""
    return [r[0] for r in banco.con.execute("SELECT chave FROM vendas")] + \
        [r[0] for r in banco.con.execute("SELECT chave FROM manejos_apagados")]


def ja_recebida(banco, chave):
    return banco.con.execute("SELECT 1 FROM vendas WHERE chave=? UNION SELECT 1 FROM manejos_apagados WHERE chave=?",
                             (chave, chave)).fetchone() is not None
