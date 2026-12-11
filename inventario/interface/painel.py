"""Painel colorido com a última leitura, o contador da sessão e o total em estoque."""

import tkinter as tk

from inventario.interface import tema


class PainelLeitura(tk.Frame):
    cor_ok = tema.COR_OK

    def __init__(self, pai):
        super().__init__(pai, bg=tema.COR_NEUTRA, padx=16, pady=10)
        esq = tk.Frame(self, bg=tema.COR_NEUTRA)
        esq.pack(side="left", fill="x", expand=True)
        self.lbl_tag = tk.Label(esq, text="Aguardando leitura…", font=("Menlo", 40, "bold"),
                                fg="white", bg=tema.COR_NEUTRA, anchor="w")
        self.lbl_tag.pack(fill="x")
        self.lbl_info = tk.Label(esq, text="Aproxime o bastão de um brinco e aperte o botão de leitura.",
                                 font=("Helvetica", 16), fg="white", bg=tema.COR_NEUTRA, anchor="w")
        self.lbl_info.pack(fill="x")
        dir_ = tk.Frame(self, bg=tema.COR_NEUTRA)
        dir_.pack(side="right")
        self.lbl_contador = tk.Label(dir_, text="0", font=("Helvetica", 48, "bold"),
                                     fg="white", bg=tema.COR_NEUTRA)
        self.lbl_contador.pack()
        self.lbl_contador_txt = tk.Label(dir_, text="", font=("Helvetica", 13), fg="white", bg=tema.COR_NEUTRA)
        self.lbl_contador_txt.pack()
        self.lbl_estoque = tk.Label(dir_, text="", font=("Helvetica", 13, "bold"), fg="white", bg=tema.COR_NEUTRA)
        self.lbl_estoque.pack(pady=(6, 0))
        self._partes = [self, esq, dir_, self.lbl_tag, self.lbl_info, self.lbl_contador,
                        self.lbl_contador_txt, self.lbl_estoque]

    def mostrar(self, cor, titulo, info):
        for w in self._partes:
            w.config(bg=cor)
        self.lbl_tag.config(text=titulo)
        self.lbl_info.config(text=info)

    def aguardando(self, info):
        self.mostrar(tema.COR_NEUTRA, "Aguardando leitura…", info)

    def contador(self, n, palavra, total_lidos):
        self.lbl_contador.config(text=str(n))
        extra = f"  ({total_lidos} lidos)" if total_lidos != n else ""
        self.lbl_contador_txt.config(text=palavra + extra)

    def estoque(self, n):
        self.lbl_estoque.config(text=f"Em estoque: {n}")
