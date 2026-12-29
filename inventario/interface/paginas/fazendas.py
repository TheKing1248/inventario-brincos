"""Página "Fazendas"."""

from inventario import rebanho as R
from inventario.interface import janelas
from inventario.interface.acoes import acao
from inventario.interface.paginas import Pagina, tabela


def abrir_animal(app, tag):
    """Chip lido em Animais ou Fazendas: abre a ficha do animal, ou leva o chip para Identificar."""
    animal = R.animal_do_brinco(app.db, tag)
    if animal is not None:
        app.som("ok")
        app.abrir_ficha(animal["id"])
    else:
        app.abrir("identificar")
        app.paginas["identificar"].chip_lido(tag)


class Fazendas(Pagina):
    def dados(self):
        fazendas = R.listar_fazendas(self.db)
        return {"total": len(fazendas),
                "tabela": tabela(("Fazenda", "Município", "Animais", "Observação"),
                                 [(f["id"], (f["nome"], f["municipio"], f["animais"], f["observacao"]), "")
                                  for f in fazendas])}

    def chip_lido(self, tag):
        abrir_animal(self.app, tag)

    @acao
    def nova(self):
        self.app.abrir_janela(janelas.Fazenda(self.app))

    @acao
    def editar(self, fazenda_id):
        self.app.abrir_janela(janelas.Fazenda(self.app, fazenda_id))
