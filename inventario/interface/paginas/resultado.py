"""Página "Resultado da conferência": o que foi lido comparado com o que deveria estar no estoque."""

from inventario.armazenamento.planilhas import exportar_csv
from inventario.identificacao import TIPOS, formatar
from inventario.interface import emissao, janelas, textos
from inventario.interface.acoes import Recado, acao
from inventario.interface.paginas import Pagina, tabela
from inventario.interface.util import data_br

LISTAS = (("falta", "Faltando"), ("ok", "Encontrados"), ("fora", "Fora do estoque"))
COLUNAS = ("Brinco", "Situação", "Lote", "Local", "Descrição", "Última leitura")


class Resultado(Pagina):
    def __init__(self, app):
        super().__init__(app)
        self.sessao_id = None           # a conferência mostrada; só muda por mostrar_sessao
        self.lista = "falta"
        self.filtro = {"lote": "", "local": "", "tipo": ""}

    def banco_trocado(self):
        self.sessao_id = None

    def mostrar_sessao(self, sessao_id):
        """Escolhe a conferência a mostrar (o programa abre a página em seguida)."""
        self.sessao_id = sessao_id
        self.lista = "falta"
        self.filtro = dict.fromkeys(self.filtro, "")

    def linhas(self):
        """{lista: [(tag, situação, brinco ou None, última leitura, tom)]}"""
        if not self.sessao_id:
            return {k: [] for k, _ in LISTAS}
        enc, falt, novos, fora = self.db.conciliacao(self.sessao_id, **self.filtro)
        return {"falta": [(b["tag"], "Faltando", b, b["ultima_leitura"], "") for b in falt],
                "ok": [(b["tag"], "Encontrado", b, "", "") for b in enc],
                "fora": [(n["tag"], "Não cadastrado", None, n["primeira"], textos.NOVO) for n in novos]
                        + [(b["tag"], f"Consta como {b['status']}" if b["status"] != "ativo" else "De outro lote ou local",
                            b, "", textos.REPETIDO) for b in fora]}

    @staticmethod
    def _valores(situacao, b, ultima):
        return (situacao, *((b["lote"], b["local"], b["descricao"]) if b else ("", "", "")), data_br(ultima))

    def dados(self):
        linhas = self.linhas()
        esperados = len(linhas["falta"]) + len(linhas["ok"])
        s = self.db.sessao(self.sessao_id) if self.sessao_id else None
        lotes, locais = self.db.lotes_e_locais()
        # a situação só diz algo novo na lista "fora"; nas outras duas é o nome da própria lista
        esconder = (4,) if self.lista == "fora" else (0, 4)
        return {"sessao": s["nome"] if s else "", "faltam": len(linhas["falta"]), "esperados": esperados,
                "lista": self.lista, "listas": [(k, nome, len(linhas[k])) for k, nome in LISTAS],
                "resolver": len(janelas.pendentes(self.app, self.sessao_id)) if self.sessao_id else 0,
                "filtro": self.filtro, "filtrando": any(self.filtro.values()), "lotes": lotes, "locais": locais,
                "tipos": list(TIPOS.items()),
                "tabela": tabela(COLUNAS, [
                    (tag, (textos.partes(tag), *("" if i in esconder else v
                                                 for i, v in enumerate(self._valores(sit, b, ultima)))), tom)
                    for tag, sit, b, ultima, tom in linhas[self.lista]])}

    @acao
    def ver_lista(self, lista):
        if lista in dict(LISTAS):
            self.lista = lista

    @acao
    def filtrar(self, lote="", local="", tipo=""):
        self.filtro = {"lote": lote.strip(), "local": local.strip(), "tipo": tipo if tipo in TIPOS else ""}

    @acao
    def resolver(self):
        if janelas.pendentes(self.app, self.sessao_id):
            self.app.abrir_janela(janelas.LidosFora(self.app, self.sessao_id))

    @acao
    def editar(self, tag):
        if self.db.brinco(tag) is not None:
            self.app.editar_brinco(tag)

    @acao
    def continuar_lendo(self):
        if self.sessao_id:
            self.app.reabrir_sessao(self.sessao_id)

    @acao
    def relatorio(self):
        if self.sessao_id:
            emissao.gerar_sessao(self.app, self.sessao_id, abrir_depois=True)

    @acao
    def exportar(self, caminho):
        if not self.sessao_id:
            raise Recado("Nenhuma conferência para exportar.")
        linhas = self.linhas()
        exportar_csv(caminho, COLUNAS, [(formatar(tag), *self._valores(sit, b, ultima))
                                        for k, _ in LISTAS for tag, sit, b, ultima, _tom in linhas[k]])
        self.app.avisar("Planilha salva")
