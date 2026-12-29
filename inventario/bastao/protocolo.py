"""Protocolo do bastão: como interpretar o que ele envia.

O bastão testado aparece como "RFID_UART" (módulo MUYU MY-BT102), com o serviço BLE FFE0 e a
característica FFE1, que notifica uma linha de texto por leitura:

    UFDXB    901 025000195597*BBC5\\r
     ^tipo   ^país ^número do animal ^código de verificação

Chip que mede temperatura manda também o valor, antes do "*": "UFDXB    900 000000000000 35.0*CCCC".

O bastão também responde a pedidos binários (hora, bateria, versão), na mesma característica: ver
docs/DATA_E_HORA_DO_BASTAO.md. O que apaga as leituras guardadas (0x42) só pode sair depois da
confirmação do usuário. O que muda a configuração (0x23) não existe aqui de propósito.

O código de verificação é um CRC-16 da linha até o "*", inclusive. Ele denuncia a leitura que se
corrompeu no caminho entre o bastão e o computador (ver docs/PROTOCOLO_DO_BASTAO.md).

Para suportar outro bastão, normalmente basta ajustar este arquivo.
"""

import logging
import re

log = logging.getLogger("inventario.bastao")

UUID_SERVICO = "0000ffe0-0000-1000-8000-00805f9b34fb"
UUID_DADOS = "0000ffe1-0000-1000-8000-00805f9b34fb"
NOME_CONHECIDO = "RFID_UART"        # o único aparelho em que os pedidos foram conferidos
CONVERSOR_USB = (0x1A86, 0x7523)     # fabricante e produto do CH340 que vem no bastão (cabo USB)
VELOCIDADE_USB = 115200
NOMES_BASTAO = ("rfid", "uart", "eid", "fdx", "hdx", "reader", "stick", "allflex",
                "tru", "xrs", "gallagher", "agrident", "datamars")

# 15 dígitos: 3 do país/fabricante + 12 do animal, com ou sem separador.
_PADRAO_15 = re.compile(r"(?<!\d)(\d{3})[ \-_.:]?(\d{12})(?!\d)", re.ASCII)
# Alguns leitores mandam o país com 4 dígitos (0982 000123456789).
_PADRAO_16 = re.compile(r"(?<!\d)0(\d{3})[ \-_.:]?(\d{12})(?!\d)", re.ASCII)
_PADRAO_TIPO = re.compile(r"(FDX-?B|FDX-?A|HDX|EM4\d+)", re.I)
# Começo das linhas do bastão testado, que sempre manda o código: sem ele, a linha chegou cortada.
_PADRAO_COM_CODIGO = re.compile(r"U(FDX|HDX)")
_PADRAO_CODIGO = re.compile(r"[0-9A-Fa-f]{4}")
_PADRAO_TEMPERATURA = re.compile(r"\d{12} +(-?\d{1,2}\.\d+) *(?:\*|$)", re.ASCII)
_FIM_DE_LINHA = re.compile(r"[\r\n]+")


PEDIR_HORA, PEDIR_VERSAO, PEDIR_BATERIA = 0x20, 0x22, 0x25
CONTAR_GUARDADAS, APAGAR_GUARDADAS = 0x40, 0x42


def _conferencia(corpo):
    return -sum(corpo) & 0xFF


def montar_pedido(comando, dados=b""):
    corpo = bytes([0x0A, 0xFF, len(dados) + 2, comando]) + bytes(dados)
    return corpo + bytes([_conferencia(corpo)])


def pedido_da_hora(quando):
    """Acerta o relógio do bastão: ano com dois dígitos, mês, dia, hora, minuto e segundo."""
    return montar_pedido(PEDIR_HORA, [quando.year % 100, quando.month, quando.day,
                                      quando.hour, quando.minute, quando.second])


def dados_da_resposta(pacote):
    """Os dados de uma resposta do bastão (0B 00 tamanho dados conferência), ou None se não for uma.

    A resposta não diz a qual pedido pertence: quem pede espera uma de cada vez."""
    pacote = bytes(pacote)
    if len(pacote) < 5 or pacote[:2] != b"\x0b\x00" or pacote[2] != len(pacote) - 3:
        return None
    return pacote[3:-1] if pacote[-1] == _conferencia(pacote[:-1]) else None


LINHA_MAXIMA = 512      # caracteres; a do bastão tem cerca de 30


class MontadorDeLinhas:
    """Junta os pedaços que chegam do bastão, por Bluetooth ou por cabo, em linhas inteiras."""

    def __init__(self):
        self.resto = ""

    def receber(self, dados):
        """Devolve as linhas que se completaram com estes bytes. O que sobrar fica em `resto`."""
        *linhas, self.resto = _FIM_DE_LINHA.split(self.resto + bytes(dados).decode("latin-1"))
        if len(self.resto) > LINHA_MAXIMA:      # não é um bastão, ou ele parou de mandar fim de linha
            log.warning("Descartados %d bytes sem fim de linha", len(self.resto))
            self.resto = ""
        return [l.strip() for l in linhas if l.strip()]

    def descarregar(self):
        """A linha que ficou sem terminador (chamar depois de uma pausa sem receber nada)."""
        linha, self.resto = self.resto.strip(), ""
        return [linha] if linha else []


def calcular_codigo(texto):
    """CRC-16 que o bastão põe depois do "*" (polinômio 0x1021, valor inicial 0x1D0F).

    `texto` é a linha do começo até o "*", inclusive: "UFDXB    901 025000195597*" -> "BBC5"."""
    crc = 0x1D0F
    for byte in texto.encode("latin-1", errors="replace"):
        crc ^= byte << 8
        for _ in range(8):
            crc = (crc << 1 ^ 0x1021 if crc & 0x8000 else crc << 1) & 0xFFFF
    return f"{crc:04X}"


def problema_da_linha(texto):
    """Por que a linha não é confiável, ou None se ela pode ser usada.

    Linhas de outros bastões, que não mandam código nenhum, passam sem conferência."""
    antes, asterisco, codigo = texto.partition("*")
    if not asterisco:
        return "chegou sem o código de verificação" if _PADRAO_COM_CODIGO.match(texto) else None
    if not _PADRAO_CODIGO.fullmatch(codigo):
        return "o código de verificação chegou incompleto"
    esperado = calcular_codigo(antes + "*")
    if codigo.upper() != esperado:
        return f"o código de verificação não confere (recebido {codigo.upper()}, calculado {esperado})"
    return None


def eventos_da_linha(linha):
    """Os eventos que uma linha recebida do bastão gera para a interface:

        ("bruto", linha)                 sempre
        ("tag", tag15, tipo, linha)      leitura boa
        ("recusada", linha, motivo)      leitura corrompida: não pode ser gravada
    """
    eventos = [("bruto", linha)]
    if linha == "ERROR":        # pelo cabo, o bastão manda esta linha depois de cada leitura
        return eventos
    motivo = problema_da_linha(linha)
    tag = extrair_tag(linha)
    if motivo:
        log.warning("Leitura recusada, %s: %r", motivo, linha)
        eventos.append(("recusada", linha, motivo))
    elif tag:
        tipo = extrair_tipo(linha)
        log.debug("Linha %r -> brinco %s, chip %s", linha, tag, tipo or "?")
        eventos.append(("tag", tag, tipo, linha))
    else:
        log.warning("Linha recebida sem número de brinco reconhecível: %r", linha)
    return eventos


def extrair_tag(texto):
    """Devolve o número do brinco (15 dígitos, sem espaço) contido no texto, ou None."""
    texto = texto.split("*")[0]  # o código do fim da linha é conferido em problema_da_linha
    for padrao in (_PADRAO_15, _PADRAO_16):
        m = padrao.search(texto)
        if m:
            return m.group(1) + m.group(2)
    return None


def extrair_tipo(texto):
    m = _PADRAO_TIPO.search(texto)
    return m.group(1).upper().replace("-", "") if m else ""


def extrair_temperatura(texto):
    """A temperatura que veio na leitura, em °C, ou None."""
    m = _PADRAO_TEMPERATURA.search(texto)
    return float(m.group(1)) if m else None


def formatar_tag(tag):
    """982000123456789 -> '982 000123456789'"""
    return f"{tag[:3]} {tag[3:]}" if tag and len(tag) == 15 else (tag or "")


def parece_bastao(nome, servicos):
    nome = (nome or "").lower()
    return UUID_SERVICO in [s.lower() for s in servicos or []] or any(n in nome for n in NOMES_BASTAO)


def conecta_sozinho(nome):
    """Só o bastão conhecido dispensa a pergunta: "iPhone de Heidi" também parece um bastão ("eid")."""
    return (nome or "").strip() == NOME_CONHECIDO
