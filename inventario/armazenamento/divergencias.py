"""O que o celular e o computador dizem diferente sobre a mesma coisa, à espera de alguém escolher.

Quem descobre a diferença é a importação (celular.py e celular_manejo.py). Ela não decide: fica valendo o que está
neste banco, e o valor do celular é guardado aqui, com as datas dos dois lados, até a escolha na tela.

    receber()     anota uma edição do celular; a que já chegou não entra de novo
    guardar()     anota uma diferença; a mais nova sobre o mesmo campo toma o lugar da anterior
    pendentes()   as que faltam escolher
    escolher()    fica com o valor do celular, pelas mesmas regras de quem edita à mão, ou com o do computador

Nada é apagado: a escolha feita fica na tabela, com a data.
"""

import json
import logging
import re

from inventario import estoque as E
from inventario import rebanho as R
from inventario.armazenamento.banco import agora

log = logging.getLogger("inventario.app")

CHAVE = re.compile(r"^[0-9a-f]{32}$")
BRINCO, ANIMAL = "brinco", "animal"
CELULAR, COMPUTADOR = "celular", "computador"
SITUACAO = "situacao"               # a do brinco no estoque
# como a diferença acabou sem escolha: outra mais nova tomou o lugar, ou não há mais o que escolher
SUBSTITUIDA, SEM_DIFERENCA = "substituida", "sem_diferenca"


def iguais(a, b):
    return (a or "").strip().casefold() == (b or "").strip().casefold()


def valores_de_antes(item):
    """{campo: o valor que o celular tinha recebido daqui}, nos campos que ele mudou."""
    antes = item.get("antes")
    return {c: " ".join(str(v or "").split()) for c, v in antes.items()} if isinstance(antes, dict) else {}


def receber(banco, item, tipo, alvo, valores):
    """Anota a edição. Devolve o que o celular já tinha mandado sobre isto, {campo: valor}, ou None se é repetida."""
    chave, ja_mandou = item.get("chave") or "", {}
    # a chave é procurada sozinha: o chip pode ter passado para outro animal desde a primeira vez
    if banco.con.execute("SELECT 1 FROM edicoes_recebidas WHERE chave=?", (chave,)).fetchone():
        return None
    for linha in banco.con.execute("SELECT valores FROM edicoes_recebidas WHERE tipo=? AND alvo=? ORDER BY rowid",
                                   (tipo, str(alvo))):
        ja_mandou.update(json.loads(linha["valores"]))
    if CHAVE.match(chave):                    # sem chave (aplicativo 0.9), quem não deixa repetir é o próprio valor
        banco.con.execute("INSERT INTO edicoes_recebidas (chave, tipo, alvo, valores, recebida_em) VALUES (?,?,?,?,?)",
                          (chave, tipo, str(alvo), json.dumps(valores, ensure_ascii=False), agora()))
    return ja_mandou


def o_que_fazer(valor, aqui, conhecidos):
    """O que fazer com um campo editado no celular: "gravar", "perguntar" ou None (nada muda).

    conhecidos: os valores que não são uma mudança feita aqui: o que o celular tinha recebido, o que ele mesmo mandou
    antes e o que estava aqui antes deste arquivo. Só há dúvida quando os dois lados mudaram."""
    if not valor or valor == aqui:
        return None
    if not aqui or any(iguais(aqui, c) for c in conhecidos if c):
        return "gravar"                       # inclusive quando só mudou a maiúscula
    return None if iguais(valor, aqui) else "perguntar"


def guardar(banco, tipo, alvo, campo, do_celular, celular_em, do_computador, computador_em, origem=""):
    """Anota a diferença. Devolve False se esta mesma edição do celular já esteve aqui."""
    chave = (tipo, str(alvo), campo)
    if banco.con.execute("SELECT 1 FROM divergencias WHERE tipo=? AND alvo=? AND campo=? AND do_celular=? AND celular_em=?",
                         (*chave, do_celular, celular_em)).fetchone():
        return False
    encerrar(banco, *chave)
    banco.con.execute(
        "INSERT INTO divergencias (tipo, alvo, campo, do_celular, celular_em, do_computador, computador_em, origem, criada_em) "
        "VALUES (?,?,?,?,?,?,?,?,?)", (*chave, do_celular, celular_em, do_computador, computador_em, origem, agora()))
    log.info("Celular e computador diferentes: %s %s, %s: celular %r (%s), computador %r (%s)", *chave,
             do_celular, celular_em, do_computador, computador_em)
    return True


def encerrar(banco, tipo, alvo, campo, como=SUBSTITUIDA):
    """O campo recebeu um valor mais novo: a pergunta antiga sobre ele perde o sentido."""
    banco.con.execute("UPDATE divergencias SET escolha=?, resolvida_em=? WHERE tipo=? AND alvo=? AND campo=? AND escolha=''",
                      (como, agora(), tipo, str(alvo), campo))


def pendentes(banco):
    """As que faltam escolher, da mais antiga para a mais nova. do_computador é o valor de agora.

    Se nesse meio tempo os dois lados ficaram iguais, ou o brinco foi para um animal, não há mais o que perguntar."""
    lista, resolvidas = [], []
    for linha in banco.con.execute("SELECT * FROM divergencias WHERE escolha='' ORDER BY id").fetchall():
        d = dict(linha)
        ficha = _ficha(banco, d)
        aqui = None if ficha is None else (ficha["status" if d["campo"] == SITUACAO else d["campo"]] or "")
        if aqui is None or iguais(aqui, d["do_celular"]) or d["campo"] == SITUACAO and aqui == E.APLICADO_NO_ANIMAL:
            resolvidas.append(d["id"])
            continue
        if aqui != d["do_computador"]:                      # mudou aqui depois da troca
            quando = ficha["situacao_em"] if d["campo"] == SITUACAO else ""
            d["do_computador"], d["computador_em"] = aqui, quando or ficha["atualizado_em"]
        lista.append({**d, "ficha": ficha})
    if resolvidas:
        with banco.transacao():
            banco.con.executemany("UPDATE divergencias SET escolha=?, resolvida_em=? WHERE id=?",
                                  [(SEM_DIFERENCA, agora(), i) for i in resolvidas])
    return lista


def escolher(banco, numero, lado):
    """Resolve uma diferença. Levanta ErroRebanho, sem mudar nada, se as regras não aceitam o valor do celular."""
    d = next((d for d in pendentes(banco) if d["id"] == numero), None)
    if d is None:
        return False
    if lado not in (CELULAR, COMPUTADOR):
        raise ValueError(f"lado desconhecido: {lado!r}")
    with banco.transacao():
        if lado == CELULAR:
            _gravar(banco, d)
        banco.con.execute("UPDATE divergencias SET escolha=?, resolvida_em=?, do_computador=?, computador_em=? WHERE id=?",
                          (lado, agora(), d["do_computador"], d["computador_em"], numero))
    log.info("Escolhido o do %s: %s %s, %s: celular %r, computador %r", lado, d["tipo"], d["alvo"], d["campo"],
             d["do_celular"], d["do_computador"])
    return True


def _ficha(banco, d):
    return banco.brinco(d["alvo"]) if d["tipo"] == BRINCO else R.animal(banco, int(d["alvo"]))


def _gravar(banco, d):
    campo, valor = d["campo"], d["do_celular"]
    if d["tipo"] == BRINCO:
        banco.salvar_brinco(d["alvo"], **{"status" if campo == SITUACAO else campo: valor})
    elif campo == "visual":
        R.trocar_numero(banco, int(d["alvo"]), valor)
    else:
        novos = {campo: valor}
        if campo == "categoria" and R.SEXO_DA_CATEGORIA.get(valor.capitalize()):
            novos["sexo"] = R.SEXO_DA_CATEGORIA[valor.capitalize()]     # escolher "Touro" também diz que é macho
        R.corrigir_animal(banco, int(d["alvo"]), **novos)
