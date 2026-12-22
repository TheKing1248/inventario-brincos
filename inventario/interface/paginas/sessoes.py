"""Página "Sessões anteriores": ver o resultado, o relatório, ou continuar uma sessão antiga."""

import re

from inventario.interface import emissao
from inventario.interface.acoes import acao
from inventario.interface.paginas import Pagina, tabela
from inventario.interface.textos import MODOS
from inventario.interface.util import data_br


class Sessoes(Pagina):
    def dados(self):
        linhas = []
        for s in self.db.listar_sessoes():
            modo = s["modo"] or "conferencia"
            tipo = MODOS.get(modo, ("?",))[0]
            # o nome dado pelo programa só repete o tipo e a data
            nome = "" if re.fullmatch(rf"{tipo} \d\d/\d\d/\d{{4}}( \d\d:\d\d)?", s["nome"]) else s["nome"]
            linhas.append((s["id"], (data_br(s["inicio"]), tipo, s["animais"],
                                     "  ·  ".join(p for p in (nome, s["local"]) if p),
                                     "" if s["fim"] else "Em andamento"), ""))
        aberta = self.db.sessao(self.app.sessao_id) if self.app.sessao_id else None
        return {"total": len(linhas), "aberta": {"id": aberta["id"], "nome": aberta["nome"]} if aberta else None,
                "tabela": tabela(("Data", "Tipo", "Brincos", "Nome", "Situação"), linhas)}

    @acao
    def ver(self, sessao_id):
        """Só mostra. Nunca reabre a sessão."""
        if (self.db.sessao(sessao_id)["modo"] or "conferencia") == "conferencia":
            self.app.paginas["resultado"].mostrar_sessao(sessao_id)
            self.app.abrir("resultado")
        else:
            self.relatorio(sessao_id)

    @acao
    def relatorio(self, sessao_id):
        emissao.gerar_sessao(self.app, sessao_id, abrir_depois=True)

    @acao
    def continuar(self, sessao_id):
        """A tela já avisou que a sessão em andamento, se houver outra, será finalizada."""
        self.app.reabrir_sessao(sessao_id)
