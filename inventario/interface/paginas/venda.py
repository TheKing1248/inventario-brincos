"""Página "Vender": o gado passa na balança, o brinco é lido e o peso entra sozinho.

O animal entra na venda na hora da leitura. Se a balança já tem um peso firme, ele é gravado junto; se não, o animal
fica esperando e recebe o próximo peso firme. O peso também pode ser digitado. As regras ficam em inventario/venda.py
e o que a balança manda, em inventario/balanca/.
"""

import logging
from datetime import date

from inventario import identificacao as ID
from inventario import preco as P
from inventario import rebanho as R
from inventario import venda as V
from inventario.balanca.protocolo import Plataforma
from inventario.interface import emissao, janelas, textos
from inventario.interface.acoes import Recado, acao
from inventario.interface.paginas import Pagina, opcoes_de_fazenda
from inventario.interface.paginas.transferir import achar_um
from inventario.interface.util import dia_br

log = logging.getLogger("inventario.app")

ULTIMOS = 5


def ler_preco(tipo, texto, rendimento):
    """O preço do formulário; valor vazio = ainda não combinado."""
    try:
        return P.ler(tipo, texto, rendimento or P.RENDIMENTO_PADRAO) if str(texto or "").strip() else None
    except P.ErroPreco as e:
        raise Recado(str(e)) from e


class Venda(Pagina):
    def __init__(self, app):
        super().__init__(app)
        self.plataforma = Plataforma()
        self.venda_id = self.finalizada = None
        self._largar()

    def _largar(self):
        """esperando: id do item que vai receber o próximo peso firme.
        feitos: itens que entraram agora, o mais novo primeiro (para o Cmd+Z)."""
        self.esperando, self.feitos = None, []
        self._na_balanca = None                 # quem recebeu o último peso da balança
        self._novo = False                      # quem espera teve o perfil criado agora

    def banco_trocado(self):
        self.venda_id = self.finalizada = None
        self._largar()

    def ao_abrir(self):
        self.finalizada = None
        aberta = V.aberta(self.db)
        if aberta is None:
            self.venda_id = None
            self._largar()
            self.app.aguardar("Nova venda")
            return
        if aberta["id"] != self.venda_id:
            self.venda_id = aberta["id"]
            self._largar()
        self.app.aguardar(detalhe="Continue de onde parou." if V.itens(self.db, self.venda_id) else "Um animal de cada vez na balança.")

    # ------------------------- o que a tela mostra -------------------------
    def dados(self):
        if self.venda_id is None:
            config = self.app.config
            return {"andando": False, "pode_relatorio": self.finalizada is not None, "fazendas": opcoes_de_fazenda(self.db),
                    "fazenda_id": config.get("rebanho_fazenda"), "compradores": V.compradores(self.db),
                    "tipos": list(P.NOMES.items()), "tipo": config.get("venda_tipo", P.ARROBA),
                    "rendimento": config.get("venda_rendimento", P.RENDIMENTO_PADRAO), "hoje": f"{date.today():%d/%m/%Y}"}
        v, r = V.venda(self.db, self.venda_id), V.resumo(self.db, self.venda_id)
        preco = P.abrir(v["preco"])
        espera = V.item(self.db, self.esperando) if self.esperando else None
        ultimos = [{"id": i["id"], "animal_id": i["animal_id"], **textos.partes_do_animal(i), "kg": i["kg"],
                    "texto": f"{i['kg']} kg" if i["kg"] else "sem peso", "tom": "" if i["kg"] or i["id"] == self.esperando else "repetido"}
                   for i in V.itens(self.db, self.venda_id)[:ULTIMOS]]
        return {"andando": True, "comprador": v["comprador"], "fazenda": v["fazenda"] or "", "preco": P.curto(preco) if preco else "",
                "animais": r["animais"], "sem_peso": r["sem_peso"], "kg": textos.em_kg(r["kg"]), "media": textos.em_kg(r["media"]) if r["media"] else "",
                "arrobas": textos.em_kg(r["arrobas"]) if r["arrobas"] else "", "valor": P.reais(r["valor"]) if r["valor"] is not None else "",
                "esperando": espera["id"] if espera else None, "ultimos": ultimos, "pode_apagar": bool(self.feitos)}

    def balanca(self):
        """O peso de agora, que muda várias vezes por segundo: vai fora de dados(), para não redesenhar a tela toda."""
        p = self.plataforma.agora
        return {**self.app.balanca_situacao, "kg": textos.em_kg(p.kg) if p else "", "estavel": bool(p and p.estavel),
                "usado": self.plataforma.usado, "vazia": p is None or p.kg < self.plataforma.vazia_kg}

    # ------------------------- começar e finalizar -------------------------
    @acao
    def iniciar(self, fazenda_id=None, comprador="", tipo=P.ARROBA, preco="", rendimento="", data="", documento="", observacao=""):
        combinado = ler_preco(tipo, preco, rendimento)
        self.venda_id, self.finalizada = V.iniciar(self.db, fazenda_id, comprador, combinado, data, documento, observacao), None
        self.app.config.update(rebanho_fazenda=fazenda_id)
        self.lembrar_preco(combinado)
        self._largar()
        self.app.aguardar(detalhe="Um animal de cada vez na balança.")
        self.app.som("novo")
        return self.venda_id

    def lembrar_preco(self, preco):
        if preco:
            self.app.config["venda_tipo"] = preco.tipo
            if preco.rendimento is not None:
                self.app.config["venda_rendimento"] = P.guardar(preco).rpartition(":")[2]
        self.app.salvar_config()

    @acao
    def finalizar(self):
        """Dá baixa em todos. A tela já avisou o que falta (peso ou preço)."""
        vid = self.venda_id
        if vid is None:
            return None
        r = V.finalizar(self.db, vid)
        self.app.verificar_integridade()
        self.venda_id, self.finalizada = None, vid
        self._largar()
        partes = (f"{textos.em_kg(r['kg'])} kg" if r["kg"] else "", P.reais(r["valor"]) if r["valor"] is not None else "",
                  "saíram do rebanho" if r["animais"] > 1 else "saiu do rebanho")
        self.app.mostrar(textos.OK, "Venda finalizada", str(r["animais"]), som="ok", detalhe="  ·  ".join(p for p in partes if p))
        if not emissao.opcao(self.app, "confirmar_relatorio"):
            try:
                emissao.gerar_venda(self.app, vid)
            except Exception:
                log.exception("Falha ao gerar o relatório da venda %s", vid)
        return r["animais"]

    @acao
    def cancelar(self):
        if self.venda_id is not None:
            V.cancelar(self.db, self.venda_id)
            self.app.avisar("Venda cancelada. Os animais continuam no rebanho.")
            self.ao_abrir()

    @acao
    def relatorio(self):
        if self.venda_id or self.finalizada:
            emissao.gerar_venda(self.app, self.venda_id or self.finalizada, abrir_depois=True)

    # ------------------------- leituras -------------------------
    def chip_lido(self, tag):
        if self.venda_id is None:
            self.app.mostrar_brinco(textos.ERRO, "Nenhuma venda em andamento", tag, "Comece a venda e leia de novo.", "erro")
            return
        self._registrar(lambda: V.registrar_chip(self.db, self.venda_id, tag), R.animal_do_brinco(self.db, tag), tag)

    @acao
    def digitar(self, texto):
        """Devolve True se o campo pode ser limpo."""
        texto = (texto or "").strip()
        if not texto or self.venda_id is None:
            return False
        limpo = "".join(texto.split())
        if limpo.isdigit() and len(limpo) == 15:
            self.chip_lido(limpo)
            return True
        animal = achar_um(self, texto)
        if animal is None or "achados" in animal.keys():
            return animal or False
        self._registrar(lambda: V.registrar_animal(self.db, self.venda_id, animal), animal)
        return True

    @acao
    def escolher_animal(self, animal_id):
        animal = R.animal(self.db, animal_id)
        if self.venda_id is not None:
            self._registrar(lambda: V.registrar_animal(self.db, self.venda_id, animal), animal)

    def _registrar(self, gravar, animal, tag=""):
        quem = textos.partes_do_animal(animal) if animal is not None else textos.partes(tag)
        try:
            resposta, item_id = gravar()
        except R.ErroRebanho as e:
            self.app.mostrar(textos.ERRO, str(e), som="erro", detalhe="Não entrou na venda.", **quem)
            return
        i = V.item(self.db, item_id)
        if resposta == V.JA_NA_VENDA and i["kg"]:
            self.app.mostrar(textos.REPETIDO, "Já está na venda", som="repetido", detalhe=f"{i['kg']} kg, nada mudou", **quem)
            return
        anterior = V.item(self.db, self.esperando) if self.esperando and self.esperando != item_id else None
        if resposta != V.JA_NA_VENDA:
            self.feitos.insert(0, item_id)
        self.esperando = item_id
        self._novo = resposta == V.PERFIL_NOVO
        if self._receber_peso():
            return
        ficou = "  ·  o anterior ficou sem peso" if anterior is not None and not anterior["kg"] else ""
        self.app.mostrar(textos.NOVO, "Falta o peso", som="novo", **quem,
                         detalhe=("Esperando a balança firmar" if self.app.balanca_situacao["estado"] == "conectado"
                                  else "Digite o peso") + ficou)

    # ------------------------- o peso -------------------------
    def peso_lido(self, peso):
        self.plataforma.receber(peso)
        if self.venda_id is not None and self.esperando:
            self._receber_peso()

    def balanca_caiu(self):
        self.plataforma.zerar()

    def _receber_peso(self):
        """Grava o peso firme no animal que espera. Devolve False se a balança ainda não tem um."""
        kg = self.plataforma.firme
        if kg is None or not V.PESO_MINIMO <= kg <= V.PESO_MAXIMO:
            return False
        self._na_balanca = self.esperando
        self._pesar(self.esperando, kg, da_balanca=True)
        self.plataforma.usar()
        return True

    def _pesar(self, item_id, texto, da_balanca=False):
        kg = V.pesar(self.db, item_id, texto, da_balanca)
        i = V.item(self.db, item_id)
        if self.esperando == item_id:
            self.esperando = None
        valor = V.valor_do_item(P.abrir(V.venda(self.db, i["venda_id"])["preco"]), i)
        animal = R.animal(self.db, i["animal_id"])
        partes = (textos.partes_do_animal(animal)["numero"], P.reais(valor) if valor is not None else "", textos.quem_e(animal),
                  "animal novo, perfil criado" if self._novo else "")
        self._novo = False
        self.app.mostrar(textos.OK, "Na venda", kg, prefixo="kg", som="ok", detalhe="  ·  ".join(p for p in partes if p))
        return kg

    @acao
    def digitar_peso(self, texto, item_id=None):
        """O peso digitado: do animal indicado ou do que está esperando."""
        item_id = item_id or self.esperando
        if not item_id:
            return False
        esperava = item_id == self.esperando
        self._pesar(item_id, texto)
        if esperava:
            self.plataforma.ocupar()
        return True

    @acao
    def pesar_de_novo(self, item_id):
        """O próximo peso firme vai para este animal, mesmo que a balança não tenha esvaziado."""
        i = V.item(self.db, item_id)
        if i is None:
            return
        self.esperando = item_id
        self.plataforma.liberar()
        self.app.mostrar(textos.NOVO, "Pesar de novo", detalhe=f"Tem {i['kg']} kg" if i["kg"] else "Ainda sem peso",
                         **textos.partes_do_animal(R.animal(self.db, i["animal_id"])))

    @acao
    def apagar(self, item_id=None):
        """Tira um animal da venda: o indicado, ou o último que entrou agora."""
        item_id = item_id or (self.feitos[0] if self.feitos else None)
        i = V.item(self.db, item_id) if item_id else None
        if i is None:
            return
        quem = textos.partes_do_animal(R.animal(self.db, i["animal_id"]))
        V.tirar(self.db, item_id)
        if item_id in self.feitos:
            self.feitos.remove(item_id)
        if self.esperando == item_id:
            self.esperando = None
        if self._na_balanca == item_id:         # ainda pode estar em cima: lido de novo, é pesado de novo
            self._na_balanca = None
            self.plataforma.liberar()
        self.app.esquecer_repeticao()
        self.app.mostrar(textos.ESPERA, "Saiu da venda", detalhe="Continua no rebanho.", **quem)

    # ------------------------- janelas -------------------------
    @acao
    def ver_animais(self):
        self.app.abrir_janela(janelas.AnimaisDaVenda(self.app, self.venda_id))

    @acao
    def ver_combinado(self):
        self.app.abrir_janela(janelas.CombinadoDaVenda(self.app))

    @acao
    def anteriores(self):
        self.app.abrir_janela(janelas.VendasFeitas(self.app))

    @acao
    def ficha(self, animal_id):
        self.app.abrir_ficha(animal_id)

    def continuar(self, venda_id):
        V.reabrir(self.db, venda_id)
        self.app.abrir("venda")
        self.app.aguardar("Venda reaberta", "Os animais voltaram ao rebanho até você finalizar de novo.")


def linhas_da_planilha(db, venda_id):
    v = V.venda(db, venda_id)
    preco = P.abrir(v["preco"])
    escrito = lambda tag: ID.formatar(tag) if tag else ""
    for i in reversed(V.itens(db, venda_id)):
        valor = V.valor_do_item(preco, i)
        yield (dia_br(v["data"]), v["comprador"], v["documento"], v["fazenda"] or "", escrito(i["visual"]), escrito(i["chip"]),
               i["marca_fogo"], i["categoria"], i["kg"], "" if valor is None else f"{valor // 100},{valor % 100:02d}", P.descrever(preco))
