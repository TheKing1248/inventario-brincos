"""Fim da conferência: o que fazer com os brincos lidos que não constam no estoque."""

import logging
import tkinter as tk
from tkinter import messagebox, ttk

from inventario import estoque
from inventario.identificacao import formatar
from inventario.interface import tema

log = logging.getLogger("inventario.app")


def pendentes(app, sessao_id):
    """Os lidos que não estão no estoque e pedem uma decisão. Brinco que está num animal do rebanho não
    entra: ele saiu do estoque do jeito certo, e aqui não daria para mudá-lo."""
    return [l for l in app.db.lidos_fora_do_estoque(sessao_id) if l["status"] != estoque.APLICADO_NO_ANIMAL]


def abrir(app, sessao_id, avisar=False):
    if not pendentes(app, sessao_id):
        if avisar:
            messagebox.showinfo("Tudo certo", "Nenhum brinco lido nesta conferência ficou por resolver.")
        return
    win = tk.Toplevel(app.root)
    win.title("Lidos fora do estoque")
    win.transient(app.root)
    win.geometry("900x560")
    frm = ttk.Frame(win, padding=24)
    frm.pack(fill="both", expand=True)
    lbl = ttk.Label(frm, font=tema.fonte(20, "bold"))
    lbl.pack(anchor="w")
    ttk.Label(frm, text="Todos já vêm selecionados. Cmd+clique tira ou põe um. O que fazer com eles?",
              style="Discreto.TLabel").pack(anchor="w", pady=(4, 12))
    resolvidos = set()   # já decididos nesta janela (ex.: cadastrados como perdido)

    def fechar(_=None):
        if app.dialogo_aberto:          # a ficha de um brinco está aberta por cima: feche-a antes
            win.bell()
            return
        if win.winfo_exists():
            win.destroy()

    def carregar():
        tema.limpar(tv)
        linhas = [l for l in pendentes(app, sessao_id) if l["tag"] not in resolvidos]
        if not linhas:
            fechar()
            return
        for l in linhas:
            situacao = "Não cadastrado" if l["status"] is None else f"Consta como {l['status']}"
            tv.insert("", "end", iid=l["tag"], tags=("novo" if l["status"] is None else "aviso",),
                      values=(formatar(l["tag"]), situacao, l["descricao"] or "",
                              l["lote"] or "", l["local"] or ""))
        tv.selection_set(tv.get_children())
        lbl.config(text=f"{len(linhas)} brinco(s) lido(s) que não estão no estoque")

    def aplicar(status):
        tags = list(tv.selection())
        if not tags:
            messagebox.showinfo("Nada selecionado", "Selecione ao menos um brinco.", parent=win)
            return
        if status != "ativo":   # os já cadastrados mantêm a situação que têm
            resolvidos.update(tags)
            tags = [t for t in tags if app.db.brinco(t) is None]
        estoque.definir_situacao(app.db, tags, status, cb_lote.get(), cb_local.get())
        app.atualizar_tudo()
        if win.winfo_exists():
            carregar()

    def editar(_=None):
        sel = tv.selection()
        if sel:
            app.editar_brinco(sel[0], pai=win,
                              ao_salvar=carregar)

    lotes, locais = app.db.lotes_e_locais()
    op = ttk.Frame(frm)
    op.pack(fill="x", side="bottom")
    ttk.Label(op, text="Lote").pack(side="left")
    cb_lote = ttk.Combobox(op, width=14, values=lotes)
    cb_lote.pack(side="left", padx=(6, 16))
    ttk.Label(op, text="Local").pack(side="left")
    cb_local = ttk.Combobox(op, width=14, values=locais)
    cb_local.pack(side="left", padx=(6, 10))
    ttk.Label(op, text="opcionais; vazio mantém o que já está no cadastro", style="Discreto.TLabel").pack(side="left")

    bt = ttk.Frame(frm)
    bt.pack(fill="x", side="bottom", pady=(12, 0), before=op)      # os botões nunca ficam cortados
    ttk.Button(bt, text="Pôr no estoque", style="Principal.TButton",
               command=lambda: aplicar("ativo")).pack(side="left")
    ttk.Button(bt, text="Marcar como perdidos",
               command=lambda: aplicar("perdido")).pack(side="left", padx=6)
    ttk.Button(bt, text="Editar um…", command=editar).pack(side="left")
    ttk.Button(bt, text="Deixar como está", command=fechar).pack(side="right")
    tv = tema.criar_tabela(frm, ("Brinco", "Situação atual", "Descrição", "Lote", "Local"),
                           (190, 180, 220, 100, 110), selecao="extended")
    tv.bind("<Double-1>", editar)
    win.bind("<Escape>", fechar)
    win.protocol("WM_DELETE_WINDOW", fechar)
    carregar()
    app.ativar_janela(win)
