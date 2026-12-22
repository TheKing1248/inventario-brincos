"""Página "Sessões anteriores": ver o resultado, o relatório, ou continuar uma sessão antiga."""

from tkinter import messagebox, ttk

from inventario.interface import tema
from inventario.interface.componentes import Cabecalho
from inventario.interface.dialogos import relatorios
from inventario.interface.util import data_br


class AbaHistorico(ttk.Frame):
    titulo = "Sessões anteriores"

    def __init__(self, pai, app):
        super().__init__(pai, padding=(tema.ESPACO, 20))
        self.app = app
        cab = Cabecalho(self, "Sessões anteriores", "Cada entrada, saída ou conferência que você já fez.")
        self.acoes = cab.acoes                  # só aparecem com uma sessão selecionada
        self.bt_continuar = self.acoes.botao("Continuar esta sessão", self.continuar, visivel=False)
        self.bt_relatorio = self.acoes.botao("Ver relatório", self.relatorio, visivel=False)
        self.bt_resultado = self.acoes.botao("Ver o que faltou", self.resultado, visivel=False)
        self.tv = tema.criar_tabela(self, ("Data", "Tipo", "Nome", "Brincos", "Situação"), (150, 120, 300, 90, 120))
        self.tv.bind("<<TreeviewSelect>>", lambda e: self._selecao_mudou())
        self.tv.bind("<Double-1>", lambda e: self.ver())

    def atualizar(self):
        self._modos = {}
        linhas = []
        for s in self.app.db.listar_sessoes():
            modo = s["modo"] or "conferencia"
            self._modos[s["id"]] = modo
            nome = s["nome"] + (f"  ·  {s['local']}" if s["local"] else "")
            linhas.append((str(s["id"]), (data_br(s["inicio"]), tema.MODOS.get(modo, ("", "?"))[1], nome, s["animais"],
                                          "Finalizada" if s["fim"] else "Em andamento"), ()))
        tema.preencher(self.tv, linhas)
        self._selecao_mudou()

    def _selecionada(self):
        sel = self.tv.selection()
        return int(sel[0]) if sel else None

    def _selecao_mudou(self):
        sid = self._selecionada()
        self.acoes.mostrar(self.bt_continuar, sid is not None)
        self.acoes.mostrar(self.bt_relatorio, sid is not None)
        self.acoes.mostrar(self.bt_resultado, sid is not None and self._modos[sid] == "conferencia")

    def ver(self):
        """Duplo clique: só mostra. Nunca reabre a sessão."""
        sid = self._selecionada()
        if sid is not None:
            return self.resultado() if self._modos[sid] == "conferencia" else self.relatorio()
        return None

    def relatorio(self):
        relatorios.gerar_sessao(self.app, self._selecionada(), abrir_depois=True)

    def resultado(self):
        self.app.aba_conferencia.mostrar_sessao(self._selecionada())
        self.app.abrir("resultado")

    def continuar(self):
        sid = self._selecionada()
        if sid is None:
            return
        aberta = self.app.sessao_id
        if aberta and aberta != sid and not messagebox.askyesno(
                "Continuar sessão", f"“{self.app.db.sessao(aberta)['nome']}” está em andamento e será finalizada.\n\n"
                                    "Continuar a sessão escolhida?", parent=self):
            return
        self.app.reabrir_sessao(sid)
