"""Aba "Conferência": compara o que foi lido com o que deveria estar no estoque."""

from tkinter import ttk

from inventario.armazenamento.planilhas import exportar_csv
from inventario.identificacao import TIPOS, formatar
from inventario.interface import tema
from inventario.interface.dialogos import lidos_fora
from inventario.interface.util import data_br, pedir_arquivo_csv


class AbaConferencia(ttk.Frame):
    titulo = "Conferência"

    def __init__(self, pai, app):
        super().__init__(pai, padding=8)
        self.app = app
        self.sessao_id = None    # sessão mostrada (pode ser uma já finalizada)
        self._linhas = []
        barra = ttk.Frame(self)
        barra.pack(fill="x", pady=(0, 6))
        ttk.Label(barra, text="Conferir só o lote:").pack(side="left")
        self.cb_lote = ttk.Combobox(barra, width=14)
        self.cb_lote.pack(side="left", padx=4)
        ttk.Label(barra, text="local:").pack(side="left", padx=(8, 0))
        self.cb_local = ttk.Combobox(barra, width=14)
        self.cb_local.pack(side="left", padx=4)
        ttk.Label(barra, text="tipo:").pack(side="left", padx=(8, 0))
        self.cb_tipo = ttk.Combobox(barra, width=18, state="readonly", values=["Todos"] + list(TIPOS.values()))
        self.cb_tipo.set("Todos")
        self.cb_tipo.pack(side="left", padx=4)
        ttk.Button(barra, text="Conferir", command=lambda: self.conferir()).pack(side="left", padx=(8, 0))

        resumo = ttk.Frame(self)
        resumo.pack(fill="x", pady=(0, 6))
        self.lbl_resumo = ttk.Label(resumo, font=("Helvetica", 14, "bold"))
        self.lbl_resumo.pack(side="left")
        ttk.Button(resumo, text="Exportar planilha", command=self.exportar).pack(side="right")
        ttk.Button(resumo, text="Lidos fora do estoque…",
                   command=lambda: self.sessao_id and lidos_fora.abrir(app, self.sessao_id, avisar=True)
                   ).pack(side="right", padx=6)
        self.tv = tema.criar_tabela(self, ("Situação", "Brinco", "Nº visual", "Descrição", "Lote",
                                           "Local", "Última leitura"),
                                    (150, 145, 70, 180, 70, 90, 120))
        self.tv.bind("<Double-1>", lambda e: app.editar_selecionado(self.tv))

    def atualizar(self):
        lotes, locais = self.app.db.lotes_e_locais()
        self.cb_lote["values"] = [""] + lotes
        self.cb_local["values"] = [""] + locais
        if self.sessao_id:
            self.conferir(self.sessao_id)

    def conferir(self, sessao_id=None):
        self._linhas = []
        sid = sessao_id or self.app.sessao_id or self.sessao_id
        self.sessao_id = sid
        if not sid:
            tema.limpar(self.tv)
            self.lbl_resumo.config(text="Abra uma sessão de conferência para conferir.")
            return
        tipo = next((k for k, v in TIPOS.items() if v == self.cb_tipo.get()), "")
        enc, falt, novos, fora = self.app.db.conciliacao(sid, self.cb_lote.get().strip(),
                                                         self.cb_local.get().strip(), tipo)

        conteudo = []

        def add(situacao, tag, b, ultima, estilo):
            vals = (situacao, formatar(tag), b["numero_visual"] if b else "",
                    b["descricao"] if b else "", b["lote"] if b else "", b["local"] if b else "",
                    data_br(ultima))
            conteudo.append((tag, vals, (estilo,)))
            self._linhas.append(vals)
        for b in falt:
            add("FALTANDO", b["tag"], b, b["ultima_leitura"], "falta")
        for n in novos:
            add("Não cadastrado", n["tag"], None, n["primeira"], "novo")
        for b in fora:
            motivo = b["status"].upper() if b["status"] != "ativo" else "Fora do lote/local"
            add(f"Lido, mas {motivo}", b["tag"], b, "", "aviso")
        for b in enc:
            add("Encontrado", b["tag"], b, "", "ok")
        tema.preencher(self.tv, conteudo)
        self.lbl_resumo.config(
            text=f"Encontrados {len(enc)} de {len(enc) + len(falt)}   ·   Faltando {len(falt)}   ·   "
                 f"Não cadastrados {len(novos)}   ·   Outros {len(fora)}")

    def exportar(self):
        if not self._linhas:
            self.conferir()
        caminho = pedir_arquivo_csv("conferencia")
        if caminho:
            exportar_csv(caminho, tema.cabecalhos(self.tv), self._linhas)
