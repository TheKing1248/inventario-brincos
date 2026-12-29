"""Página "Trocar brinco": acha o animal e passa o bastão no brinco novo.

O animal é achado pelo brinco que ainda se lê, pelo número, pela marca de fogo ou pelo chip antigo. A troca fica
gravada como um manejo; se há um trabalho em andamento, ela entra nele. As regras ficam em inventario/manejo.py.
"""

from inventario import identificacao as ID
from inventario import manejo as M
from inventario import rebanho as R
from inventario.interface import textos
from inventario.interface.acoes import Recado, acao
from inventario.interface.paginas import Pagina, opcoes_de_animal


class Trocar(Pagina):
    def __init__(self, app):
        super().__init__(app)
        self.motivo = M.PERDIDO
        self._largar()

    def _largar(self):
        self.animal_id = None               # quem espera o brinco novo
        self.feito = None                   # {item_id, animal_id, novo} da última troca, para desfazer
        self.voltar = None                  # a página de onde se veio

    def banco_trocado(self):
        self._largar()

    def ao_abrir(self):
        self._largar()
        self._aguardar()

    def _aguardar(self):
        self.app.aguardar("Qual animal?", "Digite a marca de fogo ou o número do brinco. Se o brinco ainda lê, passe o bastão.")

    def dados(self):
        return {"escolhido": self.animal_id is not None, "motivo": self.motivo, "motivos": list(M.MOTIVOS_DA_TROCA),
                "cores": list(ID.CORES_BRINCO), "pode_desfazer": self.feito is not None,
                "voltar": self.voltar and {"pagina": self.voltar, "texto": "Voltar à contagem"}}

    def vir_de(self, pagina, animal_id=None):
        """Aberta de outra página, com o animal que estava nela."""
        self.app.abrir("trocar")
        self.voltar = pagina
        if animal_id is not None:
            self.escolher(animal_id)

    @acao
    def digitar(self, texto):
        """Devolve {limpar, achados}: achados são os animais com o mesmo número, para escolher."""
        texto = (texto or "").strip()
        if not texto:
            return {"limpar": False, "achados": []}
        limpo = "".join(texto.split())
        if limpo.isdigit() and len(limpo) == 15:
            self.chip_lido(limpo)
            return {"limpar": True, "achados": []}
        achados = R.achar_animais(self.db, texto)
        if len(achados) == 1:
            self.escolher(achados[0]["id"])
            return {"limpar": True, "achados": []}
        if not achados:
            self.app.mostrar(textos.ERRO, "Nenhum animal com esse número", texto[:20], som="erro")
        return {"limpar": False, "achados": [opcoes_de_animal(a) for a in achados]}

    @acao
    def escolher(self, animal_id):
        animal = R.animal(self.db, animal_id)
        self.animal_id, self.feito = animal_id, None
        self.app.mostrar_animal(textos.ESPERA, "Agora passe o brinco novo", animal, som="novo", detalhe=textos.quem_e(animal))

    @acao
    def escolher_motivo(self, motivo):
        if motivo in M.MOTIVOS_DA_TROCA:
            self.motivo = motivo

    @acao
    def numero_novo(self, numero, cor):
        """O brinco novo não tem chip: digita-se o número. Devolve True se o campo pode ser limpo."""
        visual = ID.chave_visual(cor, numero)
        if visual is None:
            raise Recado("Número de brinco inválido.")
        return self._trocar(visual)

    def chip_lido(self, tag):
        if self.animal_id is not None:
            self._trocar(tag)
            return
        animal = R.animal_do_brinco(self.db, tag)
        if animal is not None and self.feito and self.feito["animal_id"] == animal["id"]:
            self._mostrar_feito(animal)     # conferir o brinco recém-posto não começa outra troca
            return
        if animal is None:
            self.app.mostrar_brinco(textos.ERRO, "Primeiro ache o animal", tag, "Este brinco não está em nenhum.", "erro")
            return
        self.escolher(animal["id"])

    def _trocar(self, novo):
        animal = R.animal(self.db, self.animal_id)
        try:
            item_id = M.trocar_avulso(self.db, animal, novo, self.motivo)
        except ValueError as e:             # o animal continua à espera do brinco certo
            self.app.mostrar_brinco(textos.ERRO, "Brinco não trocado", novo, str(e), "erro")
            return False
        self.feito, self.animal_id = {"item_id": item_id, "animal_id": animal["id"], "novo": novo}, None
        self._mostrar_feito(R.animal(self.db, animal["id"]))
        return True

    def _mostrar_feito(self, animal):
        self.app.mostrar_animal(textos.OK, "Brinco trocado", animal, som="ok",
                                detalhe=f"Brinco novo: {ID.formatar(self.feito['novo'])}")

    @acao
    def cancelar(self):
        self.animal_id = None
        self.app.esquecer_repeticao()
        self._aguardar()

    @acao
    def desfazer(self):
        if self.animal_id is not None:
            self.cancelar()
        elif self.feito:
            M.desfazer(self.db, self.feito["item_id"])
            animal = R.animal(self.db, self.feito["animal_id"])
            self.feito = None
            self.app.esquecer_repeticao()
            self.app.mostrar_animal(textos.ESPERA, "Troca desfeita", animal, detalhe="O brinco antigo voltou.")
