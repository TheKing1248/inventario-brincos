"""Funções pequenas usadas em vários pontos da interface."""

import logging
import os
import subprocess
import sys
import webbrowser
from datetime import datetime

log = logging.getLogger("inventario.app")

# sons do macOS (/System/Library/Sounds)
SONS = {"ok": "Glass", "repetido": "Tink", "novo": "Hero", "erro": "Basso"}


def data_br(data):
    """'2026-12-11 16:05:00' -> '11/12/2026 16:05'"""
    if not data:
        return ""
    try:
        return datetime.strptime(data, "%Y-%m-%d %H:%M:%S").strftime("%d/%m/%Y %H:%M")
    except ValueError:
        return data


def dia_br(data):
    """'2026-12-11' (com ou sem hora) -> '11/12/2026'"""
    return f"{data[8:10]}/{data[5:7]}/{data[:4]}" if data else ""


def abrir_no_finder(caminho, selecionar=True):
    """Abre o gerenciador de arquivos no caminho (com o arquivo selecionado, se for o caso)."""
    log.info("Abrindo no Finder: %s", caminho)
    if sys.platform == "darwin":
        subprocess.Popen(["open", "-R", caminho] if selecionar else ["open", caminho])
    elif sys.platform.startswith("win"):
        subprocess.Popen(["explorer", f"/select,{caminho}"] if selecionar else ["explorer", caminho])
    else:
        subprocess.Popen(["xdg-open", os.path.dirname(caminho) if selecionar else caminho])


def abrir_no_navegador(endereco):
    webbrowser.open(endereco)


def tocar_som(tipo):
    caminho = f"/System/Library/Sounds/{SONS[tipo]}.aiff"
    if sys.platform == "darwin" and os.path.exists(caminho):
        subprocess.Popen(["afplay", caminho], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
