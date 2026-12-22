"""Página "Animais": a lista do rebanho, com busca, filtro por fazenda e acesso à ficha."""

import logging
import tkinter as tk
from tkinter import ttk

from inventario import identificacao as ID
from inventario import rebanho as R
from inventario.armazenamento.planilhas import exportar_csv
from inventario.interface import tema
from inventario.interface.componentes import Acoes, Cabecalho
from inventario.interface.rebanho import ficha
from inventario.interface.rebanho.fazendas import nomes_e_ids
from inventario.interface.rebanho.transferir import transferir_selecionados
from inventario.interface.util import pedir_arquivo_csv

log = logging.getLogger("inventario.app")

TODAS = "Todas as fazendas"
COLUNAS = ("Nº", "Chip", "Brinco numerado", "Marca de fogo", "Categoria", "Fazenda", "Lote")
COLUNAS_DA_PLANILHA = ("Animal", "Chip", "Brinco numerado", "Marca de fogo", "Sexo", "Raça", "Categoria", "Fazenda",
                       "Pasto", "Lote", "Nascimento", "Pelagem", "Origem", "Nome", "Situação", "Observação")


class AbaAnimais(ttk.Frame):
    titulo = "Animais"

    def __init__(self, pai, app):
        super().__init__(pai, padding=(tema.ESPACO, 20))
        self.app = app
        self._ids_fazendas = {}
        cab = Cabecalho(self, "Animais", "Passe o bastão ou dê dois cliques num animal para abrir a ficha.")
        cab.acoes.botao("Exportar planilha", self.exportar)
        cab.acoes.botao("Fazendas", lambda: app.abrir("fazendas"))
        filtros = ttk.Frame(self)
        filtros.pack(fill="x", pady=(0, 12))
        self.var_busca = tk.StringVar()
        self.var_busca.trace_add("write", lambda *_: self.atualizar())
        ttk.Label(filtros, text="Buscar").pack(side="left", padx=(0, 8))
        self.ent_busca = ttk.Entry(filtros, textvariable=self.var_busca, width=26, font=tema.fonte(15))
        self.ent_busca.pack(side="left")
        self.ent_busca.bind("<Escape>", lambda e: self.var_busca.set(""))
        self.cb_fazenda = ttk.Combobox(filtros, width=26, state="readonly", values=[TODAS])
        self.cb_fazenda.set(TODAS)
        self.cb_fazenda.pack(side="left", padx=(16, 0))
        self.cb_fazenda.bind("<<ComboboxSelected>>", lambda e: self.atualizar())

        linha = ttk.Frame(self)
        linha.pack(fill="x", pady=(0, 6))
        self.lbl_total = ttk.Label(linha, style="Discreto.TLabel")
        self.lbl_total.pack(side="left", pady=6)
        self.acoes = Acoes(linha)               # só aparecem com animais selecionados
        self.acoes.pack(side="right")
        self.bt_ficha = self.acoes.botao("Abrir ficha", self.abrir_ficha, visivel=False)
        self.bt_transferir = self.acoes.botao("Transferir…", self.transferir, visivel=False)

        self.tv = tema.criar_tabela(self, COLUNAS, (50, 170, 140, 110, 100, 160, 90), selecao="extended")
        self.tv.bind("<Double-1>", lambda e: self.abrir_ficha())
        self.tv.bind("<<TreeviewSelect>>", lambda e: self._selecao_mudou())
        self._selecao_mudou()

    def _linhas(self):
        fazenda_id = self._ids_fazendas.get(self.cb_fazenda.get())
        return R.buscar_animais(self.app.db, self.var_busca.get(), fazenda_id, situacao=None)

    @staticmethod
    def _valores(a):
        return (a["id"], ID.formatar(a["chip"]) if a["chip"] else "", ID.formatar(a["visual"]) if a["visual"] else "",
                a["marca_fogo"], a["categoria"], a["fazenda"] or "", a["lote"])

    @staticmethod
    def _valores_da_planilha(a):
        return (a["id"], ID.formatar(a["chip"]) if a["chip"] else "", ID.formatar(a["visual"]) if a["visual"] else "",
                a["marca_fogo"], R.SEXOS.get(a["sexo"], ""), a["raca"], a["categoria"], a["fazenda"] or "", a["pasto"],
                a["lote"], a["nascimento"], a["pelagem"], a["origem"], a["nome"], a["situacao"], a["observacao"])

    def focar(self):
        self.ent_busca.focus_set()

    def atualizar(self):
        self._ids_fazendas, nomes = nomes_e_ids(self.app)
        self.cb_fazenda["values"] = [TODAS] + nomes
        if self.cb_fazenda.get() not in self._ids_fazendas:
            self.cb_fazenda.set(TODAS)
        animais = self._linhas()
        tema.preencher(self.tv, [(str(a["id"]), self._valores(a), () if a["situacao"] == "rebanho" else ("apagado",))
                                 for a in animais])
        no_rebanho, total = R.contar(self.app.db)
        self._resumo = (f"{no_rebanho} animais no rebanho" if len(animais) == total
                        else f"{len(animais)} na lista  ·  {no_rebanho} no rebanho")
        self._selecao_mudou()

    def _selecao_mudou(self):
        n = len(self.tv.selection())
        self.lbl_total.config(text=getattr(self, "_resumo", "") + (f"  ·  {n} selecionado(s)" if n else ""))
        self.acoes.mostrar(self.bt_ficha, n == 1)
        self.acoes.mostrar(self.bt_transferir, n > 0)

    def selecionados(self):
        return [int(i) for i in self.tv.selection()]

    def abrir_ficha(self):
        sel = self.selecionados()
        if len(sel) == 1:
            ficha.abrir(self.app, sel[0])

    def transferir(self):
        transferir_selecionados(self.app, self.selecionados(), ao_terminar=lambda n: self.app.atualizar_tudo())

    def exportar(self):
        caminho = pedir_arquivo_csv("Rebanho")
        if caminho:
            exportar_csv(caminho, [c.lower() for c in COLUNAS_DA_PLANILHA],
                         [self._valores_da_planilha(a) for a in self._linhas()])
            log.info("Rebanho exportado: %s", caminho)
