"""O preço de uma venda de gado e a conta de cada animal.

    arroba  R$ por arroba de carne: peso vivo × rendimento de carcaça ÷ 15
    kg      R$ por quilo vivo
    cabeca  R$ por animal, seja qual for o peso

As contas são em centavos e com Decimal. O valor de cada animal é arredondado ao centavo e o total é a soma deles:
assim a lista sempre fecha com o total. Guardado como texto: "arroba:32000:50", "kg:1050", "cabeca:350000".
"""

import re
from collections import namedtuple
from decimal import ROUND_HALF_UP, Decimal

ARROBA, KG, CABECA = "arroba", "kg", "cabeca"
NOMES = {ARROBA: "por arroba", KG: "por kg vivo", CABECA: "por cabeça"}
KG_DA_ARROBA = 15
RENDIMENTO_PADRAO = "50"


class ErroPreco(ValueError):
    """Recusado; a mensagem é para o usuário."""


Preco = namedtuple("Preco", "tipo centavos rendimento")     # rendimento: Decimal em %, só na arroba


def ler_dinheiro(texto):
    """'R$ 1.320,50' -> 132050"""
    t = re.sub(r"[R$\s]", "", str(texto or ""))
    if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d{1,2})?", t):
        t = t.replace(".", "")
    if not re.fullmatch(r"\d{1,7}([.,]\d{1,2})?", t):
        raise ErroPreco("Escreva o preço assim: 320,00.")
    centavos = int(Decimal(t.replace(",", ".")) * 100)
    if not centavos:
        raise ErroPreco("O preço não pode ser zero.")
    return centavos


def ler(tipo, texto, rendimento=RENDIMENTO_PADRAO):
    if tipo not in NOMES:
        raise ErroPreco("Escolha se o preço é por arroba, por kg ou por cabeça.")
    centavos = ler_dinheiro(texto)
    if tipo != ARROBA:
        return Preco(tipo, centavos, None)
    r = str(rendimento or "").replace("%", "").replace(",", ".").strip()
    if not re.fullmatch(r"\d{2}(\.\d{1,2})?", r) or not 40 <= Decimal(r) <= 70:
        raise ErroPreco("O rendimento de carcaça vai de 40 a 70%.")
    return Preco(tipo, centavos, Decimal(r))


def guardar(preco):
    if preco is None:
        return ""
    fim = f":{_curto(preco.rendimento)}" if preco.tipo == ARROBA else ""
    return f"{preco.tipo}:{preco.centavos}{fim}"


def abrir(texto):
    """O contrário de guardar(). Vazio = venda ainda sem preço."""
    if not texto:
        return None
    m = re.fullmatch(r"(?:(arroba):(\d{1,9}):(\d{2}(?:\.\d{1,2})?)|(kg|cabeca):(\d{1,9}))", texto)
    if not m:
        raise ErroPreco("O preço desta venda não pôde ser lido.")
    return Preco(ARROBA, int(m[2]), Decimal(m[3])) if m[1] else Preco(m[4], int(m[5]), None)


def valor(preco, kg):
    """Os centavos de um animal. kg: Decimal ou texto com vírgula ('402,5')."""
    if preco.tipo == CABECA:
        return preco.centavos
    # divide uma vez só, no fim: dividir antes arredonda duas vezes, e o celular (Sale.kt) faz a mesma conta
    total = _kg(kg) * preco.centavos
    if preco.tipo == ARROBA:
        total = total * preco.rendimento / (100 * KG_DA_ARROBA)
    return int(total.quantize(Decimal(1), ROUND_HALF_UP))


def arrobas(kg, rendimento):
    return _kg(kg) * rendimento / 100 / KG_DA_ARROBA


def reais(centavos):
    """132050 -> 'R$ 1.320,50'"""
    inteiro, resto = divmod(centavos, 100)
    return f"R$ {inteiro:,}".replace(",", ".") + f",{resto:02d}"


def descrever(preco):
    if preco is None:
        return "sem preço"
    fim = f", rendimento {_curto(preco.rendimento).replace('.', ',')}%" if preco.tipo == ARROBA else ""
    return f"{reais(preco.centavos)} {NOMES[preco.tipo]}{fim}"


def curto(preco):
    """'R$ 320,00 a arroba (50%)', para a tela."""
    fim = {ARROBA: "a arroba", KG: "o kg", CABECA: "por cabeça"}[preco.tipo]
    return f"{reais(preco.centavos)} {fim}" + (f" ({_curto(preco.rendimento).replace('.', ',')}%)" if preco.tipo == ARROBA else "")


def _kg(kg):
    return kg if isinstance(kg, Decimal) else Decimal(str(kg).replace(",", "."))


def _curto(d):
    texto = f"{d:f}"
    return texto.rstrip("0").rstrip(".") if "." in texto else texto
