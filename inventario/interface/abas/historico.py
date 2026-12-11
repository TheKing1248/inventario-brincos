"""Aba "Sessões anteriores": lista de sessões, com opção de reabrir."""

from tkinter import ttk

from inventario.interface import tema
from inventario.interface.util import data_br


class AbaHistorico(ttk.Frame):
    titulo = "Sessões anteriores"

    def __init__(self, pai, app):
        super().__init__(pai, padding=6)
        self.app = app
        barra = ttk.Frame(self)
        barra.pack(fill="x", pady=(0, 6))
        ttk.Label(barra, text="Selecione uma sessão e clique em Abrir para ver, conferir ou continuar.").pack(side="left")
        ttk.Button(barra, text="Abrir", command=self.abrir).pack(side="right")
        self.tv = tema.criar_tabela(self, ("Nº", "Tipo", "Nome", "Local", "Início", "Fim", "Brincos", "Leituras"),
                                    (50, 100, 230, 130, 125, 125, 70, 70))
        self.tv.bind("<Double-1>", lambda e: self.abrir())

    def atualizar(self):
        tema.limpar(self.tv)
        for s in self.app.db.listar_sessoes():
            tipo = tema.MODOS.get(s["modo"] or "conferencia", ("", "?"))[1]
            self.tv.insert("", "end", values=(s["id"], tipo, s["nome"], s["local"], data_br(s["inicio"]),
                                              data_br(s["fim"]) if s["fim"] else "(aberta)",
                                              s["animais"], s["leituras"]))

    def abrir(self):
        sel = self.tv.selection()
        if sel:
            self.app.reabrir_sessao(int(self.tv.item(sel[0], "values")[0]))
