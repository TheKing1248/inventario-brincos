"""Tela inicial: os dois modos do programa, um botão para cada.

    Estoque de brincos    os brincos que ainda não estão num animal
    Manejo com gado       os animais, que já têm brinco: contagem, manejo, troca de brinco
"""

from inventario.interface import programa, textos
from inventario.interface.paginas import Pagina


class Inicio(Pagina):
    def dados(self):
        brincos = self.db.con.execute("SELECT COUNT(*) FROM brincos WHERE status='ativo'").fetchone()[0]
        animais = self.db.con.execute("SELECT COUNT(*) FROM animais WHERE situacao='rebanho'").fetchone()[0]
        andamento = self.app.em_andamento()
        aberto = lambda modo: f"{andamento[modo][1]} em andamento" if andamento[modo] else ""
        return {"modos": [
            {"modo": programa.ESTOQUE, "nome": "Estoque de brincos", "texto": "Brincos que ainda não estão no gado",
             "total": textos.plural(brincos, "brinco em estoque", "brincos em estoque"), "aberto": aberto(programa.ESTOQUE)},
            {"modo": programa.GADO, "nome": "Manejo com gado", "texto": "Contar, trocar brinco e fazer manejo",
             "total": textos.plural(animais, "animal", "animais"), "aberto": aberto(programa.GADO)}]}
