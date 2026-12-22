"""Escolha do bastão quando a busca encontra mais de um aparelho possível."""

import tkinter as tk
from tkinter import ttk

from inventario.interface import tema


def abrir(app, lista):
    """lista: [(endereco, nome, rssi, provavel_bastao), ...]"""
    win = tk.Toplevel(app.root)
    win.title("Escolha o bastão")
    win.transient(app.root)
    ttk.Label(win, text="Qual destes aparelhos é o bastão leitor?", padding=(24, 18, 24, 10), style="Secao.TLabel").pack()
    lb = tk.Listbox(win, width=50, height=min(12, len(lista)), font=tema.fonte(14), relief="flat",
                    bg=tema.PAPEL)
    for _end, nome, rssi, provavel in lista:
        lb.insert("end", f"{'★ ' if provavel else ''}{nome}   (sinal {rssi})")
    lb.pack(padx=24)
    lb.selection_set(0)

    def ok(_=None):
        sel = lb.curselection()
        if sel:
            endereco, nome = lista[sel[0]][:2]
            win.destroy()
            app.conectar_bastao(endereco, nome)
    lb.bind("<Double-1>", ok)
    ttk.Button(win, text="Conectar", command=ok, style="Principal.TButton").pack(pady=18)
    app.ativar_janela(win)
