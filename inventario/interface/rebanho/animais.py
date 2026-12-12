"""Aba "Animais": a lista do rebanho, com busca, filtro por fazenda e acesso à ficha."""

import logging
import tkinter as tk
from tkinter import ttk

from inventario import identificacao as ID
from inventario import rebanho as R
from inventario.armazenamento.planilhas import exportar_csv
from inventario.interface import tema
from inventario.interface.rebanho import ficha
from inventario.interface.rebanho.fazendas import nomes_e_ids
from inventario.interface.rebanho.transferir import transferir_selecionados
from inventario.interface.util import pedir_arquivo_csv

log = logging.getLogger("inventario.app")

TODAS = "Todas as fazendas"
COLUNAS = ("Animal", "Chip", "Brinco numerado", "Marca de fogo", "Sexo", "Raça", "Categoria", "Fazenda",
           "Pasto", "Lote")
COLUNAS_DA_PLANILHA = COLUNAS + ("Nascimento", "Pelagem", "Origem", "Nome", "Situação", "Observação")


class AbaAnimais(ttk.Frame):
    titulo = "Animais"

    def __init__(self, pai, app):
        super().__init__(pai, padding=8)
        self.app = app
        self._ids_fazendas = {}
        filtros = ttk.Frame(self)
        filtros.pack(fill="x", pady=(0, 6))
        ttk.Label(filtros, text="Buscar:").pack(side="left")
        self.var_busca = tk.StringVar()
        self.var_busca.trace_add("write", lambda *_: self.atualizar())
        ttk.Entry(filtros, textvariable=self.var_busca, width=26).pack(side="left", padx=(4, 4))
        ttk.Label(filtros, text="chip, número, marca de fogo, raça, lote…", style="Discreto.TLabel").pack(side="left")
        self.cb_fazenda = ttk.Combobox(filtros, width=24, state="readonly", values=[TODAS])
        self.cb_fazenda.set(TODAS)
        self.cb_fazenda.pack(side="right")
        self.cb_fazenda.bind("<<ComboboxSelected>>", lambda e: self.atualizar())
        ttk.Label(filtros, text="Fazenda:").pack(side="right", padx=(0, 4))

        acoes = ttk.Frame(self)
        acoes.pack(fill="x", pady=(0, 6))
        self.bt_ficha = ttk.Button(acoes, text="Abrir ficha", command=self.abrir_ficha)
        self.bt_ficha.pack(side="left")
        self.bt_transferir = ttk.Button(acoes, text="Transferir selecionados…", command=self.transferir)
        self.bt_transferir.pack(side="left", padx=6)
        ttk.Button(acoes, text="Selecionar todos", command=lambda: self.tv.selection_set(self.tv.get_children())
                   ).pack(side="left", padx=(12, 0))
        ttk.Button(acoes, text="Exportar CSV", command=self.exportar).pack(side="right")
        self.lbl_total = ttk.Label(acoes, style="Discreto.TLabel")
        self.lbl_total.pack(side="right", padx=10)

        self.tv = tema.criar_tabela(self, COLUNAS, (50, 140, 125, 90, 55, 90, 85, 140, 95, 75),
                                    selecao="extended")
        self.tv.bind("<Double-1>", lambda e: self.abrir_ficha())
        self.tv.bind("<<TreeviewSelect>>", lambda e: self._selecao_mudou())
        self._selecao_mudou()

    def _linhas(self):
        fazenda_id = self._ids_fazendas.get(self.cb_fazenda.get())
        return R.buscar_animais(self.app.db, self.var_busca.get(), fazenda_id, situacao=None)

    @staticmethod
    def _valores(a):
        return (a["id"], ID.formatar(a["chip"]) if a["chip"] else "", ID.formatar(a["visual"]) if a["visual"] else "",
                a["marca_fogo"], R.SEXOS.get(a["sexo"], ""), a["raca"], a["categoria"], a["fazenda"] or "",
                a["pasto"], a["lote"])

    def atualizar(self):
        self._ids_fazendas, nomes = nomes_e_ids(self.app)
        self.cb_fazenda["values"] = [TODAS] + nomes
        if self.cb_fazenda.get() not in self._ids_fazendas:
            self.cb_fazenda.set(TODAS)
        animais = self._linhas()
        tema.preencher(self.tv, [(str(a["id"]), self._valores(a), () if a["situacao"] == "rebanho" else ("aviso",))
                                 for a in animais])
        no_rebanho, total = R.contar(self.app.db)
        self._resumo = f"{len(animais)} na lista  ·  {no_rebanho} no rebanho  ·  {total} cadastrado(s)"
        self._selecao_mudou()

    def _selecao_mudou(self):
        n = len(self.tv.selection())
        self.lbl_total.config(text=getattr(self, "_resumo", "") + (f"  ·  {n} selecionado(s)" if n else ""))
        self.bt_ficha.state(["!disabled"] if n == 1 else ["disabled"])
        self.bt_transferir.state(["!disabled"] if n else ["disabled"])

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
                         [self._valores(a) + (a["nascimento"], a["pelagem"], a["origem"], a["nome"], a["situacao"],
                                              a["observacao"]) for a in self._linhas()])
            log.info("Rebanho exportado: %s", caminho)
