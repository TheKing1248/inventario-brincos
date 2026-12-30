"""Página "Contagem": o balanço do rebanho.

Escolhe-se a fazenda e o lote uma vez; depois é só passar o bastão nos animais. A tela mostra ao vivo
quantos foram contados, quantos faltam e quem apareceu sem ser esperado. As regras ficam em
inventario/contagem.py. Uma contagem em andamento sobrevive ao fechamento do programa.
"""

import logging

from inventario import contagem as C
from inventario import identificacao as ID
from inventario import rebanho as R
from inventario.interface import emissao, janelas, textos
from inventario.interface.acoes import acao
from inventario.interface.paginas import Pagina, opcoes_de_fazenda
from inventario.interface.paginas.transferir import achar_um

log = logging.getLogger("inventario.app")

ULTIMOS = 5
LISTAS = (("contados", "Contados"), ("faltando", "Faltando"), ("fora", "De fora"))


def partes_do_item(i):
    """Um item da contagem como aparece na tela: o animal, ou o chip solto."""
    if i["animal_id"] is None:
        return textos.partes(i["tag"])
    return textos.partes_do_animal({"visual": i["visual"], "marca_fogo": i["marca_fogo"], "chip": i["chip"]})


class Contagem(Pagina):
    def __init__(self, app):
        super().__init__(app)
        self.contagem_id = None
        self.feitos = []                    # ids dos itens gravados agora, o mais novo primeiro (para o Cmd+Z)
        self.finalizada = None              # contagem que acabou de ser finalizada (para "Ver relatório")

    def banco_trocado(self):
        self.contagem_id = self.finalizada = None
        self.feitos.clear()

    def ao_abrir(self):
        self.finalizada = None
        aberta = C.aberta(self.db)
        if aberta is None:
            self.contagem_id = None
            self.app.aguardar("Contar o quê?")
            return
        if aberta["id"] != self.contagem_id:                # contagem que ficou em andamento
            self.contagem_id, self.feitos = aberta["id"], []
        C.rever(self.db, self.contagem_id)
        self.app.aguardar(detalhe="Continue de onde parou.")

    def dados(self):
        if self.contagem_id is None:
            fazendas = opcoes_de_fazenda(self.db)
            return {"andando": False, "nome": C.nome_sugerido(), "pode_relatorio": self.finalizada is not None,
                    "fazendas": [{**f, "lotes": C.lotes_da_fazenda(self.db, f["id"])} for f in fazendas]}
        c = C.contagem(self.db, self.contagem_id)
        r = C.resumo(self.db, self.contagem_id)
        itens = C.itens(self.db, self.contagem_id)
        ultimos = []
        for i in itens[:ULTIMOS]:
            certo = i["resultado"] == C.CONTADO
            ultimos.append({"id": i["id"], "animal_id": i["animal_id"], **partes_do_item(i),
                            "texto": "" if certo else C.DESCRICOES[i["resultado"]],
                            "tom": "" if certo else textos.CONTAGEM[i["resultado"]][0]})
        return {"andando": True, "nome": c["nome"], "onde": c["fazenda"] + (f", lote {c['lote']}" if c["lote"] else ""),
                "observacao": c["observacao"] or "", "contados": r["contados"], "esperados": r["esperados"],
                "listas": [("contados", "Contados", r["contados"]), ("faltando", "Faltando", r["faltando"]),
                           ("fora", "De fora", r["de_fora"] + r["sem_animal"])],
                "faltando": r["faltando"], "ultimos": ultimos, "pode_apagar": bool(self.feitos)}

    # ------------------------- iniciar e finalizar -------------------------
    @acao
    def iniciar(self, fazenda_id=None, lote="", nome="", responsavel="", observacao=""):
        try:
            self.contagem_id = C.iniciar(self.db, fazenda_id, lote, nome, responsavel, observacao)
        except C.ErroContagem as e:
            self.app.mostrar(textos.ERRO, str(e), som="erro")
            return None
        self.feitos, self.finalizada = [], None
        esperados = C.resumo(self.db, self.contagem_id)["esperados"]
        self.app.aguardar(detalhe=textos.plural(esperados, "animal esperado", "animais esperados"))
        self.app.som("novo")
        return self.contagem_id

    @acao
    def finalizar(self):
        """Fecha a contagem. A tela já avisou quantos faltam; eles ficam registrados como faltando."""
        cid = self.contagem_id
        if cid is None:
            return None
        totais = C.finalizar(self.db, cid)
        self.app.verificar_integridade()                    # e sela o banco, como no fim de uma sessão
        self.contagem_id, self.finalizada, self.feitos = None, cid, []
        faltaram = totais["faltando"]
        self.app.mostrar(textos.ESPERA if faltaram else textos.OK, "Contagem finalizada",
                         f"{totais['contados']} de {totais['esperados']}", som="ok",
                         detalhe=textos.plural(faltaram, "ficou faltando", "ficaram faltando") if faltaram else "Nenhum faltando")
        if not emissao.opcao(self.app, "confirmar_relatorio"):       # configurado para emitir sozinho
            try:
                emissao.gerar_contagem(self.app, cid)
            except Exception:
                log.exception("Falha ao gerar o relatório da contagem %s", cid)
        return totais

    @acao
    def relatorio(self):
        if self.finalizada:
            emissao.gerar_contagem(self.app, self.finalizada, abrir_depois=True)

    @acao
    def anotar(self, observacao=""):
        if self.contagem_id is not None:
            C.alterar_observacao(self.db, self.contagem_id, observacao)

    # ------------------------- leituras -------------------------
    def chip_lido(self, tag):
        if self.contagem_id is None:
            self.app.mostrar_brinco(textos.ERRO, "Nenhuma contagem em andamento", tag,
                                    "Escolha a fazenda e comece a contagem.", "erro")
            return
        animal = R.animal_do_brinco(self.db, tag)
        self._registrar(lambda: C.registrar_chip(self.db, self.contagem_id, tag), animal, tag)

    @acao
    def digitar(self, texto):
        """Devolve True se o campo pode ser limpo."""
        texto = (texto or "").strip()
        if not texto or self.contagem_id is None:
            return False
        limpo = "".join(texto.split())
        if limpo.isdigit() and len(limpo) == 15:
            self.chip_lido(limpo)
            return True
        animal = achar_um(self, texto)
        if animal is None:
            return False
        if "achados" in animal.keys():
            return animal
        self._registrar(lambda: C.registrar_animal(self.db, self.contagem_id, animal), animal)
        return True

    @acao
    def escolher_animal(self, animal_id):
        """Um dos animais com o mesmo número, escolhido na tela."""
        animal = R.animal(self.db, animal_id)
        if self.contagem_id is not None:
            self._registrar(lambda: C.registrar_animal(self.db, self.contagem_id, animal), animal)

    def _registrar(self, gravar, animal, tag=""):
        quem = textos.partes_do_animal(animal) if animal else textos.partes(tag)
        try:
            resultado, item_id = gravar()
        except C.ErroContagem as e:
            self.app.mostrar(textos.ERRO, str(e), som="erro", **quem)
            return
        if item_id is not None:
            self.feitos.insert(0, item_id)
        cor, som, frase = textos.CONTAGEM[resultado]
        r = C.resumo(self.db, self.contagem_id)
        completo = resultado == C.CONTADO and not r["faltando"]
        faltam = "" if completo else f"{'Falta' if r['faltando'] == 1 else 'Faltam'} {r['faltando']}"
        self.app.mostrar(cor, "Contado. Não falta nenhum!" if completo else frase, som=som, **quem,
                         detalhe="  ·  ".join(p for p in (textos.quem_e(animal) if animal else "", faltam) if p))

    @acao
    def apagar(self, item_id=None):
        """Apaga uma leitura da contagem: a indicada, ou a última feita agora."""
        if item_id is None:
            item_id = self.feitos[0] if self.feitos else None
        if item_id is None or self.contagem_id is None:
            return
        item = next((i for i in C.itens(self.db, self.contagem_id) if i["id"] == item_id), None)
        if item is None:
            return
        C.desfazer_item(self.db, item_id)
        if item_id in self.feitos:
            self.feitos.remove(item_id)
        self.app.esquecer_repeticao()
        self.app.mostrar(textos.ESPERA, "Leitura apagada", **partes_do_item(item))

    @acao
    def trocar_brinco(self):
        """Vai trocar o brinco de um animal e volta para a contagem, que continua aberta."""
        self.app.paginas["trocar"].vir_de("contagem")

    @acao
    def trazer_de_fora(self):
        """Os animais de outra fazenda ou outro lote passam a constar aqui (a tela já confirmou)."""
        trazidos = C.trazer_de_fora(self.db, self.contagem_id)
        self.app.avisar(textos.plural(trazidos, "animal passou a constar aqui", "animais passaram a constar aqui"))
        return trazidos

    @acao
    def ver_lista(self, lista="contados"):
        self.app.abrir_janela(janelas.ListaDaContagem(self.app, lista))

    @acao
    def anteriores(self):
        self.app.abrir_janela(janelas.ContagensAnteriores(self.app))

    @acao
    def ficha(self, animal_id):
        self.app.abrir_ficha(animal_id)

    # ------------------------- para a janela com as listas -------------------------
    def tabela_da_lista(self, lista):
        """(colunas, linhas) de uma das três listas; o id da linha é o item, ou o animal em "faltando"."""
        if lista == "faltando":
            return ("Animal", "Categoria", "Lote", "Pasto"), [
                (a["id"], (textos.partes_do_animal(a), a["categoria"], a["lote"], a["pasto"]), "")
                for a in C.faltando(self.db, self.contagem_id)]
        itens = [i for i in C.itens(self.db, self.contagem_id) if (i["resultado"] == C.CONTADO) == (lista == "contados")]
        if lista == "contados":
            return ("Animal", "Categoria", "Lote", "Chip"), [
                (i["id"], (partes_do_item(i), i["categoria"], i["lote"], ID.formatar(i["chip"]) if i["chip"] else ""), "")
                for i in itens]
        return ("Animal ou chip", "Situação", "Detalhe"), [
            (i["id"], (partes_do_item(i), C.DESCRICOES[i["resultado"]], i["detalhe"]), textos.CONTAGEM[i["resultado"]][0])
            for i in itens]
