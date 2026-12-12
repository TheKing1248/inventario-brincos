"""Aba "Cadastro": todos os brincos, com busca, edição, exclusão, importação e exportação."""

import logging
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from inventario.identificacao import TIPOS, formatar
from inventario.interface import tema
from inventario.interface.util import data_br, pedir_arquivo_csv
from inventario.armazenamento.planilhas import exportar_csv, importar_cadastro

log = logging.getLogger("inventario.app")


class AbaCadastro(ttk.Frame):
    titulo = "Cadastro"

    def __init__(self, pai, app):
        super().__init__(pai, padding=8)
        self.app = app
        self._resumo = ("", "")

        # 1ª linha: filtros à esquerda, totais à direita
        filtros = ttk.Frame(self)
        filtros.pack(fill="x", pady=(0, 6))
        ttk.Label(filtros, text="Buscar:").pack(side="left")
        self.var_busca = tk.StringVar()
        self.var_busca.trace_add("write", lambda *_: self.atualizar())
        ttk.Entry(filtros, textvariable=self.var_busca, width=24).pack(side="left", padx=(4, 12))
        ttk.Label(filtros, text="Tipo:").pack(side="left")
        self.cb_tipo = ttk.Combobox(filtros, width=20, state="readonly", values=["Todos"] + list(TIPOS.values()))
        self.cb_tipo.set("Todos")
        self.cb_tipo.bind("<<ComboboxSelected>>", lambda e: self.atualizar())
        self.cb_tipo.pack(side="left", padx=4)
        self.lbl_total = ttk.Label(filtros, style="Discreto.TLabel")
        self.lbl_total.pack(side="right")

        # 2ª linha: o que fazer com os brincos (esquerda) e planilhas (direita)
        acoes = ttk.Frame(self)
        acoes.pack(fill="x", pady=(0, 6))
        ttk.Button(acoes, text="➕ Inserir brincos", command=app.cadastro_rapido).pack(side="left")
        self.bt_editar = ttk.Button(acoes, text="Editar", command=self.editar)
        self.bt_editar.pack(side="left", padx=(6, 0))
        self.bt_excluir = ttk.Button(acoes, text="Excluir", command=self.excluir)
        self.bt_excluir.pack(side="left", padx=(6, 0))
        ttk.Button(acoes, text="Selecionar todos", command=self.selecionar_todos).pack(side="left", padx=(18, 0))
        ttk.Button(acoes, text="Limpar seleção", command=lambda: self.tv.selection_set(())).pack(side="left", padx=(6, 0))
        ttk.Button(acoes, text="Exportar CSV", command=self.exportar).pack(side="right")
        ttk.Button(acoes, text="Importar CSV", command=self.importar).pack(side="right", padx=6)

        self.tv = tema.criar_tabela(self, ("Brinco", "Tipo", "Cor", "Nº visual", "Descrição", "Lote", "Local",
                                           "Situação", "Última leitura"),
                                    (150, 60, 75, 75, 170, 70, 90, 75, 125), selecao="extended")
        self.tv.bind("<Double-1>", lambda e: self.editar())
        self.tv.bind("<Return>", lambda e: self.editar())
        self.tv.bind("<<TreeviewSelect>>", lambda e: self._selecao_mudou())
        for tecla in ("<Delete>", "<BackSpace>"):
            self.tv.bind(tecla, lambda e: self.excluir())
        self._selecao_mudou()

    # ------------------------- conteúdo -------------------------
    def atualizar(self):
        tipo = next((k for k, v in TIPOS.items() if v == self.cb_tipo.get()), "")
        brincos = self.app.db.listar_brincos(self.var_busca.get(), tipo)
        tema.preencher(self.tv, [
            (b["tag"],
             (formatar(b["tag"]), "Visual" if b["tipo"] == "visual" else "Chip", b["cor"], b["numero_visual"],
              b["descricao"], b["lote"], b["local"], b["status"], data_br(b["ultima_leitura"])),
             () if b["status"] == "ativo" else ("aviso",))
            for b in brincos])
        self._resumo = (f"{len(brincos)} brinco(s) na lista", f"{self.app.db.em_estoque()} em estoque")
        self._selecao_mudou()

    # ------------------------- seleção -------------------------
    def selecionados(self):
        return list(self.tv.selection())

    def selecionar_todos(self):
        self.tv.selection_set(self.tv.get_children())
        self.tv.focus_set()

    def _selecao_mudou(self):
        n = len(self.tv.selection())
        partes = [self._resumo[0], f"{n} selecionado(s)" if n else "Shift ou Cmd+clique marcam vários",
                  self._resumo[1]]
        self.lbl_total.config(text="  ·  ".join(partes))
        self.bt_editar.state(["!disabled"] if n == 1 else ["disabled"])
        self.bt_excluir.state(["!disabled"] if n else ["disabled"])
        self.bt_excluir.config(text=f"Excluir {n} selecionados" if n > 1 else "Excluir")

    # ------------------------- ações -------------------------
    def editar(self):
        sel = self.selecionados()
        if len(sel) == 1:
            self.app.editar_brinco(sel[0])
        elif sel:
            messagebox.showinfo("Editar", "Para editar, deixe só um brinco selecionado.", parent=self)

    def excluir(self):
        tags = self.selecionados()
        if not tags:
            return
        if len(tags) == 1:
            pergunta = f"Excluir o brinco {formatar(tags[0])} do cadastro?"
        else:
            amostra = "\n".join(f"   {formatar(t)}" for t in tags[:8])
            resto = f"\n   … e mais {len(tags) - 8}" if len(tags) > 8 else ""
            pergunta = f"Excluir {len(tags)} brincos do cadastro?\n\n{amostra}{resto}"
        if messagebox.askyesno("Excluir do cadastro",
                               f"{pergunta}\n\nAs leituras antigas continuam guardadas.\n"
                               "Dica: para animal vendido ou morto, prefira mudar a Situação.",
                               parent=self, icon="warning"):
            excluidos = self.app.db.excluir_brincos(tags)
            log.info("%d brinco(s) excluído(s) do cadastro: %s", excluidos, tags)
            if excluidos < len(tags):
                messagebox.showinfo("Excluir do cadastro",
                                    f"{len(tags) - excluidos} brinco(s) não foram excluídos porque estão em "
                                    "animais do rebanho.", parent=self)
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
