"""Contagem do rebanho (balanço): escolhe-se a fazenda e o lote, e depois é só passar o bastão nos animais.

É a conferência do estoque, só que de animais. O programa sabe quem deveria estar ali (os animais do
rebanho que constam naquela fazenda e, se informado, naquele lote) e, a cada leitura, responde:

    contado         está onde deveria
    outro_lote      é da fazenda, mas consta em outro lote
    outra_fazenda   consta em outra fazenda
    sem_animal      o chip lido não está em nenhum animal
    (ja contado)    leitura repetida: não é gravada de novo

Ao finalizar, quem era esperado e não foi lido fica gravado como "faltando", junto com os totais.
Assim o resultado de uma contagem antiga não muda quando o rebanho mudar depois.

Cada animal lido ganha um evento "Contagem" na linha do tempo dele: fica o registro de que foi
visto naquele dia, naquela fazenda. Cada leitura é gravada na hora, numa transação.
"""

import logging
from datetime import datetime

from inventario import identificacao as ID
from inventario import rebanho as R
from inventario.armazenamento.banco import agora

log = logging.getLogger("inventario.rebanho")

CONTADO = "contado"
OUTRO_LOTE = "outro_lote"
OUTRA_FAZENDA = "outra_fazenda"
SEM_ANIMAL = "sem_animal"
FALTANDO = "faltando"
JA_CONTADO = "ja_contado"          # só resposta de tela; não é gravado
DE_FORA = (OUTRO_LOTE, OUTRA_FAZENDA)
DESCRICOES = {CONTADO: "Contado", OUTRO_LOTE: "De outro lote", OUTRA_FAZENDA: "De outra fazenda",
              SEM_ANIMAL: "Chip sem animal", FALTANDO: "Faltando", JA_CONTADO: "Já contado"}

ErroContagem = R.ErroRebanho

_SELECT = "SELECT c.*, f.nome AS fazenda FROM contagens c LEFT JOIN fazendas f ON f.id=c.fazenda_id"


def nome_sugerido():
    return f"Balanço {datetime.now():%Y}"


def contagem(banco, contagem_id):
    return banco.con.execute(_SELECT + " WHERE c.id=?", (contagem_id,)).fetchone()


def aberta(banco):
    """A contagem em andamento, ou None."""
    return banco.con.execute(_SELECT + " WHERE c.fim IS NULL ORDER BY c.id DESC LIMIT 1").fetchone()


def listar(banco):
    return banco.con.execute(_SELECT + " ORDER BY c.id DESC").fetchall()


def lotes_da_fazenda(banco, fazenda_id):
    return [r[0] for r in banco.con.execute(
        "SELECT DISTINCT lote FROM animais WHERE fazenda_id=? AND situacao='rebanho' AND lote<>'' "
        "ORDER BY lote COLLATE NOCASE", (fazenda_id,))]


def iniciar(banco, fazenda_id, lote="", nome="", responsavel="", observacao=""):
    """Abre uma contagem. Só pode haver uma em andamento."""
    if aberta(banco) is not None:
        raise ErroContagem("Já há uma contagem em andamento. Finalize-a antes de começar outra.")
    if R.fazenda(banco, fazenda_id) is None:
        raise ErroContagem("Escolha a fazenda que vai ser contada.")
    limpo = lambda t: " ".join((t or "").split())
    with banco.transacao():
        contagem_id = banco.con.execute(
            "INSERT INTO contagens (nome, fazenda_id, lote, responsavel, observacao, inicio) VALUES (?,?,?,?,?,?)",
            (limpo(nome) or nome_sugerido(), fazenda_id, limpo(lote), limpo(responsavel), (observacao or "").strip(),
             agora())).lastrowid
    log.info("Contagem %s iniciada: fazenda %s, lote %r", contagem_id, fazenda_id, limpo(lote))
    return contagem_id


def alterar_observacao(banco, contagem_id, observacao):
    with banco.transacao():
        banco.con.execute("UPDATE contagens SET observacao=? WHERE id=?", ((observacao or "").strip(), contagem_id))


def esperados(banco, contagem_id):
    """Os animais que deveriam estar ali: no rebanho, naquela fazenda e (se informado) naquele lote."""
    c = contagem(banco, contagem_id)
    animais = R.buscar_animais(banco, fazenda_id=c["fazenda_id"], situacao="rebanho")
    if c["lote"]:
        animais = [a for a in animais if (a["lote"] or "").lower() == c["lote"].lower()]
    return animais


def itens(banco, contagem_id, faltando=False):
    """As leituras da contagem, a mais recente primeiro (ou, com faltando=True, a lista gravada de quem faltou)."""
    return banco.con.execute(
        f"""SELECT i.*, a.marca_fogo, a.sexo, a.raca, a.categoria, a.lote, a.pasto, f.nome AS fazenda,
                  (SELECT ab.tag FROM animal_brincos ab WHERE ab.animal_id=a.id AND ab.retirado_em IS NULL
                                                          AND ab.tag NOT LIKE 'V-%' LIMIT 1) AS chip,
                  (SELECT ab.tag FROM animal_brincos ab WHERE ab.animal_id=a.id AND ab.retirado_em IS NULL
                                                          AND ab.tag LIKE 'V-%' LIMIT 1) AS visual
           FROM contagem_itens i LEFT JOIN animais a ON a.id=i.animal_id LEFT JOIN fazendas f ON f.id=a.fazenda_id
           WHERE i.contagem_id=? AND i.resultado {'=' if faltando else '<>'} ? ORDER BY i.id DESC""",
        (contagem_id, FALTANDO)).fetchall()


def faltando(banco, contagem_id):
    """Animais esperados que ainda não foram lidos. Numa contagem finalizada, é a lista gravada na hora."""
    c = contagem(banco, contagem_id)
    if c["fim"]:
        animais = [R.animal(banco, i["animal_id"]) for i in itens(banco, contagem_id, faltando=True)][::-1]
        return [a for a in animais if a is not None]        # bancos antigos: o animal pode ter sido apagado
    vistos = {i["animal_id"] for i in itens(banco, contagem_id)}
    return [a for a in esperados(banco, contagem_id) if a["id"] not in vistos]


def resumo(banco, contagem_id):
    """{esperados, contados, faltando, de_fora, sem_animal}. Numa contagem finalizada, os totais gravados."""
    c = contagem(banco, contagem_id)
    if c["fim"]:
        return {k: c[k] or 0 for k in ("esperados", "contados", "faltando", "de_fora", "sem_animal")}
    lidos = itens(banco, contagem_id)
    # quem foi contado e depois teve baixa estava ali: continua contado, e portanto entre os esperados
    na_lista = {a["id"] for a in esperados(banco, contagem_id)}
    sairam = sum(1 for i in lidos if i["resultado"] == CONTADO and i["animal_id"] not in na_lista)
    return {"esperados": len(na_lista) + sairam,
            "contados": sum(1 for i in lidos if i["resultado"] == CONTADO),
            "faltando": len(faltando(banco, contagem_id)),
            "de_fora": sum(1 for i in lidos if i["resultado"] in DE_FORA),
            "sem_animal": sum(1 for i in lidos if i["resultado"] == SEM_ANIMAL)}


def _conferir_aberta(banco, contagem_id):
    c = contagem(banco, contagem_id)
    if c is None or c["fim"]:
        raise ErroContagem("Essa contagem já foi finalizada.")
    return c


def _situar(c, animal):
    """(resultado, detalhe) de um animal que passou pela contagem c, conforme onde ele consta agora."""
    if animal["fazenda_id"] != c["fazenda_id"]:
        return OUTRA_FAZENDA, f"consta em {animal['fazenda'] or '(sem fazenda)'}"
    if c["lote"] and (animal["lote"] or "").lower() != c["lote"].lower():
        return OUTRO_LOTE, f"consta no lote {animal['lote'] or '(sem lote)'}"
    return CONTADO, ""


def rever(banco, contagem_id):
    """Acerta a contagem aberta com o que mudou no rebanho depois das leituras: o chip que era "sem animal" e
    foi identificado, e o animal que mudou de fazenda ou de lote. Assim contados + faltando = esperados."""
    c = _conferir_aberta(banco, contagem_id)
    with banco.transacao():
        for i in itens(banco, contagem_id):
            animal = R.animal_do_brinco(banco, i["tag"]) if i["animal_id"] is None else R.animal(banco, i["animal_id"])
            if animal is None or animal["situacao"] != "rebanho":
                continue
            if i["animal_id"] is None:
                registrar_animal(banco, contagem_id, animal, i["tag"], i["lido_em"])
                continue
            resultado, detalhe = _situar(c, animal)
            if resultado != i["resultado"]:
                banco.con.execute("UPDATE contagem_itens SET resultado=?, detalhe=? WHERE id=?",
                                  (resultado, detalhe, i["id"]))


def registrar_animal(banco, contagem_id, animal, tag="", quando=None):
    """Um animal passou pela contagem. Devolve (resultado, id do item); o id é None na leitura repetida."""
    c = _conferir_aberta(banco, contagem_id)
    if tag:         # o mesmo chip pode ter sido lido antes de o animal ser identificado
        with banco.transacao():
            banco.con.execute("DELETE FROM contagem_itens WHERE contagem_id=? AND tag=? AND animal_id IS NULL",
                              (contagem_id, tag))
    if banco.con.execute("SELECT 1 FROM contagem_itens WHERE contagem_id=? AND animal_id=?",
                         (contagem_id, animal["id"])).fetchone():
        return JA_CONTADO, None
    if animal["situacao"] != "rebanho":
        raise ErroContagem(f"O animal nº {animal['id']} consta como {animal['situacao']}.")
    onde = c["fazenda"] + (f", lote {c['lote']}" if c["lote"] else "")
    resultado, detalhe = _situar(c, animal)
    quando = quando or agora()
    with banco.transacao():
        evento_id = R._evento(banco, animal["id"], R.CONTAGEM,
                              f"{'Contado' if resultado == CONTADO else 'Visto'} em “{c['nome']}” · {onde}"
                              + (f" ({detalhe})" if detalhe else ""), quando)
        item_id = banco.con.execute(
            "INSERT INTO contagem_itens (contagem_id, animal_id, tag, lido_em, resultado, detalhe, evento_id) "
            "VALUES (?,?,?,?,?,?,?)", (contagem_id, animal["id"], tag or "", quando, resultado, detalhe, evento_id)
        ).lastrowid
    log.info("Contagem %s: animal %s -> %s %s", contagem_id, animal["id"], resultado, detalhe)
    return resultado, item_id


def registrar_chip(banco, contagem_id, tag):
    """Chip lido pelo bastão. Se não está em nenhum animal, fica anotado como "sem animal"."""
    animal = R.animal_do_brinco(banco, tag)
    if animal is not None:
        return registrar_animal(banco, contagem_id, animal, tag)
    _conferir_aberta(banco, contagem_id)
    if banco.con.execute("SELECT 1 FROM contagem_itens WHERE contagem_id=? AND tag=? AND animal_id IS NULL",
                         (contagem_id, tag)).fetchone():
        return JA_CONTADO, None
    b = banco.brinco(tag)
    detalhe = "brinco não cadastrado" if b is None else f"brinco consta como {b['status']} no estoque"
    with banco.transacao():
        item_id = banco.con.execute(
            "INSERT INTO contagem_itens (contagem_id, animal_id, tag, lido_em, resultado, detalhe) VALUES (?,?,?,?,?,?)",
            (contagem_id, None, tag, agora(), SEM_ANIMAL, detalhe)).lastrowid
    log.info("Contagem %s: chip %s sem animal (%s)", contagem_id, tag, detalhe)
    return SEM_ANIMAL, item_id


def desfazer_item(banco, item_id):
    """Apaga uma leitura da contagem (e o evento que ela pôs na linha do tempo do animal)."""
    i = banco.con.execute("SELECT * FROM contagem_itens WHERE id=?", (item_id,)).fetchone()
    if i is None:
        return
    _conferir_aberta(banco, i["contagem_id"])
    with banco.transacao():
        if i["evento_id"]:
            banco.con.execute("DELETE FROM eventos_animal WHERE id=?", (i["evento_id"],))
        banco.con.execute("DELETE FROM contagem_itens WHERE id=?", (item_id,))
    log.info("Contagem %s: leitura %s desfeita", i["contagem_id"], item_id)


def trazer_de_fora(banco, contagem_id):
    """Os animais lidos que constavam em outra fazenda ou outro lote passam a constar aqui: os de outra
    fazenda são transferidos e os de outro lote têm o lote corrigido. Devolve quantos foram trazidos."""
    c = _conferir_aberta(banco, contagem_id)
    trazidos = 0
    with banco.transacao():
        for i in itens(banco, contagem_id):
            if i["resultado"] not in DE_FORA:
                continue
            if i["resultado"] == OUTRA_FAZENDA:
                R.transferir(banco, i["animal_id"], c["fazenda_id"])
            if c["lote"]:
                R.corrigir_animal(banco, i["animal_id"], lote=c["lote"])
            banco.con.execute("UPDATE contagem_itens SET resultado=?, detalhe=? WHERE id=?",
                              (CONTADO, f"trazido para cá ({i['detalhe']})", i["id"]))
            trazidos += 1
    log.info("Contagem %s: %d animal(is) de fora trazidos para a fazenda/lote", contagem_id, trazidos)
    return trazidos


def finalizar(banco, contagem_id):
    """Fecha a contagem: grava quem faltou e os totais. Devolve o resumo."""
    rever(banco, contagem_id)
    faltaram = faltando(banco, contagem_id)
    totais = resumo(banco, contagem_id)
    quando = agora()
    with banco.transacao():
        for a in faltaram:
            banco.con.execute(
                "INSERT INTO contagem_itens (contagem_id, animal_id, tag, lido_em, resultado) VALUES (?,?,?,?,?)",
                (contagem_id, a["id"], "", quando, FALTANDO))
        banco.con.execute(
            "UPDATE contagens SET fim=?, esperados=?, contados=?, faltando=?, de_fora=?, sem_animal=? WHERE id=?",
            (quando, totais["esperados"], totais["contados"], totais["faltando"], totais["de_fora"],
             totais["sem_animal"], contagem_id))
    log.info("Contagem %s finalizada: %s", contagem_id, totais)
    return totais


def texto_do_item(i):
    """Como o animal (ou o chip solto) de um item aparece nas listas."""
    if i["animal_id"] is None:
        return ID.formatar(i["tag"])
    partes = [f"nº {i['animal_id']}"] + [ID.formatar(t) for t in (i["chip"], i["visual"]) if t]
    if i["marca_fogo"]:
        partes.append(f"marca {i['marca_fogo']}")
    return " · ".join(partes)
