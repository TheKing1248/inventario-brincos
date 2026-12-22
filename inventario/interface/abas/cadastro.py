"""Página "Brincos": todos os brincos, com busca, edição, exclusão, importação e exportação."""

import logging
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from inventario.identificacao import formatar
from inventario.interface import tema
from inventario.interface.componentes import Acoes, Cabecalho, Segmentos
from inventario.interface.util import data_br, pedir_arquivo_csv
from inventario.armazenamento.planilhas import exportar_csv, importar_cadastro

log = logging.getLogger("inventario.app")


SITUACOES = {"ativo": "Em estoque", "aplicado": "Num animal", "removido": "Removido", "vendido": "Vendido",
             "morto": "Morto", "perdido": "Perdido"}


class AbaCadastro(ttk.Frame):
    titulo = "Brincos"

    def __init__(self, pai, app):
        super().__init__(pai, padding=(tema.ESPACO, 20))
        self.app = app
        self._resumo = ""

        cab = Cabecalho(self, "Brincos", "Busque pelo número, ou passe o bastão para ver o brinco. Aqui a leitura não "
                                         "muda o estoque.")
        mais = ttk.Menubutton(cab.acoes, text="Planilha", takefocus=0)
        menu = tk.Menu(mais, tearoff=False)
        menu.add_command(label="Exportar todos (CSV, abre no Excel)…", command=self.exportar)
        menu.add_command(label="Importar de uma planilha CSV…", command=self.importar)
        mais["menu"] = menu
        cab.acoes.juntar(mais)
        cab.acoes.botao("Adicionar brincos", lambda: app.abrir("entrada"), "Principal.TButton")

        filtros = ttk.Frame(self)
        filtros.pack(fill="x", pady=(0, 12))
        self.var_busca = tk.StringVar()
        self.var_busca.trace_add("write", lambda *_: self.atualizar())
        ttk.Label(filtros, text="Buscar").pack(side="left", padx=(0, 8))
        self.ent_busca = ttk.Entry(filtros, textvariable=self.var_busca, width=24, font=tema.fonte(15))
        self.ent_busca.pack(side="left", padx=(0, 16))
        self.ent_busca.bind("<Escape>", lambda e: self.var_busca.set(""))
        self.situacao = Segmentos(filtros, (("todos", "Todos"), ("ativo", "Em estoque"), ("aplicado", "Em animais"),
                                            ("fora", "Fora")), ao_mudar=self.atualizar)
        self.situacao.pack(side="left")

        linha = ttk.Frame(self)
        linha.pack(fill="x", pady=(0, 6))
        self.lbl_total = ttk.Label(linha, style="Discreto.TLabel")
        self.lbl_total.pack(side="left", pady=6)
        self.acoes = Acoes(linha)               # só aparecem com brincos selecionados
        self.acoes.pack(side="right")
        self.bt_editar = self.acoes.botao("Editar", self.editar, visivel=False)
        self.bt_excluir = self.acoes.botao("Excluir", self.excluir, visivel=False)

        self.tv = tema.criar_tabela(self, ("Brinco", "Situação", "Lote", "Local", "Descrição", "Última leitura"),
                                    (200, 110, 110, 120, 200, 140), selecao="extended")
        self.tv.bind("<Double-1>", lambda e: self.editar())
        self.tv.bind("<Return>", lambda e: self.editar())
        self.tv.bind("<<TreeviewSelect>>", lambda e: self._selecao_mudou())
        for tecla in ("<Delete>", "<BackSpace>"):
            self.tv.bind(tecla, lambda e: self.excluir())
        self._selecao_mudou()

    # ------------------------- conteúdo -------------------------
    def focar(self):
        self.ent_busca.focus_set()

    def atualizar(self):
        filtro = self.situacao.get()
        brincos = [b for b in self.app.db.listar_brincos(self.var_busca.get())
                   if filtro in ("todos", b["status"]) or (filtro == "fora" and b["status"] not in ("ativo", "aplicado"))]
        tema.preencher(self.tv, [
            (b["tag"], (formatar(b["tag"]), SITUACOES.get(b["status"], b["status"]), b["lote"], b["local"],
                        self._descricao(b), data_br(b["ultima_leitura"])),
             () if b["status"] == "ativo" else ("apagado",))
            for b in brincos])
        self._resumo = f"{len(brincos)} brinco(s)  ·  {self.app.db.em_estoque()} em estoque"
        self._selecao_mudou()

    @staticmethod
    def _descricao(b):
        """Num brinco com chip, o número gravado (se houver) aparece junto da descrição."""
        numero = f"nº {b['numero_visual']}" if b["tipo"] != "visual" and b["numero_visual"] else ""
        return "  ·  ".join(p for p in (numero, b["descricao"]) if p)

    def consultar(self, tag):
        """Mostra só esse brinco na lista. Devolve se ele está cadastrado."""
        self.situacao.set("todos")
        self.var_busca.set(tag)
        if self.tv.exists(tag):
            self.tv.selection_set(tag)
            return True
        self.lbl_total.config(text=f"O chip {formatar(tag)} não está cadastrado.")
        return False

    # ------------------------- seleção -------------------------
    def selecionados(self):
        return list(self.tv.selection())

    def selecionar_todos(self):
        self.tv.selection_set(self.tv.get_children())
        self.tv.focus_set()

    def _selecao_mudou(self):
        n = len(self.tv.selection())
        self.lbl_total.config(text=self._resumo + (f"  ·  {n} selecionado(s)" if n else ""))
        self.bt_excluir.config(text=f"Excluir {n} selecionados" if n > 1 else "Excluir")
        self.acoes.mostrar(self.bt_editar, n == 1)
        self.acoes.mostrar(self.bt_excluir, n > 0)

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
