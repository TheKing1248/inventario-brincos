"""Aba "Monitor do bastão": as linhas de texto que o bastão envia e o estado da conexão."""

import time
import tkinter as tk
from tkinter import ttk


class AbaMonitor(ttk.Frame):
    titulo = "Monitor do bastão"

    def __init__(self, pai, app):
        super().__init__(pai, padding=8)
        ttk.Label(self, text="Tudo o que o bastão envia aparece aqui. "
                             "Para ver ainda mais detalhes, ligue o Modo debug (menu Opções).",
                  style="Discreto.TLabel").pack(anchor="w", pady=(0, 6))
        self.txt = tk.Text(self, height=10, font=("Menlo", 12), state="disabled")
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
