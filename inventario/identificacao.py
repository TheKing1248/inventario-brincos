"""Identificação dos brincos: os dois tipos e a chave única de cada um.

    eletronico  brinco com chip RFID; identificado pelo número de 15 dígitos lido pelo bastão
    visual      brinco sem chip, com número gravado a laser; identificado pelo número + cor

No banco, todo brinco tem uma chave única (coluna "tag"):
    eletrônico: os 15 dígitos            ex.: 901025000195597
    visual:     V-<COR>-<NÚMERO>         ex.: V-AMARELO-0123
Assim leituras, sessões e conferência funcionam igual para os dois tipos.
"""

import re

from inventario.bastao.protocolo import extrair_tag, formatar_tag

ELETRONICO = "eletronico"
VISUAL = "visual"
TIPOS = {ELETRONICO: "Eletrônico (chip)", VISUAL: "Visual (laser, sem chip)"}

# Cores primárias primeiro, depois as outras cores comuns de brinco
CORES_BRINCO = ("Amarelo", "Azul", "Vermelho", "Verde", "Laranja", "Branco", "Preto", "Rosa", "Roxo")

_NUMERO_VISUAL = re.compile(r"^[0-9A-Z]{1,20}$")
_CHAVE_VISUAL = re.compile(r"^V-([A-Z]+)-([0-9A-Z]{1,20})$")


def normalizar_numero(numero):
    """' 01 23 ' -> '0123' (maiúsculas, sem espaços, pontos ou traços)."""
    return re.sub(r"[\s.\-_/]", "", numero or "").upper()


def chave_visual(cor, numero):
    """Chave de um brinco visual, ou None se a cor ou o número forem inválidos."""
    numero = normalizar_numero(numero)
    cor_ok = next((c for c in CORES_BRINCO if c.lower() == (cor or "").strip().lower()), None)
    if not cor_ok or not _NUMERO_VISUAL.match(numero):
        return None
    return f"V-{cor_ok.upper()}-{numero}"


LIMITE_DO_LOTE = 5000        # brincos numa faixa só; acima disso é mais provável um erro de digitação


_PREFIXO_E_NUMERO = re.compile(r"^([0-9A-Z]*?)(\d+)$")


def faixa_de_numeros(inicial, final):
    """Os números de uma faixa, do inicial ao final.

        '7', '12'       -> 7, 8, …, 12
        '0098', '0102'  -> 0098, 0099, 0100, 0101, 0102     (zeros à esquerda mantidos)
        'R08', 'R50'    -> R08, R09, …, R50                 (letras na frente mantidas)
        'r08', '50'     -> R08, …, R50                      (no final, as letras podem ser omitidas)

    O que varia é a parte numérica do fim; o que vem antes dela (as letras) tem de ser igual nos dois.
    Levanta ValueError, com a explicação para o usuário, se a faixa não fizer sentido."""
    inicial, final = normalizar_numero(inicial), normalizar_numero(final)
    if not inicial or not final:
        raise ValueError("Informe o número inicial e o número final.")
    m_ini, m_fim = _PREFIXO_E_NUMERO.match(inicial), _PREFIXO_E_NUMERO.match(final)
    if not m_ini or not m_fim:
        raise ValueError("Use só letras e algarismos, terminando em algarismos (ex.: 0150 ou R08).")
    prefixo, digitos = m_ini.groups()
    prefixo_final, digitos_final = m_fim.groups()
    if prefixo_final and prefixo_final != prefixo:
        raise ValueError(f"O inicial começa com “{prefixo or 'número'}” e o final com “{prefixo_final}”: "
                         "as letras têm de ser as mesmas.")
    primeiro, ultimo = int(digitos), int(digitos_final)
    if ultimo < primeiro:
        raise ValueError("O número final é menor que o inicial.")
    if ultimo - primeiro + 1 > LIMITE_DO_LOTE:
        raise ValueError(f"São {ultimo - primeiro + 1} brincos; o máximo por lote é {LIMITE_DO_LOTE}.")
    largura = len(digitos) if digitos.startswith("0") else 0
    if len(prefixo) + max(largura, len(digitos_final)) > 20:
        raise ValueError("O número final é comprido demais (até 20 letras e algarismos).")
    return [prefixo + str(n).zfill(largura) for n in range(primeiro, ultimo + 1)]


def e_visual(chave):
    return bool(chave) and chave.startswith("V-")


def decompor_visual(chave):
    """'V-AMARELO-0123' -> ('Amarelo', '0123'), ou None."""
    m = _CHAVE_VISUAL.match(chave or "")
    if not m:
        return None
    cor = next((c for c in CORES_BRINCO if c.upper() == m.group(1)), m.group(1).capitalize())
    return cor, m.group(2)


def tipo_da_chave(chave):
    return VISUAL if e_visual(chave) else ELETRONICO


def chave_valida(chave):
    """Chip: exatamente 15 dígitos. Visual: V-COR-NÚMERO com uma cor da lista."""
    m = _CHAVE_VISUAL.match(chave or "")
    if m:
        return any(c.upper() == m.group(1) for c in CORES_BRINCO)
    return bool(chave) and extrair_tag(chave) == chave


def formatar(chave):
    """Texto para mostrar: '901 025000195597' ou 'Amarelo nº 0123'."""
    if e_visual(chave):
        partes = decompor_visual(chave)
        return f"{partes[0]} nº {partes[1]}" if partes else chave
    return formatar_tag(chave)


def campos_do_tipo(chave):
    """Campos que devem ser gravados no cadastro para esta chave (tipo, cor, número visual)."""
    partes = decompor_visual(chave)
    if partes:
        return {"tipo": VISUAL, "cor": partes[0], "numero_visual": partes[1]}
    return {"tipo": ELETRONICO}
