"""Aba "Cadastro": todos os brincos, com busca, edição, importação e exportação."""

import logging
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from inventario.armazenamento.planilhas import exportar_csv, importar_cadastro
from inventario.identificacao import TIPOS, formatar
from inventario.interface import tema
from inventario.interface.util import data_br, pedir_arquivo_csv

log = logging.getLogger("inventario.app")


class AbaCadastro(ttk.Frame):
    titulo = "Cadastro"

    def __init__(self, pai, app):
        super().__init__(pai, padding=6)
        self.app = app
        barra = ttk.Frame(self)
        barra.pack(fill="x", pady=(0, 6))
        ttk.Label(barra, text="Buscar:").pack(side="left")
        self.var_busca = tk.StringVar()
        self.var_busca.trace_add("write", lambda *_: self.atualizar())
        ttk.Entry(barra, textvariable=self.var_busca, width=22).pack(side="left", padx=4)
        ttk.Label(barra, text="Tipo:").pack(side="left")
        self.cb_tipo = ttk.Combobox(barra, width=22, state="readonly", values=["Todos"] + list(TIPOS.values()))
        self.cb_tipo.set("Todos")
        self.cb_tipo.bind("<<ComboboxSelected>>", lambda e: self.atualizar())
        self.cb_tipo.pack(side="left", padx=4)
        for texto, comando in (("Exportar planilha", self.exportar),
                               ("Importar planilha (CSV)", self.importar),
                               ("Excluir", self.excluir),
                               ("Editar", lambda: app.editar_selecionado(self.tv)),
                               ("Novo", lambda: app.editar_brinco(None))):
            ttk.Button(barra, text=texto, command=comando).pack(side="right", padx=2)
        self.lbl_total = ttk.Label(self)
        self.lbl_total.pack(anchor="w")
        self.tv = tema.criar_tabela(self, ("Brinco", "Tipo", "Cor", "Nº visual", "Descrição", "Lote", "Local",
                                           "Situação", "Última leitura"),
                                    (160, 90, 70, 70, 200, 80, 100, 75, 120))
        self.tv.bind("<Double-1>", lambda e: app.editar_selecionado(self.tv))

    def atualizar(self):
        tema.limpar(self.tv)
        tipo = next((k for k, v in TIPOS.items() if v == self.cb_tipo.get()), "")
        brincos = self.app.db.listar_brincos(self.var_busca.get(), tipo)
        for b in brincos:
            self.tv.insert("", "end", iid=b["tag"], values=(
                formatar(b["tag"]), "Visual" if b["tipo"] == "visual" else "Chip", b["cor"],
                b["numero_visual"], b["descricao"],
                                              b["lote"], b["local"], b["status"], data_br(b["ultima_leitura"])),
                           tags=() if b["status"] == "ativo" else ("aviso",))
        self.lbl_total.config(text=f"{len(brincos)} brinco(s)  ·  "
                                   f"{self.app.db.em_estoque()} em estoque (situação ativo)")

    def excluir(self):
        sel = self.tv.selection()
        if not sel:
            return
        tag = sel[0]
        if messagebox.askyesno("Excluir brinco",
                               f"Excluir o brinco {formatar(tag)} do cadastro?\n"
                               "As leituras antigas continuam guardadas.\n"
                               "Dica: para animal vendido ou morto, prefira mudar a Situação."):
            self.app.db.excluir_brinco(tag)
            log.info("Brinco %s excluído do cadastro", tag)
            self.app.atualizar_tudo()

    def importar(self):
        caminho = filedialog.askopenfilename(title="Importar planilha (CSV)",
                                             filetypes=[("Planilha CSV", "*.csv *.txt"), ("Todos", "*")])
        if not caminho:
            return
        try:
            ok, ignorados = importar_cadastro(self.app.db, caminho)
        except Exception as e:
            log.exception("Falha ao importar %s", caminho)
            messagebox.showerror("Erro ao importar", str(e))
            return
        self.app.atualizar_tudo()
        messagebox.showinfo("Importação concluída",
                            f"{ok} brinco(s) importado(s) ou atualizado(s)."
                            + (f"\n{ignorados} linha(s) ignorada(s) por não ter um número de 15 dígitos."
                               if ignorados else ""))

    def exportar(self):
        caminho = pedir_arquivo_csv("cadastro de brincos")
        if caminho:
            linhas = [(b["tag"], b["tipo"], b["cor"], b["numero_visual"], b["descricao"], b["lote"], b["local"], b["status"],
                       b["observacao"], data_br(b["ultima_leitura"])) for b in self.app.db.listar_brincos()]
            exportar_csv(caminho, ["tag", "tipo", "cor", "numero_visual", "descricao", "lote", "local", "status",
                                   "observacao", "ultima_leitura"], linhas)
