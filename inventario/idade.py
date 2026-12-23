"""Nascimento e idade do animal.

O nascimento é guardado como texto, com a precisão que se tem: 15/03/2025, 03/2025 ou 2025. Quem só sabe
a idade digita "8 meses" ou "2 anos", e ela vira o mês de nascimento: a idade muda com o tempo, o mês não.
"""

import re
from datetime import date, timedelta

_IDADE = re.compile(r"^(?:(\d{1,2})\s*(?:anos?|a))?\s*(?:e\s*)?(?:(\d{1,3})\s*(?:m[eê]s(?:es)?|m))?$")
_DIAS = re.compile(r"^(\d{1,3})\s*(?:dias?|d)$")
AJUDA = "Escreva o nascimento (15/03/2025, 03/2025 ou 2025) ou a idade (8 meses, 2 anos)."


def _voltar_meses(dia, meses):
    total = dia.year * 12 + dia.month - 1 - meses
    return total // 12, total % 12 + 1


def ler(texto):
    """(data, precisão) de um nascimento gravado; precisão é 'dia', 'mes' ou 'ano'. None se não der para ler."""
    partes = [p for p in re.split(r"[/.\-]", (texto or "").strip())]
    if not 1 <= len(partes) <= 3 or not all(p.isdecimal() for p in partes) or len(partes[-1]) != 4:
        return None
    dia, mes, ano = ([1, 1] + [int(p) for p in partes])[-3:]
    try:
        return date(ano, mes, dia), ("ano", "mes", "dia")[len(partes) - 1]
    except ValueError:
        return None


def normalizar(texto, hoje=None):
    """O texto digitado (nascimento ou idade) como nascimento. ValueError, com a explicação, se não der."""
    hoje = hoje or date.today()
    texto = " ".join((texto or "").lower().split())
    if not texto:
        return ""
    lido = ler(texto)
    if lido is None:
        dias, idade = _DIAS.match(texto), _IDADE.match(texto)
        if dias:
            return f"{hoje - timedelta(days=int(dias[1])):%d/%m/%Y}"
        if not idade or not any(idade.groups()):
            raise ValueError(AJUDA)
        ano, mes = _voltar_meses(hoje, int(idade[1] or 0) * 12 + int(idade[2] or 0))
        return f"{mes:02d}/{ano}"
    data, precisao = lido
    if data > hoje:
        raise ValueError("O nascimento não pode ser no futuro.")
    if data.year < 1980:
        raise ValueError("Confira o ano do nascimento.")
    return {"dia": f"{data:%d/%m/%Y}", "mes": f"{data:%m/%Y}", "ano": str(data.year)}[precisao]


def meses(texto, hoje=None):
    """A idade em meses completos, ou None se o nascimento está vazio ou não dá para ler."""
    lido, hoje = ler(texto), hoje or date.today()
    if lido is None or lido[0] > hoje:
        return None
    data, precisao = lido
    if precisao == "ano":
        return (hoje.year - data.year) * 12
    return (hoje.year - data.year) * 12 + hoje.month - data.month - (precisao == "dia" and hoje.day < data.day)


def por_extenso(texto, hoje=None):
    """"8 meses", "2 anos e 3 meses"; "" se não der para saber."""
    total = meses(texto, hoje)
    if total is None:
        return ""
    if ler(texto)[1] == "ano":
        return f"cerca de {total // 12} {'ano' if total == 12 else 'anos'}" if total else "menos de 1 ano"
    anos, resto = divmod(total, 12)
    partes = [f"{anos} {'ano' if anos == 1 else 'anos'}"] if anos else []
    if resto:
        partes.append(f"{resto} {'mês' if resto == 1 else 'meses'}")
    return " e ".join(partes) or "menos de 1 mês"
