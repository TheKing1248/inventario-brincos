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
        self.bt_continuar = self.cab.mais.item("Continuar lendo", lambda: app.reabrir_sessao(self.sessao_id))
        self.cab.mais.item("Ver relatório", lambda: self.sessao_id and relatorios.gerar_sessao(
            app, self.sessao_id, abrir_depois=True))
        self.cab.mais.item("Exportar para planilha…", self.exportar)
        self.bt_filtros = self.cab.mais.item("Filtrar por lote…", self._alternar_filtros)
        self.cab.acoes.botao("Concluir", lambda: app.abrir("conferencia"), "Principal.TButton")

        barra = ttk.Frame(self)
        barra.pack(fill="x", pady=(0, 10))
        self.listas = Segmentos(barra, LISTAS, ao_mudar=self._mostrar_lista)
        self.listas.pack(side="left")
        self.bt_resolver = ttk.Button(barra, command=self.resolver, takefocus=0)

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
            self.bt_filtros.mudar("Filtrar por lote…")
            self.cb_lote.set("")
            self.cb_local.set("")
            self.cb_tipo.set("Todos")
            self.conferir()
        else:
            self.filtros.pack(fill="x", pady=(0, 10), before=self.tv.master)
            self.bt_filtros.mudar("Tirar o filtro")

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
            self.cab.mudar("Nenhuma conferência para mostrar")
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
        esperados = len(enc) + len(falt)
        self.cab.mudar(f"Faltam {len(falt)} de {esperados}" if falt else f"Nada faltando: {esperados} de {esperados}",
                       s["nome"])
        for chave, nome in LISTAS:
            self.listas.rotulo(chave, f"{nome} ({len(self._linhas[chave])})")
        self._mostrar_lista()

    def _mostrar_lista(self):
        lista = self.listas.get()
        self.tv.ocultas = ("Última leitura",) if lista == "fora" else ("Situação", "Última leitura")
        tema.preencher(self.tv, self._linhas[lista])
        n = len(lidos_fora.pendentes(self.app, self.sessao_id)) if self.sessao_id else 0
        self.bt_resolver.config(text=f"Resolver {n} fora do estoque…" if n else "")
        if n and lista == "fora":
            self.bt_resolver.pack(side="right")
        else:
            self.bt_resolver.pack_forget()

    def resolver(self):
        lidos_fora.abrir(self.app, self.sessao_id, avisar=True)

    def exportar(self):
        caminho = pedir_arquivo_csv("conferencia")
        if caminho:
            exportar_csv(caminho, tema.cabecalhos(self.tv),
                         [valores for chave, _n in LISTAS for _tag, valores, _e in self._linhas[chave]])
