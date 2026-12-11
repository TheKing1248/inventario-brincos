"""Protocolo do bastão: como interpretar o que ele envia.

O bastão testado aparece como "RFID_UART" (módulo MUYU MY-BT102), com o serviço BLE FFE0 e a
característica FFE1, que notifica uma linha de texto por leitura:

    UFDXB    901 025000195597*BBC5\\r
     ^tipo   ^país ^número do animal ^código de verificação

Para suportar outro bastão, normalmente basta ajustar este arquivo.
"""

import re

UUID_SERVICO = "0000ffe0-0000-1000-8000-00805f9b34fb"
UUID_DADOS = "0000ffe1-0000-1000-8000-00805f9b34fb"
NOMES_BASTAO = ("rfid", "uart", "eid", "fdx", "hdx", "reader", "stick", "allflex",
                "tru", "xrs", "gallagher", "agrident", "datamars")

# 15 dígitos: 3 do país/fabricante + 12 do animal, com ou sem separador.
_PADRAO_15 = re.compile(r"(?<!\d)(\d{3})[ \-_.:]?(\d{12})(?!\d)")
# Alguns leitores mandam o país com 4 dígitos (0982 000123456789).
_PADRAO_16 = re.compile(r"(?<!\d)0(\d{3})[ \-_.:]?(\d{12})(?!\d)")
_PADRAO_TIPO = re.compile(r"(FDX-?B|FDX-?A|HDX|EM4\d+)", re.I)


def extrair_tag(texto):
    """Devolve o número do brinco (15 dígitos, sem espaço) contido no texto, ou None."""
    texto = texto.split("*")[0]  # descarta o código de verificação do fim da linha
    for padrao in (_PADRAO_15, _PADRAO_16):
        m = padrao.search(texto)
        if m:
            return m.group(1) + m.group(2)
    return None


def extrair_tipo(texto):
    m = _PADRAO_TIPO.search(texto)
    return m.group(1).upper().replace("-", "") if m else ""


def formatar_tag(tag):
    """982000123456789 -> '982 000123456789'"""
    return f"{tag[:3]} {tag[3:]}" if tag and len(tag) == 15 else (tag or "")


def parece_bastao(nome, servicos):
    nome = (nome or "").lower()
    return UUID_SERVICO in [s.lower() for s in servicos or []] or any(n in nome for n in NOMES_BASTAO)
