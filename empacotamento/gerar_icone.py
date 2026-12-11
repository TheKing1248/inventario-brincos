"""Desenha o ícone do aplicativo (um brinco amarelo sobre fundo azul) e gera empacotamento/icone.icns.

Não precisa de nenhuma biblioteca além do Python; usa sips e iconutil, que já vêm no macOS.
Rode de novo só se quiser mudar o desenho:  python empacotamento/gerar_icone.py
"""

import os
import shutil
import struct
import subprocess
import tempfile
import zlib

AQUI = os.path.dirname(os.path.abspath(__file__))
N = 512
AZUL, AMARELO, ESCURO, VAZIO = (31, 78, 140, 255), (247, 201, 46, 255), (40, 40, 40, 255), (0, 0, 0, 0)


def dentro_arredondado(x, y, x0, y0, x1, y1, raio):
    if not (x0 <= x <= x1 and y0 <= y <= y1):
        return False
    cx = min(max(x, x0 + raio), x1 - raio)
    cy = min(max(y, y0 + raio), y1 - raio)
    return (x - cx) ** 2 + (y - cy) ** 2 <= raio ** 2


def cor(x, y):
    if not dentro_arredondado(x, y, 26, 26, N - 26, N - 26, 96):
        return VAZIO
    if (x - 256) ** 2 + (y - 150) ** 2 <= 18 ** 2:                  # furo do brinco
        return AZUL
    for dx, dy, r in ((-58, 0, 13), (-20, 0, 13), (18, 0, 13), (56, 0, 13)):   # "número" gravado
        if (x - 256 - dx) ** 2 + (y - 330 - dy) ** 2 <= r ** 2:
            return ESCURO
    haste = dentro_arredondado(x, y, 216, 110, 296, 240, 34)
    corpo = dentro_arredondado(x, y, 146, 215, 366, 420, 44)
    return AMARELO if haste or corpo else AZUL


def png(caminho):
    linhas = b"".join(b"\x00" + b"".join(bytes(cor(x, y)) for x in range(N)) for y in range(N))

    def bloco(tipo, dados):
        return struct.pack(">I", len(dados)) + tipo + dados + struct.pack(">I", zlib.crc32(tipo + dados))
    with open(caminho, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + bloco(b"IHDR", struct.pack(">IIBBBBB", N, N, 8, 6, 0, 0, 0))
                + bloco(b"IDAT", zlib.compress(linhas, 9)) + bloco(b"IEND", b""))


def main():
    pasta = tempfile.mkdtemp()
    base = os.path.join(pasta, "base.png")
    png(base)
    conjunto = os.path.join(pasta, "icone.iconset")
    os.makedirs(conjunto)
    for lado in (16, 32, 128, 256, 512):
        for escala in (1, 2):
            nome = f"icon_{lado}x{lado}{'@2x' if escala == 2 else ''}.png"
            subprocess.run(["sips", "-z", str(lado * escala), str(lado * escala), base,
                            "--out", os.path.join(conjunto, nome)], check=True, capture_output=True)
    subprocess.run(["iconutil", "-c", "icns", conjunto, "-o", os.path.join(AQUI, "icone.icns")], check=True)
    shutil.copy(base, os.path.join(AQUI, "icone.png"))
    shutil.rmtree(pasta)
    print("ícone gerado em empacotamento/icone.icns")


if __name__ == "__main__":
    main()
