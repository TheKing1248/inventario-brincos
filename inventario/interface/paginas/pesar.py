"""Página "Só pesar": animais sem número. Cada peso firme da balança, ou digitado, é mais um na lista.

As regras ficam em inventario/pesagem.py e a balança, em interface/balanca.py. O bastão não é usado.
"""

from inventario import pesagem as PS
from inventario.interface import janelas, textos
from inventario.interface.acoes import acao
from inventario.interface.paginas import Pagina
from inventario.interface.util import dia_br

ULTIMOS = 5


def titulo(p):
    return p["nome"] or f"Pesagem de {dia_br(p['inicio'][:10])}"


class Pesar(Pagina):
    def ao_abrir(self):
        self.app.aguardar("Suba o animal" if PS.aberta(self.db) else "Só pesar",
                          "Um peso depois do outro, sem brinco nem número.")

    def dados(self):
        p = PS.aberta(self.db)
        if p is None:
            return {"andando": False, "feitas": len(PS.listar(self.db))}
        r = PS.resumo(self.db, p["id"])
        ultimos = [{"id": i["id"], "prefixo": "", "numero": f"{i['kg']} kg", "cor_brinco": "", "texto": f"Animal {i['numero']}", "tom": "",
                    "kg": i["kg"]} for i in PS.itens(self.db, p["id"])[:ULTIMOS]]
        return {"andando": True, "id": p["id"], "nome": p["nome"], "animais": r["animais"], "ultimos": ultimos, "kg": textos.em_kg(r["kg"]),
                "media": textos.em_kg(r["media"]) if r["animais"] else "", "leve": textos.em_kg(r["leve"]) if r["animais"] else "",
                "pesado": textos.em_kg(r["pesado"]) if r["animais"] else ""}

    @acao
    def iniciar(self, nome=""):
        PS.iniciar(self.db, nome)
        self.app.aguardar("Suba o animal", "Um peso depois do outro, sem brinco nem número.")
        self.app.som("novo")

    @acao
    def renomear(self, nome=""):
        p = PS.aberta(self.db)
        if p:
            PS.renomear(self.db, p["id"], nome)

    # ------------------------- os pesos -------------------------
    def chip_lido(self, tag):
        self.app.mostrar_brinco(textos.REPETIDO, "Aqui é só o peso", tag, "O brinco não foi gravado. Para pesar com brinco, use Manejo.", "repetido")

    def peso_chegou(self):
        """Cada peso firme é mais um animal: aqui ninguém lê brinco."""
        p, kg = PS.aberta(self.db), self.app.balanca.firme
        if p is None or kg is None or not PS.V.PESO_MINIMO <= kg <= PS.V.PESO_MAXIMO:
            return
        self._pesar(p["id"], kg, True)
        self.app.balanca.plataforma.usar()
        self.app.mudou()

    @acao
    def digitar(self, texto):
        p = PS.aberta(self.db)
        if p is None:
            return False
        self.app.balanca.digitado(self._pesar(p["id"], texto).replace(",", "."))
        return True

    def _pesar(self, pesagem_id, texto, da_balanca=False):
        _item, kg = PS.pesar(self.db, pesagem_id, texto, da_balanca)
        r = PS.resumo(self.db, pesagem_id)
        self.app.mostrar(textos.OK, "Pesado", kg, prefixo="kg", som="ok",
                         detalhe=f"Animal {r['animais']}  ·  média de {textos.em_kg(r['media'])} kg")
        return kg

    @acao
    def corrigir(self, item_id, texto):
        PS.corrigir(self.db, item_id, texto)
        self.app.aguardar("Peso corrigido")

    @acao
    def apagar(self, item_id=None):
        """O indicado ou o último. Quem ainda está em cima da balança não entra de novo sozinho."""
        p = PS.aberta(self.db)
        ultimos = PS.itens(self.db, p["id"]) if p else []
        if ultimos:
            PS.tirar(self.db, item_id or ultimos[0]["id"])
            self.app.aguardar("Peso apagado")

    # ------------------------- fim -------------------------
    @acao
    def finalizar(self):
        p = PS.aberta(self.db)
        if p is None:
            return
        r = PS.finalizar(self.db, p["id"])
        self.app.verificar_integridade()
        self.app.mostrar(textos.OK, "Pesagem finalizada", str(r["animais"]), som="ok",
                         detalhe=f"{textos.em_kg(r['kg'])} kg  ·  média de {textos.em_kg(r['media'])} kg")

    @acao
    def cancelar(self):
        p = PS.aberta(self.db)
        if p:
            PS.apagar(self.db, p["id"])
            self.ao_abrir()

    @acao
    def anteriores(self):
        self.app.abrir_janela(janelas.PesagensFeitas(self.app))

    @acao
    def ver_todos(self):
        p = PS.aberta(self.db)
        if p:
            self.app.abrir_janela(janelas.PesosDaPesagem(self.app, p["id"]))
