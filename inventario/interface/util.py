"""Funções pequenas usadas em vários pontos da interface."""

import logging
import os
import subprocess
import sys
from datetime import datetime
from tkinter import filedialog

from inventario.interface.tema import SONS

log = logging.getLogger("inventario.app")


def data_br(data):
    """'2026-12-11 16:05:00' -> '11/12/2026 16:05'"""
    if not data:
        return ""
    try:
        return datetime.strptime(data, "%Y-%m-%d %H:%M:%S").strftime("%d/%m/%Y %H:%M")
    except ValueError:
        return data


def abrir_no_finder(caminho, selecionar=True):
    """Abre o gerenciador de arquivos no caminho (com o arquivo selecionado, se for o caso)."""
    log.info("Abrindo no Finder: %s", caminho)
    if sys.platform == "darwin":
        subprocess.Popen(["open", "-R", caminho] if selecionar else ["open", caminho])
    elif sys.platform.startswith("win"):
        subprocess.Popen(["explorer", f"/select,{caminho}"] if selecionar else ["explorer", caminho])
    else:
        subprocess.Popen(["xdg-open", os.path.dirname(caminho) if selecionar else caminho])


def tocar_som(root, tipo):
    caminho = f"/System/Library/Sounds/{SONS[tipo]}.aiff"
    if sys.platform == "darwin" and os.path.exists(caminho):
        subprocess.Popen(["afplay", caminho], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        root.bell()


def pedir_arquivo_csv(nome):
    """Pergunta onde salvar uma planilha. Devolve o caminho ou ''."""
    return filedialog.asksaveasfilename(title="Salvar planilha", defaultextension=".csv",
                                        initialfile=f"{nome} {datetime.now():%Y-%m-%d %H%M}.csv",
                                        filetypes=[("Planilha CSV (abre no Excel)", "*.csv")])
