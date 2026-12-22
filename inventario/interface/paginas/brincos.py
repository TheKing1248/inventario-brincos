"""Página "Brincos": todos os brincos, com busca, edição, exclusão, importação e exportação."""

import logging

from inventario.armazenamento.planilhas import exportar_csv, importar_cadastro
from inventario.interface import textos
from inventario.interface.acoes import Recado, acao
from inventario.interface.paginas import Pagina, tabela
from inventario.interface.util import data_br

log = logging.getLogger("inventario.app")

FILTROS = (("todos", "Todos"), ("ativo", "Em estoque"), ("aplicado", "Em animais"), ("fora", "Fora"))


class Brincos(Pagina):
    def __init__(self, app):
        super().__init__(app)
        self.busca = ""
        self.filtro = "todos"
        self.nao_achado = None          # chip lido que não está no cadastro

    def _brincos(self):
        return [b for b in self.db.listar_brincos(self.busca)
                if self.filtro in ("todos", b["status"])
                or (self.filtro == "fora" and b["status"] not in ("ativo", "aplicado"))]

    def dados(self):
        brincos = self._brincos()
        return {"total": len(brincos), "legenda": "brinco" if len(brincos) == 1 else "brincos", "busca": self.busca,
                "filtro": self.filtro, "filtros": FILTROS,
                "nao_achado": textos.partes(self.nao_achado) if self.nao_achado else None,
                "tabela": tabela(("Brinco", "Situação", "Lote", "Local", "Descrição"), [
                    (b["tag"], (textos.partes(b["tag"]), textos.SITUACOES.get(b["status"], b["status"]), b["lote"],
                                b["local"], self._descricao(b)), "" if b["status"] == "ativo" else "apagado")
                    for b in brincos])}

    @staticmethod
    def _descricao(b):
        """Num brinco com chip, o número gravado (se houver) aparece junto da descrição."""
        numero = f"nº {b['numero_visual']}" if b["tipo"] != "visual" and b["numero_visual"] else ""
        return "  ·  ".join(p for p in (numero, b["descricao"]) if p)

    @acao
    def buscar(self, texto="", filtro=None):
        self.busca = texto or ""
        self.nao_achado = None
        if filtro in dict(FILTROS):
            self.filtro = filtro

    def consultar(self, tag):
        """Chip lido pelo bastão: mostra só esse brinco. Devolve se ele está cadastrado."""
        self.busca, self.filtro = tag, "todos"
        achou = self.db.brinco(tag) is not None
        self.nao_achado = None if achou else tag
        return achou

    @acao
    def editar(self, tag):
        self.app.editar_brinco(tag)

    @acao
    def excluir(self, tags):
        """Exclui do cadastro (a tela já pediu a confirmação). Brinco que está num animal não sai."""
        excluidos = self.db.excluir_brincos(tags)
        log.info("%d brinco(s) excluído(s) do cadastro: %s", excluidos, tags)
        if excluidos < len(tags):
            self.app.avisar(f"{textos.plural(len(tags) - excluidos, 'brinco não foi excluído', 'brincos não foram excluídos')}"
                            ": estão em animais do rebanho.", textos.REPETIDO)
        else:
            self.app.avisar(textos.plural(excluidos, "brinco excluído", "brincos excluídos"))
        return excluidos

    @acao
    def importar(self, caminho):
        try:
            ok, ignorados = importar_cadastro(self.db, caminho)
        except Exception as e:
            log.exception("Falha ao importar %s", caminho)
            raise Recado(f"Não foi possível importar a planilha: {e}") from e
        self.app.avisar(textos.plural(ok, "brinco importado ou atualizado", "brincos importados ou atualizados")
                        + (f". {textos.plural(ignorados, 'linha ignorada', 'linhas ignoradas')}, sem um número válido ou de brinco que está num animal."
                           if ignorados else ""))

    @acao
    def exportar(self, caminho):
        exportar_csv(caminho, ["tag", "tipo", "cor", "numero_visual", "descricao", "lote", "local", "status",
                               "observacao", "ultima_leitura"],
                     [(b["tag"], b["tipo"], b["cor"], b["numero_visual"], b["descricao"], b["lote"], b["local"],
                       b["status"], b["observacao"], data_br(b["ultima_leitura"])) for b in self.db.listar_brincos()])
        self.app.avisar("Planilha salva")
