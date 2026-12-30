"""Página "Transferir": escolhe-se o destino uma vez e depois é só ler os animais em sequência.

Cada leitura do bastão (ou número digitado + Enter) leva aquele animal para a fazenda de destino e
grava a transferência na linha do tempo dele."""

from inventario import rebanho as R
from inventario.interface import textos
from inventario.interface.acoes import acao
from inventario.interface.paginas import Pagina, opcoes_de_animal, opcoes_de_fazenda

ULTIMOS = 5


def achar_um(pagina, texto):
    """O animal que o texto digitado identifica. Com vários, devolve {achados: [...]}, para a tela perguntar qual;
    sem nenhum, None (e o painel diz por quê)."""
    achados = R.achar_animais(pagina.db, texto)
    if len(achados) == 1:
        return achados[0]
    if achados:
        return {"achados": [opcoes_de_animal(a) for a in achados]}
    pagina.app.mostrar(textos.ERRO, "Nenhum animal com esse número", texto[:20], som="erro")
    return None


class Transferir(Pagina):
    def __init__(self, app):
        super().__init__(app)
        self.destino_id = None
        self.pasto = ""
        self.feitos = []                    # [{evento_id, animal_id}], o mais novo primeiro
        self.mudando = False                # a janela de trocar o destino está aberta

    def banco_trocado(self):
        self.destino_id, self.pasto = None, ""
        self.feitos.clear()

    def ao_abrir(self):
        self.mudando = False
        if self.destino_id is None:
            self.app.aguardar("Para onde?", "Escolha a fazenda de destino.")

    def dados(self):
        ultimos = []
        for f in self.feitos[:ULTIMOS]:
            a = R.animal(self.db, f["animal_id"])
            ultimos.append({"id": f["evento_id"], **textos.partes_do_animal(a), "texto": "", "tom": ""})
        return {"fazendas": opcoes_de_fazenda(self.db), "destino_id": self.destino_id, "pasto": self.pasto,
                "pastos": R.valores_usados(self.db, "pasto"), "ultimos": ultimos, "feitos": len(self.feitos)}

    @acao
    def escolher(self, fazenda_id, pasto=""):
        mudou = self.destino_id != fazenda_id
        self.destino_id, self.pasto = fazenda_id, " ".join((pasto or "").split())
        if mudou:
            self.app.aguardar()

    @acao
    def mudando_destino(self, aberta):
        """A janela "Levar para" abriu ou fechou. Com ela aberta, nenhum animal vai para o destino antigo."""
        self.mudando = bool(aberta)

    def chip_lido(self, tag):
        if self.mudando:
            self.app.avisar("Escolha o destino e passe o bastão de novo. Nada foi gravado.", textos.ERRO)
            self.app.som("erro")
            return
        animal = R.animal_do_brinco(self.db, tag)
        if animal is None:
            self.app.mostrar_brinco(textos.ERRO, "Esse chip não está em nenhum animal", tag,
                                    "Identifique o animal primeiro.", "erro")
        else:
            self._transferir(animal)

    @acao
    def digitar(self, texto):
        """Devolve True se achou o animal (o campo pode ser limpo)."""
        texto = (texto or "").strip()
        animal = achar_um(self, texto) if texto else None
        if animal is not None and "achados" in animal.keys():
            return animal
        if animal is not None:
            self._transferir(animal)
        return animal is not None

    @acao
    def escolher_animal(self, animal_id):
        """Um dos animais com o mesmo número, escolhido na tela."""
        self._transferir(R.animal(self.db, animal_id))

    def _transferir(self, animal):
        try:
            evento_id = R.transferir(self.db, animal["id"], self.destino_id, self.pasto)
        except R.ErroRebanho as e:
            self.app.mostrar_animal(textos.ERRO, str(e).rstrip("."), animal, som="erro")
            return
        if evento_id is None:
            self.app.mostrar_animal(textos.REPETIDO, f"Já está em {animal['fazenda']}", animal, som="repetido")
            return
        depois = R.animal(self.db, animal["id"])
        self.feitos.insert(0, {"evento_id": evento_id, "animal_id": animal["id"]})
        self.app.mostrar_animal(textos.OK, f"Foi para {depois['fazenda']}", depois,
                                f"Saiu de {animal['fazenda']}" + (f"  ·  pasto {depois['pasto']}" if depois["pasto"] else ""),
                                "ok")

    @acao
    def apagar(self, evento_id=None):
        """Desfaz uma transferência feita agora: a indicada, ou a última."""
        feito = next((f for f in self.feitos if evento_id in (None, f["evento_id"])), None)
        if feito is None:
            return
        a = R.animal(self.db, feito["animal_id"])
        try:
            R.desfazer_transferencia(self.db, feito["evento_id"])
        except R.ErroRebanho as e:
            self.app.mostrar_animal(textos.ERRO, "Não pode mais ser desfeita", a, str(e), "erro")
            return
        self.feitos.remove(feito)
        a = R.animal(self.db, feito["animal_id"])
        self.app.mostrar_animal(textos.ESPERA, "Transferência desfeita", a, f"Voltou para {a['fazenda']}.")
