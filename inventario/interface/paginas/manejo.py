"""Página "Manejo": IATF, remédio, vacina, cura e o que mais for feito nos animais.

Escolhe-se o manejo e o produto uma vez; depois é só passar o bastão. As regras ficam em
inventario/manejo.py. Um manejo em andamento sobrevive ao fechamento do programa.
"""

from datetime import date

from inventario import idade
from inventario import manejo as M
from inventario import rebanho as R
from inventario.interface import janelas, textos
from inventario.interface.acoes import Recado, acao
from inventario.interface.paginas import Pagina, opcoes_de_fazenda
from inventario.interface.paginas.transferir import achar_um
from inventario.interface.util import dia_br

ULTIMOS = 5


class Manejo(Pagina):
    def __init__(self, app):
        super().__init__(app)
        self.manejo_id = None
        self.feitos = []                    # ids gravados agora, o mais novo primeiro (para o Cmd+Z)
        self.finalizado = False             # acabou de finalizar: o painel mostra o total
        self.esperando = None               # (chip, id do animal) lido na pesagem ou no diagnóstico, ainda sem o valor

    def banco_trocado(self):
        self.manejo_id, self.finalizado, self.esperando = None, False, None
        self.feitos.clear()

    def ao_abrir(self):
        self.finalizado, self.esperando = False, None
        aberto = M.aberto(self.db)
        if aberto is None:
            self.manejo_id = None
            self.app.aguardar("Qual manejo?")
            return
        if aberto["id"] != self.manejo_id:
            self.manejo_id, self.feitos = aberto["id"], []
        self.app.aguardar(detalhe=M.descrever(aberto))

    def dados(self):
        if self.manejo_id is None:
            return {"andando": False, "finalizado": self.finalizado, "tipos": list(M.TIPOS.items()),
                    "iatfs": [self._iatf(p) for p in M.protocolos(self.db)], "dias": M.DIAS_PADRAO,
                    "hoje": f"{date.today():%d/%m/%Y}", "fazendas": opcoes_de_fazenda(self.db),
                    "fazenda_id": self.app.config.get("rebanho_fazenda"), "categorias": R.CATEGORIAS,
                    "produtos": {t: M.valores_usados(self.db, "produto", t) for t in M.TIPOS},
                    "doses": M.valores_usados(self.db, "dose"), "motivos": M.valores_usados(self.db, "motivo"),
                    "nomes": M.valores_usados(self.db, "nome"), "semens": M.valores_usados(self.db, "semen"),
                    "inseminadores": M.valores_usados(self.db, "inseminador")}
        m = M.manejo(self.db, self.manejo_id)
        na_etapa = m["tipo"] == M.IATF and m["dia"]
        faltam = len(M.faltando(self.db, m["id"])) if na_etapa else 0
        return {"andando": True, "titulo": M.titulo(m), "animais": m["animais"], "na_etapa": bool(na_etapa),
                "faltando": faltam, "pode_apagar": bool(self.feitos or self.esperando),
                "pede": m["tipo"] if self.esperando else "",
                "ultimos": [{"id": i["id"], "animal_id": i["animal_id"], **textos.partes_do_animal(i),
                             "texto": M.valor_por_extenso(m["tipo"], i["valor"]) or i["categoria"] or "", "tom": ""} for i in M.itens(self.db, m["id"])[:ULTIMOS]]}

    def _iatf(self, p):
        etapas = M.etapas(self.db, p["id"])
        proxima = next((e for e in etapas if not e["feita"]), etapas[-1])
        return {"id": p["id"], "nome": p["nome"], "proxima": proxima["dia"],
                "quando": "hoje" if proxima["prevista"] == date.today().isoformat() else dia_br(proxima["prevista"])[:5],
                "etapas": [{**e, "prevista": dia_br(e["prevista"]), "feita": dia_br(e["feita"])} for e in etapas]}

    # ------------------------- começar e finalizar -------------------------
    @acao
    def iniciar(self, tipo, fazenda_id=None, **dados):
        """Um erro aparece dentro do formulário, que continua aberto."""
        self.manejo_id = M.iniciar(self.db, tipo, fazenda_id, **dados)
        self.feitos, self.finalizado, self.esperando = [], False, None
        self.app.config["rebanho_fazenda"] = fazenda_id
        self.app.config.salvar()
        self.app.aguardar(detalhe=M.descrever(M.manejo(self.db, self.manejo_id)))
        self.app.som("novo")
        return self.manejo_id

    @acao
    def finalizar(self):
        """Fecha o manejo. A tela já avisou quem falta numa etapa de IATF."""
        if self.manejo_id is None:
            return None
        if self.esperando:
            raise Recado("Falta responder o último animal lido.")
        nome = M.titulo(M.manejo(self.db, self.manejo_id))
        total = M.finalizar(self.db, self.manejo_id)
        self.app.verificar_integridade()                    # e sela o banco, como no fim de uma sessão
        self.manejo_id, self.feitos, self.finalizado = None, [], total > 0
        if total:
            self.app.mostrar(textos.OK, f"{nome} finalizado", str(total), som="ok",
                             detalhe="animal" if total == 1 else "animais")
        else:
            self.app.aguardar("Qual manejo?")
        return total

    @acao
    def outro(self):
        self.ao_abrir()

    @acao
    def continuar(self, manejo_id):
        M.reabrir(self.db, manejo_id)
        self.app.abrir("manejo")

    @acao
    def encerrar_iatf(self, iatf_id):
        M.encerrar_iatf(self.db, iatf_id)

    # ------------------------- leituras -------------------------
    def chip_lido(self, tag):
        if self.manejo_id is None:
            self.app.mostrar_brinco(textos.ERRO, "Escolha o manejo primeiro", tag, som="erro")
            return
        if M.manejo(self.db, self.manejo_id)["tipo"] in M.COM_VALOR:
            self._perguntar(tag, R.animal_do_brinco(self.db, tag))
            return
        self._registrar(lambda: M.registrar_chip(self.db, self.manejo_id, tag), tag=tag)

    def _perguntar(self, tag, animal):
        """Pesagem e diagnóstico: o animal fica na tela até vir o peso ou o resultado. Só então é gravado."""
        m = M.manejo(self.db, self.manejo_id)
        quem = textos.partes_do_animal(animal) if animal else textos.partes(tag)
        sem_resposta, self.esperando = self.esperando, None
        if animal:
            try:
                M.conferir_animal(m, animal)
            except M.ErroManejo as e:
                self.app.mostrar(textos.ERRO, "Não gravado", detalhe=str(e), som="erro", **quem)
                return
            if M.ja_passou(self.db, m["id"], animal["id"]):
                cor, som, detalhe = textos.MANEJO[M.JA_FEITO]
                self.app.mostrar(cor, M.titulo(m), detalhe=detalhe, som=som, **quem)
                return
        novo = (tag, animal["id"] if animal else None)
        self.esperando = novo
        self.app.mostrar(textos.ESPERA, textos.PERGUNTAS[m["tipo"]], som="novo",
                         detalhe="O anterior ficou sem resposta" if sem_resposta and sem_resposta != novo else "", **quem)

    @acao
    def responder(self, valor):
        """O peso ou o resultado do animal que está na tela. Devolve True se foi gravado."""
        if not self.esperando:
            return False
        try:
            M.ler_valor(M.manejo(self.db, self.manejo_id)["tipo"], valor)
        except M.ErroManejo as e:
            raise Recado(str(e)) from e
        (tag, animal_id), self.esperando = self.esperando, None
        if animal_id is None:
            self._registrar(lambda: M.registrar_chip(self.db, self.manejo_id, tag, valor), tag=tag, valor=valor)
        else:
            animal = R.animal(self.db, animal_id)
            self._registrar(lambda: M.registrar_animal(self.db, self.manejo_id, animal, tag, valor=valor),
                            animal=animal, valor=valor)
        return True

    @acao
    def pular(self):
        """Deixa sem gravar o animal que espera o peso ou o resultado."""
        self.esperando = None
        self.app.esquecer_repeticao()
        self.app.aguardar(detalhe=M.descrever(M.manejo(self.db, self.manejo_id)))

    @acao
    def digitar(self, texto):
        """Devolve True se o campo pode ser limpo."""
        texto = (texto or "").strip()
        if not texto or self.manejo_id is None:
            return False
        limpo = "".join(texto.split())
        if limpo.isdigit() and len(limpo) == 15:
            self.chip_lido(limpo)
            return True
        animal = achar_um(self, texto)
        if animal is None:
            return False
        if M.manejo(self.db, self.manejo_id)["tipo"] in M.COM_VALOR:
            self._perguntar("", animal)
            return True
        self._registrar(lambda: M.registrar_animal(self.db, self.manejo_id, animal), animal=animal)
        return True

    def _registrar(self, gravar, tag="", animal=None, valor=""):
        erro = None
        try:
            resposta, item_id = gravar()
        except M.ErroManejo as e:
            erro = str(e)
        animal = R.animal(self.db, animal["id"]) if animal else R.animal_do_brinco(self.db, tag)
        quem = textos.partes_do_animal(animal) if animal else textos.partes(tag)
        if erro:
            self.app.mostrar(textos.ERRO, "Não gravado", detalhe=erro, som="erro", **quem)
            return
        if item_id is not None:
            self.feitos.insert(0, item_id)
        cor, som, detalhe = textos.MANEJO[resposta]
        perfil = "  ·  ".join(p for p in (animal["categoria"], idade.por_extenso(animal["nascimento"])) if p)
        m = M.manejo(self.db, self.manejo_id)
        if valor:
            valor = M.valor_por_extenso(m["tipo"], M.ler_valor(m["tipo"], valor))
        self.app.mostrar(cor, valor or M.titulo(m), detalhe=detalhe or perfil, som=som, **quem)

    @acao
    def apagar(self, item_id=None):
        """Tira um animal do manejo: o indicado, ou o último lido agora."""
        if item_id is None and self.esperando:
            self.pular()
            return
        if item_id is None:
            item_id = self.feitos[0] if self.feitos else None
        if item_id is None:
            return
        i = self.db.con.execute("SELECT * FROM manejo_animais WHERE id=?", (item_id,)).fetchone()
        if i is None:
            return
        quem = textos.partes_do_animal(R.animal(self.db, i["animal_id"]))
        sumiu = M.desfazer(self.db, item_id)
        if item_id in self.feitos:
            self.feitos.remove(item_id)
        self.app.esquecer_repeticao()
        self.app.mostrar(textos.ESPERA, "Tirado do manejo", detalhe="O perfil criado agora também saiu." if sumiu else "",
                         **quem)

    @acao
    def ver_animais(self, lista="feitos"):
        self.app.abrir_janela(janelas.AnimaisDoManejo(self.app, self.manejo_id, lista))

    @acao
    def anteriores(self):
        self.app.abrir_janela(janelas.ManejosFeitos(self.app))

    @acao
    def lancar_no_fertili(self):
        self.app.abrir_janela(janelas.LancarNoFertili(self.app))

    @acao
    def ficha(self, animal_id):
        self.app.abrir_ficha(animal_id)
