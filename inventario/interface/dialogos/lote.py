"""Janelinha "Vários em sequência": número inicial, número final e cor. Só para brincos visuais.

Teclado: digitar o inicial, Tab (ou Enter), digitar o final, Enter insere. Setas trocam a cor.
"""

import tkinter as tk
from tkinter import ttk

from inventario import identificacao as ID
from inventario.interface import tema
from inventario.interface.componentes import Resultado, SeletorDeCor, em_maiusculas, ligar_enter


class JanelaLote:
    """dono: a tela que insere. Precisa de app, cor e inserir_lote(inicial, final, cor)."""

    def __init__(self, dono):
        self.dono = dono
        self.aberta = True
        self.win = win = tk.Toplevel(dono)
        win.title("Vários em sequência")
        win.transient(dono.winfo_toplevel())
        win.resizable(False, False)
        frm = ttk.Frame(win, padding=24)
        frm.pack()
        self.var_inicial, self.var_final = tk.StringVar(), tk.StringVar()
        campos = []
        for coluna, (rotulo, var) in enumerate((("Do número", self.var_inicial), ("Até o número", self.var_final))):
            em_maiusculas(var)
            ttk.Label(frm, text=rotulo).grid(row=0, column=coluna, sticky="w", padx=(12 * coluna, 0))
            ent = ttk.Entry(frm, textvariable=var, font=tema.fonte(22, "bold"), width=12)
            ent.grid(row=1, column=coluna, sticky="we", padx=(12 * coluna, 0), pady=(2, 0))
            campos.append(ent)
        self.ent_inicial, self.ent_final = campos
        self.cores = SeletorDeCor(frm, dono.cor, self._previa)
        self.cores.grid(row=2, column=0, columnspan=2, sticky="w", pady=(16, 0))
        self.lbl_previa = Resultado(frm)
        self.lbl_previa.grid(row=3, column=0, columnspan=2, sticky="we", pady=(16, 0))
        bt = ttk.Frame(frm)
        bt.grid(row=4, column=0, columnspan=2, sticky="e", pady=(16, 0))
        ttk.Button(bt, text="Cancelar", command=self.fechar, takefocus=0).pack(side="left", padx=(0, 8))
        self.bt_inserir = ttk.Button(bt, text="Inserir", command=self.confirmar, takefocus=0, style="Principal.TButton")
        self.bt_inserir.pack(side="left")

        for var in (self.var_inicial, self.var_final):
            var.trace_add("write", lambda *_: self._previa())
        for ent in campos:
            self.cores.ligar_setas(ent)
        ligar_enter(self.ent_inicial, lambda e: self._enter_no_inicial())
        ligar_enter(self.ent_final, self.confirmar)
        win.bind("<Escape>", self.fechar)
        win.protocol("WM_DELETE_WINDOW", self.fechar)
        self._previa()
        dono.app.ativar_janela(win, self.ent_inicial)

    @property
    def cor(self):
        return self.cores.cor

    def _enter_no_inicial(self):
        self.ent_final.focus_set()
        return "break"

    def faixa(self):
        """Os números da faixa digitada, ou levanta ValueError com a explicação."""
        return ID.faixa_de_numeros(self.var_inicial.get(), self.var_final.get())

    def _previa(self):
        """Mostra, enquanto se digita, o que o Enter vai fazer."""
        try:
            numeros = self.faixa()
        except ValueError as erro:
            vazio = not (self.var_inicial.get().strip() and self.var_final.get().strip())
            self.lbl_previa.mostrar(tema.COR_NEUTRA if vazio else tema.COR_ERRO,
                                    "Exemplo: do 0001 até o 0100" if vazio else str(erro))
            self.bt_inserir.state(["disabled"])
            return
        self.lbl_previa.mostrar(tema.COR_NOVO, f"{len(numeros)} brinco(s): {self.cor} nº {numeros[0]} a {numeros[-1]}")
        self.bt_inserir.state(["!disabled"])

    def confirmar(self, _=None):
        try:
            self.dono.inserir_lote(self.var_inicial.get(), self.var_final.get(), self.cor)
        except ValueError as erro:
            self.lbl_previa.mostrar(tema.COR_ERRO, str(erro))
            self.dono.app.som("erro")
            return "break"
        self.fechar()
        return "break"

    def fechar(self, _=None):
        self.aberta = False
        self.win.destroy()
        self.dono.focar()
        return "break"
