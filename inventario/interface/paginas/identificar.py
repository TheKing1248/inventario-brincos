"""Página "Identificar": ligar o chip, o brinco numerado e a marca de fogo a um animal.

Feita para o curral, só com bastão e teclado. O ciclo de cada animal é
    ler o chip com o bastão  →  digitar o número do brinco  →  Enter
    →  marca de fogo (se usada)  →  Enter grava e a tela fica pronta para o próximo.
Gravar o animal já dá saída nos brincos dele no estoque. Fazenda, pasto, lote, sexo, raça,
categoria, origem e nascimento valem para todos os próximos animais até serem trocados.
"""

from inventario import idade
from inventario import identificacao as ID
from inventario import rebanho as R
from inventario.interface import janelas, textos
from inventario.interface.acoes import Recado, acao
from inventario.interface.paginas import Pagina, opcoes_de_fazenda

ULTIMOS = 5
FIXOS = ("pasto", "lote", "sexo", "raca", "categoria", "origem", "nascimento")


class Identificar(Pagina):
    def __init__(self, app):
        super().__init__(app)
        self.feitos = []                    # o que foi gravado agora, o mais novo primeiro (para apagar)
        self.chip = ""                      # chip lido, à espera do número do brinco
        self.chip_n = 0                     # muda a cada chip lido ou limpo: a tela sabe que é outro

    def banco_trocado(self):
        self.feitos.clear()
        self._por_chip("")

    def _por_chip(self, tag):
        self.chip, self.chip_n = tag, self.chip_n + 1

    @property
    def fazenda_id(self):
        """A fazenda guardada, se ainda existe; com uma só cadastrada, é ela."""
        fazendas = [f["id"] for f in opcoes_de_fazenda(self.db)]
        guardada = self.app.config.get("rebanho_fazenda")
        return guardada if guardada in fazendas else fazendas[0] if len(fazendas) == 1 else None

    @property
    def cor(self):
        cor = self.app.config.get("rebanho_cor")
        return cor if cor in ID.CORES_BRINCO else ID.CORES_BRINCO[0]

    @property
    def pedir_marca(self):
        return self.app.config.get("rebanho_pedir_marca", True)

    def fixos(self):
        return {c: self.app.config.get(f"rebanho_{c}", "") for c in FIXOS}

    def ao_abrir(self):
        if self.chip:
            self._chip_pronto()
        else:
            self._aguardar()

    def _aguardar(self):
        self.app.aguardar("Leia o chip" if self.fazenda_id else "Escolha a fazenda")

    def dados(self):
        d, fid = self.fixos(), self.fazenda_id
        fazenda = R.fazenda(self.db, fid) if fid else None
        resumo = [fazenda["nome"] if fazenda else "", d["pasto"] and f"pasto {d['pasto']}", d["lote"] and f"lote {d['lote']}",
                  R.SEXOS.get(d["sexo"], ""), d["raca"], d["categoria"], d["origem"],
                  d["nascimento"] and f"nascimento {d['nascimento']}"]
        ultimos = []
        for feito in self.feitos[:ULTIMOS]:
            a = R.animal(self.db, feito["animal_id"])
            if a is not None:
                ultimos.append({"id": a["id"], **textos.partes_do_animal(a), "texto": "", "tom": ""})
        return {"chip": ID.formatar(self.chip) if self.chip else "", "chip_n": self.chip_n,
                "chip_novo": bool(self.chip) and self.db.brinco(self.chip) is None,
                "cor": self.cor, "cores": ID.CORES_BRINCO, "pedir_marca": self.pedir_marca, "fazenda_id": fid,
                "fazendas": opcoes_de_fazenda(self.db), "fixos": d, "resumo": "  ·  ".join(p for p in resumo if p),
                "sexos": list(R.SEXOS.items()),
                "sugestoes": {**{c: R.valores_usados(self.db, c) for c in ("pasto", "lote", "raca", "nascimento")},
                              "categoria": R.CATEGORIAS, "origem": R.ORIGENS},
                "ultimos": ultimos, "gravados": len(self.feitos)}

    # ------------------------- opções -------------------------
    @acao
    def mudar_fixos(self, fazenda_id=None, pedir_marca=None, **campos):
        cfg = self.app.config
        if campos.get("nascimento"):
            try:
                campos["nascimento"] = idade.normalizar(campos["nascimento"])
            except ValueError as e:
                raise Recado(str(e)) from e
        if fazenda_id is not None:
            cfg["rebanho_fazenda"] = fazenda_id
        if pedir_marca is not None:
            cfg["rebanho_pedir_marca"] = bool(pedir_marca)
        cfg.update({f"rebanho_{c}": " ".join((v or "").split()) for c, v in campos.items() if c in FIXOS})
        cfg.salvar()
        if self.app.painel["cor"] == textos.ESPERA:
            self._aguardar()

    @acao
    def escolher_cor(self, cor):
        if cor in ID.CORES_BRINCO:
            self.app.config["rebanho_cor"] = cor
            self.app.config.salvar()

    @acao
    def nova_fazenda(self):
        self.app.abrir_janela(janelas.Fazenda(self.app, ao_salvar=lambda i: self.mudar_fixos(fazenda_id=i)))

    # ------------------------- bastão -------------------------
    def chip_lido(self, tag):
        """Chip lido pelo bastão: fica à espera do número do brinco, que é digitado em seguida."""
        dono = R.animal_do_brinco(self.db, tag)
        if dono is not None and self._so_tem_chip(dono):
            self._por_chip(tag)
            self._chip_pronto("novo")
            return
        if dono is not None:
            self.app.mostrar_brinco(textos.REPETIDO, f"Já está no animal nº {dono['id']}", tag,
                                    "Para ver a ficha dele, passe o bastão em Animais.", "repetido")
            return
        try:
            R.conferir_brinco(self.db, tag)
        except R.ErroRebanho as e:
            self.app.mostrar_brinco(textos.ERRO, "Não pode ser usado", tag, str(e), "erro")
            return
        self._por_chip(tag)
        self._chip_pronto("novo")

    @staticmethod
    def _so_tem_chip(animal):
        """Perfil criado num manejo: falta dizer o número do brinco e a marca de fogo."""
        return not animal["visual"] and not animal["marca_fogo"]

    def _chip_pronto(self, som=None):
        dono = R.animal_do_brinco(self.db, self.chip)
        self.app.mostrar_brinco(textos.NOVO, "Chip lido. Digite o número do brinco", self.chip, som=som,
                                detalhe=f"Completa o animal nº {dono['id']}" if dono else "")

    @acao
    def limpar(self):
        self._por_chip("")
        self._aguardar()

    # ------------------------- gravar e apagar -------------------------
    @acao
    def gravar(self, chip="", numero="", marca=""):
        """Devolve True se gravou; senão, o painel diz o que falta."""
        chip = "".join((chip or "").split())
        numero, marca = (numero or "").strip(), (marca or "").strip()
        if chip and not (chip.isdigit() and len(chip) == 15):
            return self._recusar("O chip tem de ter 15 dígitos")
        visual = ID.chave_visual(self.cor, numero) if numero else None
        if numero and not visual:
            return self._recusar("Número do brinco inválido", "Use só letras e números, até 20.")
        try:
            dono = R.animal_do_brinco(self.db, chip) if chip else None
            if dono is not None and self._so_tem_chip(dono):
                feito = R.completar_identificacao(self.db, dono["id"], visual, marca)
            else:
                feito = R.identificar_animal(self.db, self.fazenda_id, chip=chip or None, visual=visual,
                                             marca_fogo=marca, **self.fixos())
        except R.ErroRebanho as e:
            return self._recusar(str(e))
        self.feitos.insert(0, feito)
        self._por_chip("")
        self.app.config["rebanho_fazenda"] = self.fazenda_id
        self.app.config.salvar()
        novos = sum(1 for _t, origem in feito["brincos"] if origem == "novo")
        a = R.animal(self.db, feito["animal_id"])
        self.app.mostrar_animal(textos.OK, f"Animal nº {a['id']} gravado", a, som="ok",
                                detalhe=textos.plural(novos, "brinco que não estava no estoque foi cadastrado",
                                                      "brincos que não estavam no estoque foram cadastrados")
                                if novos else "")
        return True

    def _recusar(self, frase, detalhe=""):
        self.app.mostrar(textos.ERRO, frase, detalhe=detalhe, som="erro")
        return False

    @acao
    def apagar(self, animal_id=None):
        """Desfaz um animal gravado agora (o indicado, ou o último) e devolve os brincos dele."""
        feito = next((f for f in self.feitos if animal_id in (None, f["animal_id"])), None)
        if feito is None:
            return
        a = R.animal(self.db, feito["animal_id"])
        try:
            if "completou" in feito:
                R.desfazer_complemento(self.db, feito)
            else:
                R.desfazer_identificacao(self.db, feito)
        except R.ErroRebanho as e:
            self.app.mostrar_animal(textos.ERRO, "Não pode mais ser apagado", a, str(e), "erro")
            return
        self.feitos.remove(feito)
        self.app.mostrar_animal(textos.ESPERA, f"Animal nº {feito['animal_id']} apagado", a,
                                "Os brincos dele voltaram ao que eram.")

    @acao
    def ficha(self, animal_id):
        self.app.abrir_ficha(animal_id)
