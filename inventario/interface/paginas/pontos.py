"""Página "Pontos": o mapa e a lista do que foi marcado no campo com o GPS do celular."""

import logging

from inventario import pontos as P
from inventario.armazenamento.planilhas import exportar_csv
from inventario.interface import janelas, textos
from inventario.interface.acoes import Recado, acao
from inventario.interface.paginas import Pagina, opcoes_de_fazenda, tabela
from inventario.interface.util import data_br

log = logging.getLogger("inventario.app")


class Pontos(Pagina):
    def __init__(self, app):
        super().__init__(app)
        self.vista, self.tipo, self.fazenda_id = "mapa", "", None

    def banco_trocado(self):
        self.tipo, self.fazenda_id = "", None

    def _pontos(self):
        return P.listar(self.db, self.tipo, self.fazenda_id)

    def dados(self):
        tipos = P.tipos_usados(self.db)
        if self.tipo and self.tipo not in dict(tipos):          # o último deste tipo foi apagado ou mudou
            self.tipo = ""
        pontos = self._pontos()
        return {"total": len(pontos), "vista": self.vista, "tipo": self.tipo, "fazenda_id": self.fazenda_id,
                "tipos": [{"tipo": t, "total": n, "cor": P.cor(t)} for t, n in tipos],
                "fazendas": opcoes_de_fazenda(self.db),
                "pontos": [{"id": p["id"], "tipo": p["tipo"], "cor": P.cor(p["tipo"]), "observacao": p["observacao"],
                            "latitude": p["latitude"], "longitude": p["longitude"]} for p in pontos],
                "tabela": tabela(("Ponto", "Observação", "Fazenda", "Marcado em", "Precisão"), [
                    (p["id"], (p["tipo"], p["observacao"], p["fazenda"], data_br(p["marcado_em"]),
                               textos.precisao(p["precisao"])), "") for p in pontos])}

    @acao
    def ver(self, vista):
        if vista in ("mapa", "lista"):
            self.vista = vista

    @acao
    def filtrar(self, tipo="", fazenda_id=None):
        self.tipo, self.fazenda_id = tipo, fazenda_id

    @acao
    def abrir(self, ponto_id):
        if P.ponto(self.db, ponto_id) is not None:
            self.app.abrir_janela(janelas.FichaDoPonto(self.app, ponto_id))

    @acao
    def apagar(self, ids):
        """A tela já pediu a confirmação."""
        self.app.avisar(textos.plural(P.apagar(self.db, ids), "ponto apagado", "pontos apagados"))

    @acao
    def exportar_kml(self, caminho):
        self._exportar(caminho, lambda pontos: P.exportar_kml(caminho, pontos))

    @acao
    def exportar(self, caminho):
        self._exportar(caminho, lambda pontos: exportar_csv(
            caminho, ["ponto", "observacao", "fazenda", "latitude", "longitude", "precisao_m", "marcado_em", "mapa"],
            [(p["tipo"], p["observacao"], p["fazenda"], *P.coordenadas(p), f"{p['precisao']:.0f}", data_br(p["marcado_em"]),
              P.endereco_no_mapa(p)) for p in pontos]))

    def _exportar(self, caminho, gravar):
        pontos = self._pontos()
        if not pontos:
            raise Recado("Não há ponto nenhum para exportar.")
        try:
            gravar(pontos)
        except OSError as e:
            log.exception("Falha ao exportar os pontos em %s", caminho)
            raise Recado("O arquivo não foi gravado. Escolha outra pasta e tente de novo.") from e
        self.app.avisar(textos.plural(len(pontos), "ponto exportado", "pontos exportados"))
