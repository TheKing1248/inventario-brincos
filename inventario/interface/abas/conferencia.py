"""Página "Resultado da conferência": o que foi lido comparado com o que deveria estar no estoque."""

from tkinter import ttk

from inventario.armazenamento.planilhas import exportar_csv
from inventario.identificacao import TIPOS, formatar
from inventario.interface import tema
from inventario.interface.componentes import Cabecalho, Segmentos
from inventario.interface.dialogos import lidos_fora, relatorios
from inventario.interface.util import data_br, pedir_arquivo_csv

LISTAS = (("falta", "Faltando"), ("ok", "Encontrados"), ("fora", "Lidos fora do estoque"))


class AbaConferencia(ttk.Frame):
    titulo = "Resultado da conferência"

    def __init__(self, pai, app):
        super().__init__(pai, padding=(tema.ESPACO, 20))
        self.app = app
        self.sessao_id = None    # a conferência mostrada; só muda por mostrar_sessao
        self._linhas = {"falta": [], "ok": [], "fora": []}
        self.cab = Cabecalho(self, "Resultado")
        self.cab.acoes.botao("Exportar planilha", self.exportar)
        self.cab.acoes.botao("Ver relatório", lambda: self.sessao_id and relatorios.gerar_sessao(
            app, self.sessao_id, abrir_depois=True))
        self.bt_continuar = self.cab.acoes.botao("Continuar lendo", lambda: app.reabrir_sessao(self.sessao_id))
        self.cab.acoes.botao("Concluir", lambda: app.abrir("conferencia"), "Principal.TButton")

        self.lbl_resumo = ttk.Label(self, font=tema.fonte(20, "bold"))
        self.lbl_resumo.pack(anchor="w", pady=(4, 12))
        barra = ttk.Frame(self)
        barra.pack(fill="x", pady=(0, 10))
        self.listas = Segmentos(barra, LISTAS, ao_mudar=self._mostrar_lista)
        self.listas.pack(side="left")
        self.bt_resolver = ttk.Button(barra, command=self.resolver, takefocus=0)
        self.bt_filtros = ttk.Button(barra, text="Filtrar por lote…", style="Link.TButton", takefocus=0,
                                     command=self._alternar_filtros)
        self.bt_filtros.pack(side="right")

        self.filtros = ttk.Frame(self)
        for texto, nome, largura in (("Lote", "cb_lote", 14), ("Local", "cb_local", 14), ("Tipo", "cb_tipo", 20)):
            ttk.Label(self.filtros, text=texto).pack(side="left", padx=(0, 6))
            cb = ttk.Combobox(self.filtros, width=largura)
            cb.pack(side="left", padx=(0, 16))
            cb.bind("<<ComboboxSelected>>", lambda e: self.conferir())
            cb.bind("<Return>", lambda e: self.conferir())
            setattr(self, nome, cb)
        self.cb_tipo.config(state="readonly", values=["Todos"] + list(TIPOS.values()))
        self.cb_tipo.set("Todos")

        self.tv = tema.criar_tabela(self, ("Brinco", "Situação", "Lote", "Local", "Descrição", "Última leitura"),
                                    (170, 150, 80, 90, 130, 130))
        self.tv.bind("<Double-1>", lambda e: app.editar_selecionado(self.tv))

    def _alternar_filtros(self):
        if self.filtros.winfo_manager():
            self.filtros.pack_forget()
            self.bt_filtros.config(text="Filtrar por lote…")
            self.cb_lote.set("")
            self.cb_local.set("")
            self.cb_tipo.set("Todos")
            self.conferir()
        else:
            self.filtros.pack(fill="x", pady=(0, 10), before=self.tv.master)
            self.bt_filtros.config(text="Tirar o filtro")

    def mostrar_sessao(self, sessao_id):
        """Escolhe a conferência a mostrar (o App abre a página em seguida)."""
        self.sessao_id = sessao_id
        self.listas.set("falta")
        self.conferir()

    def atualizar(self):
        lotes, locais = self.app.db.lotes_e_locais()
        self.cb_lote["values"] = [""] + lotes
        self.cb_local["values"] = [""] + locais
        self.conferir()

    def conferir(self, sessao_id=None):
        if sessao_id:
            self.sessao_id = sessao_id
        sid = self.sessao_id
        if not sid:
            self._linhas = {k: [] for k in self._linhas}
            self.lbl_resumo.config(text="Nenhuma conferência para mostrar.")
            self._mostrar_lista()
            return
        tipo = next((k for k, v in TIPOS.items() if v == self.cb_tipo.get()), "")
        enc, falt, novos, fora = self.app.db.conciliacao(sid, self.cb_lote.get().strip(),
                                                         self.cb_local.get().strip(), tipo)

        def linha(situacao, tag, b, ultima, estilo):
            return (tag, (formatar(tag), situacao, b["lote"] if b else "", b["local"] if b else "",
                          b["descricao"] if b else "", data_br(ultima)), (estilo,) if estilo else ())
        self._linhas = {
            "falta": [linha("Faltando", b["tag"], b, b["ultima_leitura"], "") for b in falt],
            "ok": [linha("Encontrado", b["tag"], b, "", "") for b in enc],
            "fora": [linha("Não cadastrado", n["tag"], None, n["primeira"], "novo") for n in novos]
                    + [linha(f"Consta como {b['status']}" if b["status"] != "ativo" else "De outro lote ou local",
                             b["tag"], b, "", "aviso") for b in fora]}
        s = self.app.db.sessao(sid)
        self.cab.mudar("Resultado", s["nome"])
        esperados = len(enc) + len(falt)
        self.lbl_resumo.config(
            text=f"Nada faltando: {esperados} de {esperados} encontrados" if not falt
            else f"Faltam {len(falt)} de {esperados}", foreground=tema.COR_ERRO if falt else tema.COR_OK)
        for chave, nome in LISTAS:
            self.listas.rotulo(chave, f"{nome} ({len(self._linhas[chave])})")
        self._mostrar_lista()

    def _mostrar_lista(self):
        tema.preencher(self.tv, self._linhas[self.listas.get()])
        n = len(lidos_fora.pendentes(self.app, self.sessao_id)) if self.sessao_id else 0
        if n:
            self.bt_resolver.config(text=f"Resolver {n} fora do estoque…")
            self.bt_resolver.pack(side="left", padx=(16, 0))
        else:
            self.bt_resolver.pack_forget()

    def resolver(self):
        lidos_fora.abrir(self.app, self.sessao_id, avisar=True)

    def exportar(self):
        caminho = pedir_arquivo_csv("conferencia")
        if caminho:
            exportar_csv(caminho, tema.cabecalhos(self.tv),
                         [valores for chave, _n in LISTAS for _tag, valores, _e in self._linhas[chave]])
