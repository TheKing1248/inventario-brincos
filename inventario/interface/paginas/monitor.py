"""Página "Monitor do bastão": as linhas que chegam, do jeito que o aparelho manda."""

from inventario.interface.paginas import Pagina


class Monitor(Pagina):
    def dados(self):
        return {"linhas": list(self.app.recebido)}
