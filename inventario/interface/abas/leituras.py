"""Aba "Leituras da sessão": brincos lidos na sessão aberta e o resultado de cada um."""

from tkinter import ttk

from inventario.identificacao import formatar
from inventario.estoque import EFEITO_DO_MODO
from inventario.interface import tema
from inventario.interface.util import data_br, pedir_arquivo_csv
from inventario.armazenamento.planilhas import exportar_csv


class AbaLeituras(ttk.Frame):
    titulo = "Leituras da sessão"

    def __init__(self, pai, app):
        super().__init__(pai, padding=8)
        self.app = app
        barra = ttk.Frame(self)
        barra.pack(fill="x", pady=(0, 6))
        ttk.Label(barra, text="Brincos lidos nesta sessão, o mais recente primeiro. Duplo clique abre o cadastro.",
                  style="Discreto.TLabel").pack(side="left")
        ttk.Button(barra, text="Exportar planilha", command=self.exportar).pack(side="right")
        self.tv = tema.criar_tabela(self, ("Brinco", "Resultado", "Nº visual", "Descrição", "Lote", "Local",
                                           "Leituras", "Primeira", "Última"),
                                    (140, 175, 60, 115, 55, 75, 55, 108, 108))
        self.tv.bind("<Double-1>", lambda e: app.editar_selecionado(self.tv))

    def atualizar(self):
        app = self.app
        linhas = app.db.leituras_sessao(app.sessao_id) if app.sessao_id else []
        conteudo = []
        for l in linhas:
            res = tema.RESULTADOS.get(l["resultado"] or "")
            texto = res[2] if res else ("" if l["cadastrado"] else "NÃO CADASTRADO")
            estilo = res[3] if res else ("" if l["cadastrado"] else "novo")
            conteudo.append((l["tag"], (formatar(l["tag"]), texto, l["numero_visual"] or "",
                                        l["descricao"] or "", l["lote"] or "", l["local"] or "",
                                        l["vezes"], data_br(l["primeira"]), data_br(l["ultima"])),
                             (estilo,) if estilo else ()))
        tema.preencher(self.tv, conteudo)
        modo = app.var_modo.get()
        com_efeito = sum(1 for l in linhas if l["resultado"] in EFEITO_DO_MODO[modo])
        app.painel.contador(com_efeito, tema.MODOS[modo][2], len(linhas))
        app.painel.estoque(app.db.em_estoque())

    def exportar(self):
        if not self.app.sessao_id:
            return
        caminho = pedir_arquivo_csv("leituras")
        if caminho:
            exportar_csv(caminho, tema.cabecalhos(self.tv), tema.linhas(self.tv))
