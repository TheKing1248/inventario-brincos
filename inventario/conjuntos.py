"""Conjuntos: listas de manejos guardadas, para começar um trabalho com um toque.

Um conjunto é montado antes, com nome ("Compra de gado"), ou guardado sozinho: quando um trabalho termina, as listas de
dois ou mais manejos usadas nele ficam guardadas, e sem nome aparecem pelo que contêm ("IATF D0 + Vacina Aftosa").
Vão e vêm na troca com o celular. Um conjunto não muda: alterar é apagar o antigo e guardar outro.

Cada item: tipo; nome, produto, dose e motivo, se houver; na IATF, dia (a etapa) e dias (todas elas). Data, fazenda,
sêmen e inseminador mudam a cada vez e são pedidos ao começar.
"""

import json
import logging
import uuid

from inventario import manejo as M
from inventario.armazenamento.banco import agora

log = logging.getLogger("inventario.rebanho")

CAMPOS = ("nome", "produto", "dose", "motivo")
MAXIMO = 12                         # manejos num conjunto


def listar(banco):
    """[{chave, nome, itens}]: as que têm nome primeiro e, entre elas, a mais nova."""
    return [{"chave": c["chave"], "nome": c["nome"], "itens": json.loads(c["itens"])} for c in banco.con.execute(
        "SELECT chave, nome, itens FROM conjuntos WHERE apagado=0 ORDER BY nome='', criado_em DESC, rowid DESC")]


def conjunto(banco, chave):
    return next((c for c in listar(banco) if c["chave"] == chave), None)


def apagados(banco):
    return [r[0] for r in banco.con.execute("SELECT chave FROM conjuntos WHERE apagado=1")]


def _identidade(itens):
    """O que faz dois conjuntos serem o mesmo: os mesmos manejos, em qualquer ordem."""
    return sorted((i["tipo"], i.get("dia") or 0, *(str(i.get(c) or "").casefold() for c in CAMPOS)) for i in itens)


def titulo(item):
    """O manejo em poucas palavras, como em manejo.titulo."""
    return M.titulo({**dict.fromkeys(CAMPOS, ""), "dia": 0, **item})


def nome(c):
    return c["nome"] or " + ".join(titulo(i) for i in c["itens"])


def etapa(itens):
    """{dia, ultima} da IATF do conjunto, ou None."""
    i = next((i for i in itens if i["tipo"] == M.IATF), None)
    return {"dia": i["dia"], "dias": i["dias"], "ultima": i["dia"] == i["dias"][-1]} if i else None


def conferir(itens):
    """Os itens prontos para gravar. Levanta ErroManejo se algum está incompleto, ou se há dois iguais."""
    if not isinstance(itens, list) or not 1 <= len(itens) <= MAXIMO or not all(isinstance(i, dict) for i in itens):
        raise M.ErroManejo("Escolha pelo menos um manejo.")
    prontos = []
    for i in itens:
        tipo = i.get("tipo")
        if tipo not in M.DA_LISTA:
            raise M.ErroManejo("Escolha o manejo.")
        item = {"tipo": tipo, **{c: v for c in CAMPOS if (v := " ".join(str(i.get(c) or "").split()))}}
        campo, recado = M.OBRIGATORIO.get(tipo, (None, ""))
        if campo and not item.get(campo):
            raise M.ErroManejo(recado)
        if tipo == M.IATF:
            item.pop("nome", None)                  # o nome é de cada IATF, não da lista
            dias = i.get("dias") or M.DIAS_PADRAO
            item["dias"] = M.ler_dias(dias if isinstance(dias, str) else ",".join(map(str, dias)))
            item["dia"] = int(i.get("dia") or 0)
            if item["dia"] not in item["dias"]:
                raise M.ErroManejo("Essa etapa não existe na IATF.")
        prontos.append(item)
    if sum(i["tipo"] == M.IATF for i in prontos) > 1:
        raise M.ErroManejo("A lista só pode ter uma etapa de IATF.")
    if len({_identidade([i])[0] for i in prontos}) < len(prontos):
        raise M.ErroManejo("O mesmo manejo está duas vezes na lista.")
    return prontos


def montar(banco, itens, nome="", no_lugar_de=None):
    """Guarda um conjunto feito à mão. no_lugar_de: a chave do que está sendo alterado. Devolve a chave."""
    itens, nome = conferir(itens), " ".join((nome or "").split())
    if nome and any(c["nome"].casefold() == nome.casefold() for c in listar(banco) if c["chave"] != no_lugar_de):
        raise M.ErroManejo(f"Já há uma lista chamada “{nome}”.")
    with banco.transacao():
        if no_lugar_de:
            apagar(banco, no_lugar_de)
        return _gravar(banco, uuid.uuid4().hex, nome, itens)


def _gravar(banco, chave, nome, itens, apagado=False):
    banco.con.execute("INSERT INTO conjuntos (chave, nome, itens, apagado, criado_em) VALUES (?,?,?,?,?)",
                      (chave, nome, json.dumps(itens, ensure_ascii=False), int(apagado), agora()))
    return chave


def _ja_existe(banco, itens, nome=""):
    """Um igual, com o mesmo nome ou sem que se precise de outro nome."""
    return any(_identidade(c["itens"]) == _identidade(itens) and (not nome or c["nome"].casefold() == nome.casefold())
               for c in listar(banco))


def receber(banco, c):
    """Um conjunto que veio do celular, novo ou apagado lá. Devolve True se mudou algo aqui."""
    chave, conhecido = c["chave"], banco.con.execute("SELECT apagado FROM conjuntos WHERE chave=?", (c["chave"],)).fetchone()
    if c.get("apagado"):
        if conhecido is not None and not conhecido["apagado"]:
            apagar(banco, chave)
            return True
        if conhecido is None:                       # criada e apagada no campo: anotada para o celular parar de mandar
            _gravar(banco, chave, "", [], apagado=True)
        return False
    if conhecido is not None:
        return False
    itens, nome = conferir(c.get("itens")), " ".join(str(c.get("nome") or "").split())
    # o que já existe aqui com outra chave fica anotado como apagado: assim o celular troca o dele pelo daqui
    igual = _ja_existe(banco, itens, nome)
    _gravar(banco, chave, nome, itens, apagado=igual)
    return not igual


def apagar(banco, chave):
    with banco.transacao():
        banco.con.execute("UPDATE conjuntos SET apagado=1 WHERE chave=?", (chave,))


def guardar_usados(banco, telas):
    """As listas de dois ou mais manejos usadas num trabalho que terminou."""
    for manejos in telas:
        itens = [item_do_manejo(banco, m) for m in manejos]
        if len(itens) > 1 and not _ja_existe(banco, itens):
            _gravar(banco, uuid.uuid4().hex, "", itens)


def nome_de(banco, manejos):
    """O nome guardado da lista com estes manejos, ou vazio."""
    este = _identidade([item_do_manejo(banco, m) for m in manejos])
    return next((c["nome"] for c in listar(banco) if c["nome"] and _identidade(c["itens"]) == este), "")


def item_do_manejo(banco, m):
    item = {"tipo": m["tipo"], **{c: m[c] for c in CAMPOS if m[c]}}
    if m["iatf_id"]:
        dias = banco.con.execute("SELECT dias FROM iatf WHERE id=?", (m["iatf_id"],)).fetchone()[0]
        item |= {"dia": m["dia"], "dias": [int(d) for d in dias.split(",")]}
    return item
