"""Funções pequenas usadas em vários pontos da interface."""

import logging
import os
import shutil
import subprocess
import sys
import webbrowser
from datetime import datetime

log = logging.getLogger("inventario.app")

# os sons que já vêm em cada sistema
SONS_MAC = {"ok": "Glass", "repetido": "Tink", "novo": "Hero", "erro": "Basso"}
SONS_WINDOWS = {"ok": "ding", "repetido": "notify", "novo": "chimes", "erro": "chord"}
SONS_LINUX = {"ok": "complete", "repetido": "message", "novo": "bell", "erro": "dialog-error"}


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


def mostrar_arquivo(caminho, selecionar=True):
    """Abre o gerenciador de arquivos no caminho (com o arquivo selecionado, se for o caso)."""
    log.info("Abrindo a pasta ou o arquivo: %s", caminho)
    if sys.platform == "darwin":
        subprocess.Popen(["open", "-R", caminho] if selecionar else ["open", caminho])
    elif sys.platform.startswith("win"):
        subprocess.Popen(f'explorer /select,"{caminho}"' if selecionar else ["explorer", caminho])
    else:
        subprocess.Popen(["xdg-open", os.path.dirname(caminho) if selecionar else caminho])


def abrir_no_navegador(endereco):
    webbrowser.open(endereco)


def tocar_som(tipo):
    """Toca sem esperar terminar. Sem o arquivo do som ou sem quem o toque, fica calado."""
    if sys.platform == "win32":
        import winsound
        caminho = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "Media", SONS_WINDOWS[tipo] + ".wav")
        if os.path.exists(caminho):
            winsound.PlaySound(caminho, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        return
    if sys.platform == "darwin":
        tocador, caminho = "afplay", f"/System/Library/Sounds/{SONS_MAC[tipo]}.aiff"
    else:
        tocador, caminho = "paplay", f"/usr/share/sounds/freedesktop/stereo/{SONS_LINUX[tipo]}.oga"
    if os.path.exists(caminho) and shutil.which(tocador):
        subprocess.Popen([tocador, caminho], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
