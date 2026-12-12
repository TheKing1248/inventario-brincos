"""Faixa de resumo da tela principal: última leitura ou aviso, contador da sessão e total em estoque.

As leituras, uma a uma, aparecem na janela "Digitar brincos"; aqui fica só o resumo, em uma linha.
"""

import tkinter as tk

from inventario.interface import tema


class PainelLeitura(tk.Frame):
    cor_ok = tema.COR_OK

    def __init__(self, pai):
        super().__init__(pai, bg=tema.COR_NEUTRA, padx=12, pady=6)
        self.lbl_estoque = tk.Label(self, text="", font=("Helvetica", 13, "bold"), fg="white", bg=tema.COR_NEUTRA)
        self.lbl_estoque.pack(side="right")
        self.lbl_contador_txt = tk.Label(self, text="", font=("Helvetica", 13), fg="white", bg=tema.COR_NEUTRA)
        self.lbl_contador_txt.pack(side="right", padx=(4, 18))
        self.lbl_contador = tk.Label(self, text="0", font=("Helvetica", 15, "bold"), fg="white", bg=tema.COR_NEUTRA)
        self.lbl_contador.pack(side="right")
        self.lbl_tag = tk.Label(self, text="Aguardando leitura…", font=("Menlo", 15, "bold"),
                                fg="white", bg=tema.COR_NEUTRA, anchor="w")
        self.lbl_tag.pack(side="left")
        self.lbl_info = tk.Label(self, text="", font=("Helvetica", 13), fg="white", bg=tema.COR_NEUTRA, anchor="w")
        self.lbl_info.pack(side="left", fill="x", expand=True, padx=(12, 12))
        self._partes = [self, self.lbl_tag, self.lbl_info, self.lbl_contador, self.lbl_contador_txt,
                        self.lbl_estoque]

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
