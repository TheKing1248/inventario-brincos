"""Só pesar: animais sem brinco nem número, um peso depois do outro (1, 2, 3…).

    iniciar() -> pesar(), animal por animal -> finalizar()

Nenhum animal do rebanho é criado nem alterado. Só há uma pesagem aberta por vez, e ela sobrevive ao fechamento do
programa. As que vêm do celular chegam finalizadas. O peso segue as regras da venda (inventario/venda.py).
"""

import logging
import uuid
from decimal import Decimal

from inventario import rebanho as R
from inventario import venda as V
from inventario.armazenamento.banco import agora

log = logging.getLogger("inventario.app")


class ErroPesagem(R.ErroRebanho):
    """Recusado; a mensagem é para o usuário."""


_limpo = lambda t: " ".join(str(t or "").split())


def pesagem(banco, pesagem_id):
    return banco.con.execute("SELECT * FROM pesagens WHERE id=?", (pesagem_id,)).fetchone()


def aberta(banco):
    return banco.con.execute("SELECT * FROM pesagens WHERE fim IS NULL ORDER BY id DESC LIMIT 1").fetchone()


def listar(banco):
    """Da mais nova para a mais antiga."""
    return banco.con.execute("SELECT * FROM pesagens ORDER BY inicio DESC, id DESC").fetchall()


def iniciar(banco, nome=""):
    if aberta(banco) is not None:
        raise ErroPesagem("Já há uma pesagem em andamento. Finalize-a antes de começar outra.")
    with banco.transacao():
        pesagem_id = banco.con.execute("INSERT INTO pesagens (chave, nome, inicio) VALUES (?,?,?)",
                                       (uuid.uuid4().hex, _limpo(nome), agora())).lastrowid
    log.info("Pesagem %s iniciada", pesagem_id)
    return pesagem_id


def renomear(banco, pesagem_id, nome):
    with banco.transacao():
        banco.con.execute("UPDATE pesagens SET nome=? WHERE id=?", (_limpo(nome), pesagem_id))


def _conferir_aberta(banco, pesagem_id):
    p = pesagem(banco, pesagem_id)
    if p is None or p["fim"]:
        raise ErroPesagem("Esta pesagem não está aberta.")


def itens(banco, pesagem_id):
    """Os pesos, o último primeiro. numero é a ordem em que o animal passou."""
    return banco.con.execute("SELECT *, ROW_NUMBER() OVER (ORDER BY id) AS numero FROM pesagem_pesos WHERE pesagem_id=? "
                             "ORDER BY id DESC", (pesagem_id,)).fetchall()


def pesar(banco, pesagem_id, texto, da_balanca=False):
    """Mais um animal. Devolve (id do item, peso como ficou escrito)."""
    _conferir_aberta(banco, pesagem_id)
    kg = V.ler_peso(V.peso_escrito(texto) if da_balanca else texto)
    with banco.transacao():
        item_id = banco.con.execute("INSERT INTO pesagem_pesos (pesagem_id, kg, da_balanca, pesado_em) VALUES (?,?,?,?)",
                                    (pesagem_id, kg, int(da_balanca), agora())).lastrowid
    log.info("Pesagem %s: %s kg%s", pesagem_id, kg, " (balança)" if da_balanca else "")
    return item_id, kg


def corrigir(banco, item_id, texto):
    kg = V.ler_peso(texto)
    with banco.transacao():
        banco.con.execute("UPDATE pesagem_pesos SET kg=?, da_balanca=0 WHERE id=?", (kg, item_id))


def tirar(banco, item_id):
    with banco.transacao():
        banco.con.execute("DELETE FROM pesagem_pesos WHERE id=?", (item_id,))


def resumo(banco, pesagem_id):
    """{animais, kg, media, leve, pesado}; os três últimos são None sem nenhum peso."""
    pesos = [Decimal(i["kg"].replace(",", ".")) for i in itens(banco, pesagem_id)]
    kg = sum(pesos, Decimal(0))
    return {"animais": len(pesos), "kg": kg, "media": kg / len(pesos) if pesos else None,
            "leve": min(pesos, default=None), "pesado": max(pesos, default=None)}


def finalizar(banco, pesagem_id):
    _conferir_aberta(banco, pesagem_id)
    if not itens(banco, pesagem_id):
        raise ErroPesagem("Nenhum animal pesado ainda.")
    with banco.transacao():
        banco.con.execute("UPDATE pesagens SET fim=? WHERE id=?", (agora(), pesagem_id))
    log.info("Pesagem %s finalizada", pesagem_id)
    return resumo(banco, pesagem_id)


def reabrir(banco, pesagem_id):
    if aberta(banco) is not None:
        raise ErroPesagem("Finalize a pesagem em andamento antes de continuar outra.")
    with banco.transacao():
        banco.con.execute("UPDATE pesagens SET fim=NULL WHERE id=?", (pesagem_id,))


def apagar(banco, pesagem_id):
    """A que veio do celular não volta a entrar."""
    p = pesagem(banco, pesagem_id)
    if p is None:
        return
    with banco.transacao():
        banco.con.execute("INSERT OR IGNORE INTO manejos_apagados VALUES (?)", (p["chave"],))
        banco.con.execute("DELETE FROM pesagem_pesos WHERE pesagem_id=?", (pesagem_id,))
        banco.con.execute("DELETE FROM pesagens WHERE id=?", (pesagem_id,))
    log.info("Pesagem %s apagada", pesagem_id)


# ------------------------- celular -------------------------
def chaves_recebidas(banco):
    return [r[0] for r in banco.con.execute("SELECT chave FROM pesagens UNION SELECT chave FROM manejos_apagados")]


def receber(banco, dados):
    """Grava uma pesagem finalizada no celular. Devolve False se ela já está aqui. ValueError se veio incompleta."""
    chave, inicio, fim, pesos = (dados.get(c) for c in ("chave", "inicio", "fim", "pesos"))
    if not (isinstance(chave, str) and chave and isinstance(pesos, list) and pesos):
        raise ValueError("sem chave ou sem pesos")
    if chave in chaves_recebidas(banco):
        return False
    linhas = [(V.ler_peso(p.get("kg")), int(bool(p.get("da_balanca"))), p.get("pesado_em") or inicio) for p in pesos]
    pesagem_id = banco.con.execute("INSERT INTO pesagens (chave, nome, inicio, fim) VALUES (?,?,?,?)",
                                   (chave, _limpo(dados.get("nome")), inicio, fim)).lastrowid
    banco.con.executemany("INSERT INTO pesagem_pesos (pesagem_id, kg, da_balanca, pesado_em) VALUES (?,?,?,?)",
                          [(pesagem_id, *linha) for linha in linhas])
    return True
