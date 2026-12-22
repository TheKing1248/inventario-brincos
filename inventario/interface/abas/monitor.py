"""Página "Monitor do bastão": as linhas de texto que o bastão envia e o estado da conexão."""

import time
import tkinter as tk
from tkinter import ttk

from inventario.interface import tema
from inventario.interface.componentes import Cabecalho


class AbaMonitor(ttk.Frame):
    titulo = "Monitor do bastão"

    def __init__(self, pai, app):
        super().__init__(pai, padding=(tema.ESPACO, 20))
        Cabecalho(self, "Monitor do bastão", "O texto que o bastão envia, como ele chega. Serve para achar defeito.")
        self.txt = tk.Text(self, height=10, font=("Menlo", 12), state="disabled", bg=tema.PAPEL, relief="flat",
                           padx=12, pady=10)
        self.txt.pack(fill="both", expand=True)

    def escrever(self, texto):
        t = self.txt
        t.config(state="normal")
        t.insert("end", f"{time.strftime('%H:%M:%S')}  {texto}\n")
        if int(t.index("end-1c").split(".")[0]) > 2000:
            t.delete("1.0", "500.0")
        t.see("end")
        t.config(state="disabled")

    def atualizar(self):
        pass
