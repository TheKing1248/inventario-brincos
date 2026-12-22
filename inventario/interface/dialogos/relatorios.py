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
    frm = ttk.Frame(win, padding=24)
    frm.pack()

    def rel_sessao():
        sid = app.sessao_id or app.aba_conferencia.sessao_id or (app.sessoes_do_uso or [None])[-1]
        if not sid:
            messagebox.showinfo("Sem sessão", "Nenhuma sessão aberta ou feita neste uso do programa. As antigas estão "
                                              "em Mais opções → Sessões anteriores.", parent=win)
            return
        gerar_sessao(app, sid, abrir_depois=True)

    def rel_geral():
        gerar_geral(app, app.db.verificar_integridade(), abrir_depois=True)

    ttk.Label(frm, text="Relatórios", style="Titulo.TLabel").pack(anchor="w")
    ttk.Label(frm, text="Abrem no navegador. De lá dá para imprimir ou salvar em PDF.",
              style="Discreto.TLabel").pack(anchor="w", pady=(2, 16))
    ttk.Button(frm, text="Situação geral: totais e todos os brincos", command=rel_geral,
               style="Principal.TButton").pack(fill="x")
    ttk.Button(frm, text="Última sessão", command=rel_sessao).pack(fill="x", pady=(8, 0))

    ttk.Label(frm, text="Automáticos", style="Secao.TLabel").pack(anchor="w", pady=(24, 4))
    variaveis = {}
    for chave, texto in (("relatorio_sessao_auto", "Relatório ao finalizar cada sessão"),
                         ("relatorio_geral_auto", "Relatório da situação geral ao fechar o programa"),
                         ("confirmar_relatorio", "Só emitir quando eu pedir (desmarcado: emite sozinho)"),
                         ("abrir_relatorio", "Abrir no navegador assim que for gerado")):
        variaveis[chave] = tk.BooleanVar(value=opcao(app, chave))

        def mudou(c=chave):
            app.config[c] = variaveis[c].get()
            app.config.salvar()
        ttk.Checkbutton(frm, text=texto, variable=variaveis[chave], command=mudou).pack(anchor="w", pady=2)

    def escolher():
        p = filedialog.askdirectory(title="Pasta dos relatórios", parent=win, initialdir=pasta(app))
        if p:
            app.config["pasta_relatorios"] = p
            app.config.salvar()
            lbl_pasta.config(text=pasta(app))

    def abrir_pasta():
        os.makedirs(pasta(app), exist_ok=True)
        abrir_no_finder(pasta(app), selecionar=False)

    ttk.Label(frm, text="Onde ficam", style="Secao.TLabel").pack(anchor="w", pady=(24, 4))
    lbl_pasta = ttk.Label(frm, text=pasta(app), style="Discreto.TLabel", wraplength=440)
    lbl_pasta.pack(anchor="w")
    linha = ttk.Frame(frm)
    linha.pack(fill="x", pady=(10, 0))
    ttk.Button(linha, text="Abrir pasta", command=abrir_pasta).pack(side="left")
    ttk.Button(linha, text="Mudar pasta…", command=escolher).pack(side="left", padx=8)
    ttk.Button(linha, text="Fechar", command=win.destroy).pack(side="right")
    win.bind("<Escape>", lambda e: win.destroy())
    app.ativar_janela(win)
