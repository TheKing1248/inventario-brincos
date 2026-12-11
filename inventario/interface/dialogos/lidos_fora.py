"""Fim da conferência: o que fazer com os brincos lidos que não constam no estoque."""

import logging
import tkinter as tk
from tkinter import messagebox, ttk

from inventario import estoque
from inventario.identificacao import formatar
from inventario.interface import tema

log = logging.getLogger("inventario.app")


def abrir(app, sessao_id, avisar=False):
    if not app.db.lidos_fora_do_estoque(sessao_id):
        if avisar:
            messagebox.showinfo("Tudo certo", "Todos os brincos lidos nesta conferência estão no estoque.")
        return
    win = tk.Toplevel(app.root)
    win.title("Brincos lidos que não constam no estoque")
    win.transient(app.root)
    win.geometry("860x520")
    frm = ttk.Frame(win, padding=14)
    frm.pack(fill="both", expand=True)
    lbl = ttk.Label(frm, font=("Helvetica", 14, "bold"))
    lbl.pack(anchor="w")
    ttk.Label(frm, text="Estes brincos foram lidos na conferência, mas não estão no estoque "
                        "(não cadastrados ou com situação vendido, morto, removido etc.).\n"
                        "Todos já vêm selecionados; Cmd+clique tira ou põe um da seleção. "
                        "Duplo clique abre o cadastro completo.").pack(anchor="w", pady=(2, 8))
    tv = tema.criar_tabela(frm, ("Brinco", "Situação atual", "Nº visual", "Descrição", "Lote", "Local"),
                           (170, 170, 80, 200, 90, 100), selecao="extended")
    resolvidos = set()   # já decididos nesta janela (ex.: cadastrados como perdido)

    def fechar(_=None):
        if win.winfo_exists():
            win.destroy()

    def carregar():
        tema.limpar(tv)
        linhas = [l for l in app.db.lidos_fora_do_estoque(sessao_id) if l["tag"] not in resolvidos]
        if not linhas:
            fechar()
            return
        for l in linhas:
            situacao = "Não cadastrado" if l["status"] is None else f"Consta como {l['status']}"
            tv.insert("", "end", iid=l["tag"], tags=("novo" if l["status"] is None else "aviso",),
                      values=(formatar(l["tag"]), situacao, l["numero_visual"] or "",
                              l["descricao"] or "", l["lote"] or "", l["local"] or ""))
        tv.selection_set(tv.get_children())
        lbl.config(text=f"{len(linhas)} brinco(s) lido(s) que não constam no estoque")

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
        app.aba_conferencia.conferir(sessao_id)
        if win.winfo_exists():
            carregar()

    def editar(_=None):
        sel = tv.selection()
        if sel:
            app.editar_brinco(sel[0], pai=win,
                              ao_salvar=lambda: (app.aba_conferencia.conferir(sessao_id), carregar()))

    tv.bind("<Double-1>", editar)
    lotes, locais = app.db.lotes_e_locais()
    op = ttk.Frame(frm)
    op.pack(fill="x", pady=(10, 4))
    ttk.Label(op, text="Usar lote:").pack(side="left")
    cb_lote = ttk.Combobox(op, width=14, values=lotes)
    cb_lote.pack(side="left", padx=4)
    ttk.Label(op, text="local:").pack(side="left")
    cb_local = ttk.Combobox(op, width=14, values=locais)
    cb_local.pack(side="left", padx=4)
    ttk.Label(op, text="(vazio = mantém o que já estiver no cadastro)").pack(side="left")

    bt = ttk.Frame(frm)
    bt.pack(fill="x", pady=(6, 0))
    ttk.Button(bt, text="➕ Adicionar selecionados ao estoque", command=lambda: aplicar("ativo")).pack(side="left")
    ttk.Button(bt, text="Só cadastrar, como perdido (fora do estoque)",
               command=lambda: aplicar("perdido")).pack(side="left", padx=6)
    ttk.Button(bt, text="Editar um a um…", command=editar).pack(side="left")
    ttk.Button(bt, text="Deixar como está", command=fechar).pack(side="right")
    win.bind("<Escape>", fechar)
    carregar()
    app.ativar_janela(win)
