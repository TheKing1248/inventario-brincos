"""Aba "Fazendas" e a janelinha para cadastrar ou alterar uma fazenda."""

import tkinter as tk
from tkinter import ttk

from inventario import rebanho as R
from inventario.interface import tema


class AbaFazendas(ttk.Frame):
    titulo = "Fazendas"

    def __init__(self, pai, app):
        super().__init__(pai, padding=8)
        self.app = app
        barra = ttk.Frame(self)
        barra.pack(fill="x", pady=(0, 6))
        ttk.Button(barra, text="➕ Nova fazenda", command=self.nova).pack(side="left")
        self.bt_editar = ttk.Button(barra, text="Editar", command=self.editar)
        self.bt_editar.pack(side="left", padx=6)
        ttk.Label(barra, text="Um animal muda de fazenda pela aba Transferir, e a mudança fica no histórico dele.",
                  style="Discreto.TLabel").pack(side="left", padx=10)
        self.tv = tema.criar_tabela(self, ("Fazenda", "Município", "Animais no rebanho", "Observação"),
                                    (260, 200, 140, 360))
        self.tv.bind("<Double-1>", lambda e: self.editar())

    def atualizar(self):
        tema.preencher(self.tv, [(str(f["id"]), (f["nome"], f["municipio"], f["animais"], f["observacao"]), ())
                                 for f in R.listar_fazendas(self.app.db)])

    def nova(self):
        editar_fazenda(self.app, ao_salvar=lambda _id: self.app.atualizar_tudo())

    def editar(self):
        sel = self.tv.selection()
        if sel:
            editar_fazenda(self.app, int(sel[0]), ao_salvar=lambda _id: self.app.atualizar_tudo())


def editar_fazenda(app, fazenda_id=None, ao_salvar=None):
    """Janela para criar (fazenda_id=None) ou alterar uma fazenda. ao_salvar recebe o id."""
    if app.dialogo_aberto:
        return None
    app.dialogo_aberto = True
    f = R.fazenda(app.db, fazenda_id) if fazenda_id else None
    win = tk.Toplevel(app.root)
    win.title("Fazenda" if f else "Nova fazenda")
    win.transient(app.root)
    win.resizable(False, False)
    frm = ttk.Frame(win, padding=16)
    frm.pack()
    campos = {}
    for i, (chave, rotulo) in enumerate((("nome", "Nome da fazenda"), ("municipio", "Município"),
                                         ("observacao", "Observação"))):
        ttk.Label(frm, text=rotulo).grid(row=i, column=0, sticky="w", pady=4, padx=(0, 10))
        campos[chave] = ttk.Entry(frm, width=36)
        campos[chave].grid(row=i, column=1, pady=4)
        if f:
            campos[chave].insert(0, f[chave] or "")
    lbl_erro = tk.Label(frm, text="", fg=tema.COR_ERRO, anchor="w")
    lbl_erro.grid(row=3, column=0, columnspan=2, sticky="we")

    def fechar(_=None):
        app.dialogo_aberto = False
        win.destroy()

    def salvar(_=None):
        try:
            novo_id = R.salvar_fazenda(app.db, campos["nome"].get(), campos["municipio"].get(),
                                       campos["observacao"].get(), fazenda_id)
        except R.ErroRebanho as e:
            lbl_erro.config(text=str(e))
            campos["nome"].focus_set()
            return
        fechar()
        if ao_salvar:
            ao_salvar(novo_id)

    botoes = ttk.Frame(frm)
    botoes.grid(row=4, column=0, columnspan=2, sticky="e", pady=(10, 0))
    ttk.Button(botoes, text="Cancelar", command=fechar).pack(side="right")
    ttk.Button(botoes, text="Salvar (Enter)", command=salvar).pack(side="right", padx=6)
    for tecla in ("<Return>", "<KP_Enter>"):
        win.bind(tecla, salvar)
    win.bind("<Escape>", fechar)
    win.protocol("WM_DELETE_WINDOW", fechar)
    win.salvar, win.campos, win.fechar = salvar, campos, fechar      # para os testes
    campos["nome"].focus_set()
    app.ativar_janela(win)
    return win


def nomes_e_ids(app):
    """({nome: id}, [nomes em ordem]) das fazendas, para as listas de escolha."""
    fazendas = R.listar_fazendas(app.db)
    return {f["nome"]: f["id"] for f in fazendas}, [f["nome"] for f in fazendas]
