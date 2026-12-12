"""Janela "Relatórios": opções de geração automática e geração manual."""

import logging
import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from inventario import caminhos, relatorios
from inventario.interface.util import abrir_no_finder

log = logging.getLogger("inventario.app")

PADROES = {"relatorio_sessao_auto": True, "relatorio_geral_auto": True, "confirmar_relatorio": True,
           "abrir_relatorio": True}


def opcao(app, chave):
    return app.config.get(chave, PADROES[chave])


def pasta(app):
    return app.config.get("pasta_relatorios") or caminhos.PASTA_RELATORIOS_PADRAO


def gerar_sessao(app, sessao_id, verificacao=None, abrir_depois=None):
    html = relatorios.relatorio_sessao(app.db, sessao_id, verificacao)
    destino = relatorios.salvar(html, pasta(app), f"sessao_{sessao_id}")
    if opcao(app, "abrir_relatorio") if abrir_depois is None else abrir_depois:
        abrir_no_finder(destino, selecionar=False)
    return destino


def gerar_contagem(app, contagem_id, abrir_depois=None):
    html = relatorios.relatorio_contagem(app.db, contagem_id)
    destino = relatorios.salvar(html, pasta(app), f"contagem_{contagem_id}")
    if opcao(app, "abrir_relatorio") if abrir_depois is None else abrir_depois:
        abrir_no_finder(destino, selecionar=False)
    return destino


def gerar_geral(app, verificacao=None, selo=None, abrir_depois=None):
    html = relatorios.relatorio_geral(app.db, app.inicio_uso, app.sessoes_do_uso, verificacao, selo,
                                      app.config.get("ultimo_backup"))
    destino = relatorios.salvar(html, pasta(app), "situacao_geral")
    if opcao(app, "abrir_relatorio") if abrir_depois is None else abrir_depois:
        abrir_no_finder(destino, selecionar=False)
    return destino


def abrir(app):
    win = tk.Toplevel(app.root)
    win.title("Relatórios")
    win.transient(app.root)
    win.resizable(False, False)
    frm = ttk.Frame(win, padding=16)
    frm.pack()
    ttk.Label(frm, text="Relatórios em HTML: abrem no navegador e podem ser impressos ou salvos em PDF.",
              font=("Helvetica", 13, "bold")).pack(anchor="w")

    variaveis = {}
    for chave, texto in (("relatorio_sessao_auto", "Oferecer relatório ao finalizar cada sessão (o que foi feito)"),
                         ("relatorio_geral_auto", "Oferecer relatório ao fechar o programa (situação geral e todos os brincos)"),
                         ("confirmar_relatorio", "Perguntar antes de emitir (desmarcado: emite sem perguntar)"),
                         ("abrir_relatorio", "Abrir o relatório no navegador assim que for gerado")):
        variaveis[chave] = tk.BooleanVar(value=opcao(app, chave))

        def mudou(c=chave):
            app.config[c] = variaveis[c].get()
            app.config.salvar()
        ttk.Checkbutton(frm, text=texto, variable=variaveis[chave], command=mudou).pack(anchor="w", pady=2)

    ttk.Label(frm, text="Pasta dos relatórios:").pack(anchor="w", pady=(12, 0))
    ent = ttk.Entry(frm, width=80, font=("Menlo", 11))
    ent.pack(anchor="w", pady=4)

    def mostrar():
        ent.config(state="normal")
        ent.delete(0, "end")
        ent.insert(0, pasta(app))
        ent.config(state="readonly")

    def escolher():
        p = filedialog.askdirectory(title="Pasta dos relatórios", parent=win, initialdir=pasta(app))
        if p:
            app.config["pasta_relatorios"] = p
            app.config.salvar()
            mostrar()

    def abrir_pasta():
        os.makedirs(pasta(app), exist_ok=True)
        abrir_no_finder(pasta(app), selecionar=False)

    def rel_sessao():
        sid = app.sessao_id or app.aba_conferencia.sessao_id or (app.sessoes_do_uso or [None])[-1]
        if not sid:
            messagebox.showinfo("Sem sessão", "Nenhuma sessão aberta ou feita neste uso do programa.", parent=win)
            return
        gerar_sessao(app, sid, abrir_depois=True)

    def rel_geral():
        gerar_geral(app, app.db.verificar_integridade(), abrir_depois=True)

    linha = ttk.Frame(frm)
    linha.pack(fill="x")
    ttk.Button(linha, text="Escolher pasta…", command=escolher).pack(side="left")
    ttk.Button(linha, text="Abrir pasta", command=abrir_pasta).pack(side="left", padx=6)
    gerar = ttk.LabelFrame(frm, text=" Gerar agora ", padding=10)
    gerar.pack(fill="x", pady=(14, 0))
    ttk.Button(gerar, text="📄 Relatório da sessão atual / última", command=rel_sessao).pack(side="left")
    ttk.Button(gerar, text="📊 Relatório da situação geral", command=rel_geral).pack(side="left", padx=6)
    ttk.Button(frm, text="Fechar", command=win.destroy).pack(anchor="e", pady=(12, 0))
    win.bind("<Escape>", lambda e: win.destroy())
    mostrar()
    app.ativar_janela(win)
