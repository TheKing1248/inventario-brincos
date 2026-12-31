"""Página "Manejo": IATF, remédio, vacina, cura e o que mais for feito nos animais.

Escolhe-se uma lista de manejos e passa-se o bastão: cada animal recebe a lista inteira. A lista muda no meio do
trabalho e vale dali em diante; o que foi gravado num animal se corrige só nele. As regras ficam em
inventario/manejo.py. Um trabalho em andamento sobrevive ao fechamento do programa.
"""

from datetime import date

from inventario import conjuntos, idade
from inventario import identificacao as ID
from inventario import historico as H
from inventario import manejo as M
from inventario import rebanho as R
from inventario.interface import janelas, textos
from inventario.interface.acoes import Recado, acao
from inventario.interface.paginas import Pagina, opcoes_de_animal, opcoes_de_fazenda
from inventario.interface.util import dia_br

ULTIMOS = 5
SUGESTOES_DE_OUTRO = ("Brinco de mosca", *M.PRONTOS)


class Manejo(Pagina):
    def __init__(self, app):
        super().__init__(app)
        self.finalizado = False             # acabou de finalizar: o painel mostra o total
        self.feito, self.faltaram = None, 0  # o dia de curral que acabou de ser finalizado e quantos faltaram do lote
        self._largar()

    def _largar(self):
        self.passados = []                  # ids dos animais que passaram agora, o mais novo primeiro (para o Cmd+Z)
        self.esperando = None               # quem espera o peso ou o resultado: {tag, animal_id, pedem: [ids]}
        self._na_balanca = None             # quem recebeu o último peso da balança
        self.trocando = None                # quem espera a leitura do brinco novo: {animal_id, motivo}

    def banco_trocado(self):
        self.finalizado = False
        self._largar()

    def ao_abrir(self):
        self.finalizado, self.esperando, self.trocando = False, None, None
        self._aguardar()

    def _aguardar(self):
        manejos = M.abertos(self.db)
        if not manejos:
            self.app.aguardar("Qual manejo?")
        elif len(manejos) == 1:
            self.app.aguardar(detalhe=M.descrever(manejos[0]))
        else:
            self.app.aguardar(detalhe=M.TIPOS[M.IATF] + " " + iatf["protocolo"] if (
                iatf := next((m for m in manejos if m["tipo"] == M.IATF), None)) else "")

    # ------------------------- o que a tela mostra -------------------------
    def dados(self):
        manejos = M.abertos(self.db)
        formularios = {
            "tipos": [(t, M.TIPOS[t]) for t in M.PRINCIPAIS],
            "mais_tipos": [(t, M.TIPOS[t]) for t in M.DA_LISTA if t not in M.PRINCIPAIS and t != M.OUTRO], "prontos": M.PRONTOS,
            "iatfs": [self._iatf(p) for p in M.protocolos(self.db)],
            "dias": M.DIAS_PADRAO, "hoje": f"{date.today():%d/%m/%Y}", "fazendas": opcoes_de_fazenda(self.db),
            "fazenda_id": self.app.config.get("rebanho_fazenda"), "categorias": R.CATEGORIAS,
            "produtos": {t: M.valores_usados(self.db, "produto", t) for t in M.TIPOS},
            "doses": M.valores_usados(self.db, "dose"), "motivos": M.valores_usados(self.db, "motivo", M.CURA),
            "motivos_do_remedio": M.valores_usados(self.db, "motivo", M.REMEDIO),
            "nomes": list(dict.fromkeys((*M.valores_usados(self.db, "nome", M.OUTRO), *SUGESTOES_DE_OUTRO))),
            "lotes": R.valores_usados(self.db, "lote"), "semens": M.valores_usados(self.db, "semen"),
            "inseminadores": M.valores_usados(self.db, "inseminador"), "conjuntos": self._conjuntos()}
        if not manejos:
            return {"andando": False, "finalizado": self.finalizado, "faltaram": self.faltaram if self.finalizado else 0, **formularios}
        animais = M.animais_do_trabalho(self.db, manejos)
        iatf = next((m for m in manejos if m["tipo"] == M.IATF and m["dia"]), None)
        atual = self.passados[0] if self.passados and not self.esperando and not self.trocando else None
        lista = M.lista(manejos)
        return {**formularios, "andando": True, "animais": len(animais), "na_etapa": iatf["animais"] if iatf else None,
                "faltando": len(M.faltando(self.db, iatf["id"])) if iatf else 0,
                "pode_apagar": bool(self.passados or self.esperando or self.trocando),
                "pede": self._pede(), "pesa": any(m["tipo"] == M.PESAGEM for m in lista) or self._espera_peso(),
                "trocando": bool(self.trocando), "motivos_da_troca": list(M.MOTIVOS_DA_TROCA), "cores": list(ID.CORES_BRINCO),
                "manejos": [{"id": m["id"], "titulo": M.titulo(m), "ligado": bool(m["na_lista"])} for m in manejos
                            if m["tipo"] != M.TROCA],
                "telas": self._telas(manejos, lista),
                "atual": self._animal(next((a for a in animais if a["animal"]["animal_id"] == atual), None), manejos),
                "ultimos": [self._animal(a, manejos) for a in animais[:ULTIMOS]]}

    def _pede(self):
        """O que falta responder do animal da tela: {tipo, partes: [(rótulo, obrigatória)]}, ou None."""
        if not self.esperando:
            return None
        tipo = M.manejo(self.db, self.esperando["pedem"][0])["tipo"]
        return {"tipo": tipo, "partes": [(p.rotulo, p.obrigatoria) for p in M.VALORES[tipo]],
                "de": [self.esperando["animal_id"], self.esperando["tag"], self.esperando["pedem"][0], self.esperando.get("vez", 0)]}

    def _telas(self, manejos, lista):
        """As listas usadas neste trabalho. A que tem nome aparece pelo nome, e as outras pela diferença para ela, porque
        dois botões compridos quase iguais não se distinguem no curral."""
        telas = M.telas(self.db, manejos)
        nomes = [conjuntos.nome_de(self.db, t) for t in telas]
        base = next(((nome, t) for nome, t in zip(nomes, telas) if nome), None)

        def nome_curto(nome, t):
            if nome or not base:
                return nome or M.titulos(t)
            tirados, postos = [m for m in base[1] if m not in t], [m for m in t if m not in base[1]]
            curto = base[0] + "".join(f" sem {M.titulo(m)}" if i == 0 else f" e {M.titulo(m)}" for i, m in enumerate(tirados)) \
                + "".join(f" + {M.titulo(m)}" for m in postos)
            return min(curto, M.titulos(t), key=len)
        return [{"ids": [m["id"] for m in t], "titulo": nome_curto(nome, t), "atual": t == lista} for nome, t in zip(nomes, telas)]

    def _animal(self, a, manejos):
        """Um animal que passou, com o que ele tem e o que não tem deste trabalho."""
        if a is None:
            return None
        feitos = [m for m in manejos if m["id"] in a["itens"]]
        valores = [M.feito(m, a["itens"][m["id"]]["valor"]) for m in feitos if m["tipo"] in M.COM_VALOR]
        lista = [m["id"] for m in feitos if m["tipo"] != M.TROCA] == [m["id"] for m in M.lista(manejos)]
        return {"animal_id": a["animal"]["animal_id"], **textos.partes_do_animal(a["animal"]),
                "texto": " · ".join(valores) or ("" if lista else M.titulos(feitos)) or a["animal"]["categoria"] or "", "tom": "",
                "manejos": [{"id": m["id"], "titulo": M.titulo(m), "tipo": m["tipo"], "feito": m["id"] in a["itens"]}
                            for m in manejos if m["tipo"] != M.TROCA or m["id"] in a["itens"]]}

    def _conjuntos(self):
        return [{"chave": c["chave"], "nome": conjuntos.nome(c), "titulos": [conjuntos.titulo(i) for i in c["itens"]],
                 "itens": c["itens"], "etapa": conjuntos.etapa(c["itens"])} for c in conjuntos.listar(self.db)]

    def _iatf(self, p):
        etapas = M.etapas(self.db, p["id"])
        proxima = M.proxima_etapa(etapas)
        atraso = (date.today() - date.fromisoformat(proxima["prevista"])).days
        quando = "é hoje" if atraso == 0 else f"em {dia_br(proxima['prevista'])[:5]}" if atraso < 0 else \
            f"atrasado {atraso} {'dia' if atraso == 1 else 'dias'}"
        if proxima["feita"] and proxima["faltam"]:
            quando = f"faltam {proxima['faltam']}" + (f", {quando}" if atraso > 0 else "")
        return {"id": p["id"], "nome": p["nome"], "proxima": proxima["dia"], "quando": quando, "atrasada": atraso > 0,
                "etapas": [{**e, "prevista": dia_br(e["prevista"]), "feita": dia_br(e["feita"])} for e in etapas]}

    # ------------------------- começar e finalizar -------------------------
    @acao
    def iniciar(self, tipo, fazenda_id=None, data="", categoria="", **item):
        """Um erro aparece dentro do formulário, que continua aberto."""
        return self._comecar([{"tipo": tipo, **item}], fazenda_id, data, categoria)

    @acao
    def iniciar_conjunto(self, chave, fazenda_id=None, data="", categoria="", iatf_id=None, semen="", inseminador=""):
        c = conjuntos.conjunto(self.db, chave)
        if c is None:
            raise Recado("Essa lista foi apagada.")
        return self._comecar(self._itens(c, iatf_id, semen, inseminador), fazenda_id, data, categoria)

    def _itens(self, c, iatf_id, semen="", inseminador=""):
        """Os itens do conjunto, com a IATF que está em andamento no lugar da etapa."""
        itens = [dict(i) for i in c["itens"]]
        for i in itens:
            if i["tipo"] == M.IATF:
                if i.get("dia") and not iatf_id:
                    raise Recado(f"Não há IATF em andamento para o D{i['dia']}. Ela começa pelo D0.")
                i.update(iatf_id=iatf_id, semen=semen, inseminador=inseminador, dias=",".join(map(str, i["dias"])))
        return itens

    def _comecar(self, itens, fazenda_id, data, categoria):
        ids = M.iniciar_varios(self.db, itens, fazenda_id, data, categoria)
        self.finalizado = False
        self._largar()
        self.app.config["rebanho_fazenda"] = fazenda_id
        self.app.config.salvar()
        self._aguardar()
        self.app.som("novo")
        return ids[0]

    @acao
    def finalizar(self):
        """Fecha o trabalho. A tela já avisou quem falta numa etapa de IATF."""
        manejos = M.abertos(self.db)
        if not manejos:
            return None
        if self.esperando:
            raise Recado("Falta responder o último animal lido.")
        if self.trocando:
            raise Recado("Falta ler o brinco novo.")
        nome = M.titulos(m for m in manejos if m["animais"] and m["tipo"] != M.TROCA)
        feito = manejos[0]["id"]
        total = M.finalizar(self.db, feito)
        self.app.verificar_integridade()                    # e sela o banco, como no fim de uma sessão
        self._largar()
        self.finalizado = total > 0
        if total:
            # O resumo do dia de curral: quantos, o peso médio e quem faltou do lote.
            dia = H.do_dia(self.db, next((m["id"] for m in manejos if m["animais"]), feito))
            falta = dia["faltaram"] if dia else {"animais": [], "lotes": []}
            self.feito, self.faltaram = (dia["id"] if dia else None), len(falta["animais"])
            partes = ["animal" if total == 1 else "animais", dia["resumo"] if dia else "", H.faltaram_texto(falta)]
            self.app.mostrar(textos.OK, f"{nome} finalizado" if len(nome) < 40 else "Manejo finalizado", str(total), som="ok",
                             detalhe="  ·  ".join(p for p in partes if p))
        else:
            self.app.aguardar("Qual manejo?")
        return total

    @acao
    def outro(self):
        self.ao_abrir()

    @acao
    def continuar(self, manejo_id):
        M.reabrir(self.db, manejo_id)
        self._largar()
        self.app.abrir("manejo")

    @acao
    def encerrar_iatf(self, iatf_id):
        M.encerrar_iatf(self.db, iatf_id)

    # ------------------------- a lista dos próximos animais -------------------------
    @acao
    def ligar(self, manejo_id, ligado):
        M.ligar(self.db, manejo_id, ligado)

    @acao
    def usar_tela(self, ids):
        M.usar_tela(self.db, ids)

    @acao
    def acrescentar(self, tipo, animal_id=None, **item):
        """Mais um manejo: para os próximos animais ou, com animal_id, só para ele."""
        with self.db.transacao():
            manejo_id = M.acrescentar(self.db, {"tipo": tipo, **item}, na_lista=animal_id is None)
            if animal_id is not None:
                self.mudar_animal(animal_id, manejo_id, True)
        return manejo_id

    @acao
    def usar_conjunto(self, chave, iatf_id=None, semen="", inseminador=""):
        """Troca a lista pela de um conjunto guardado."""
        c = conjuntos.conjunto(self.db, chave)
        if c is None:
            raise Recado("Essa lista foi apagada.")
        iatf = next((m for m in M.abertos(self.db) if m["tipo"] == M.IATF), None)
        with self.db.transacao():
            itens = self._itens(c, iatf["iatf_id"] if iatf else iatf_id, semen, inseminador)
            M.usar_tela(self.db, [M.acrescentar(self.db, i) for i in itens])

    # ------------------------- conjuntos -------------------------
    @acao
    def conferir_item(self, item):
        """O nome de um manejo que vai entrar numa lista, ou o erro de quem está incompleto."""
        return conjuntos.titulo(conjuntos.conferir([item])[0])

    @acao
    def guardar_conjunto(self, itens, nome="", no_lugar_de=None):
        """Monta uma lista antes, sem começar o trabalho. Devolve a chave."""
        return conjuntos.montar(self.db, itens, nome, no_lugar_de)

    @acao
    def apagar_conjunto(self, chave):
        conjuntos.apagar(self.db, chave)

    # ------------------------- leituras -------------------------
    def chip_lido(self, tag):
        if M.aberto(self.db) is None:
            self.app.mostrar_brinco(textos.ERRO, "Escolha o manejo primeiro", tag, som="erro")
        elif self.trocando:
            self._brinco_novo(tag)
        else:
            self._passar(R.animal_do_brinco(self.db, tag), tag)

    def _passar(self, animal, tag="", avisos=()):
        quem = textos.partes_do_animal(animal) if animal else textos.partes(tag)
        sem_resposta, self.esperando = self.esperando, None
        if sem_resposta and (sem_resposta["tag"], sem_resposta["animal_id"]) != (tag, animal["id"] if animal else None):
            avisos = ("O anterior ficou sem resposta", *avisos)
        try:
            passou = M.passar(self.db, animal, tag)
        except M.ErroManejo as e:
            self.app.mostrar(textos.ERRO, "Não gravado", detalhe=str(e), som="erro", **quem)
            return
        if passou["animal_id"] and not passou["repetido"]:
            avisos = (*avisos, *(f"Sem D{dia}" for m in M.lista(M.abertos(self.db))
                                 for dia in M.etapas_puladas(self.db, m, passou["animal_id"])))
        if passou["pedem"]:
            self.esperando = {"tag": tag, "animal_id": passou["animal_id"], "pedem": [m["id"] for m in passou["pedem"]],
                              "avisos": [*avisos, *self._recusas(passou)]}
            self._lembrar(passou["animal_id"] if passou["respostas"] or passou["repetido"] else None)
            self._perguntar(avisos)
        else:
            self._lembrar(passou["animal_id"])
            self._mostrar_gravado(passou["animal_id"], set(passou["respostas"].values()), [*avisos, *self._recusas(passou)],
                                  passou["repetido"])

    def _lembrar(self, animal_id):
        if animal_id is not None:
            self.passados = [animal_id, *(i for i in self.passados if i != animal_id)]

    @staticmethod
    def _recusas(passou):
        return [f"Sem {M.titulo(m)}: {motivo[0].lower()}{motivo[1:]}" for m, motivo in passou["recusas"]]

    def _perguntar(self, avisos=()):
        """O animal fica na tela até vir o peso ou o resultado. Só então esse manejo é gravado."""
        e = self.esperando
        e["avisos"] = list(dict.fromkeys([*e["avisos"], *avisos]))
        if self._receber_peso():
            return
        animal = R.animal(self.db, e["animal_id"]) if e["animal_id"] else None
        quem = textos.partes_do_animal(animal) if animal else textos.partes(e["tag"])
        self.app.mostrar(textos.ESPERA, textos.PERGUNTAS[M.manejo(self.db, e["pedem"][0])["tipo"]], som="novo",
                         detalhe=" · ".join(avisos), **quem)

    def _mostrar_gravado(self, animal_id, respostas, avisos=(), repetido=False):
        """O painel diz o que ficou gravado neste animal."""
        manejos, animal = M.abertos(self.db), R.animal(self.db, animal_id)
        itens = M.itens_do_animal(self.db, manejos, animal_id)
        feitos = [m for m in manejos if m["id"] in itens and m["tipo"] != M.TROCA] or M.lista(manejos)
        frase = " + ".join(M.feito(m, itens[m["id"]]["valor"]) if m["id"] in itens else M.titulo(m) for m in feitos)
        if repetido or respostas == {M.JA_FEITO}:
            resposta = M.JA_FEITO
        else:
            resposta = next((r for r in (M.FORA_DO_D0, M.PERFIL_NOVO) if r in respostas), M.FEITO)
        cor, som, detalhe = textos.MANEJO[resposta]
        if avisos and cor == textos.OK:
            cor, som = textos.REPETIDO, "novo"
        perfil = "  ·  ".join(p for p in (animal["categoria"], idade.por_extenso(animal["nascimento"])) if p)
        self.app.mostrar(cor, frase, detalhe=" · ".join([*avisos, *([detalhe] if detalhe else [])]) or perfil, som=som,
                         **textos.partes_do_animal(animal))

    @acao
    def responder(self, valor):
        """O valor do animal que está na tela, como texto ou uma lista com as partes. Devolve True se foi gravado."""
        pesando = self._espera_peso()
        gravou = self._responder(valor)
        if gravou and pesando:
            escrito = valor[0] if isinstance(valor, list) else valor
            self.app.balanca.digitado(M.ler_valor(M.PESAGEM, escrito).replace(",", "."))
        return gravou

    def _espera_peso(self):
        return bool(self.esperando) and M.manejo(self.db, self.esperando["pedem"][0])["tipo"] == M.PESAGEM

    def peso_chegou(self):
        """A balança mandou um peso. Os outros valores do animal continuam sendo respondidos à mão."""
        self._receber_peso()

    def _receber_peso(self):
        """Grava o peso firme no animal da tela. Devolve False se não é hora ou se a balança ainda não tem um."""
        kg = self.app.balanca.firme
        if kg is None or kg > 1500 or not self._espera_peso() or self.esperando.get("a_mao"):
            return False
        self.app.balanca.plataforma.usar()
        espera = self.esperando
        self._responder(f"{kg:.1f}")
        self._na_balanca = espera["animal_id"]
        self.app.mudou()
        return True

    def _responder(self, valor):
        e = self.esperando
        if not e:
            return False
        manejo_id = e["pedem"][0]
        try:
            M.ler_valor(M.manejo(self.db, manejo_id)["tipo"], valor)
        except M.ErroManejo as erro:
            raise Recado(str(erro)) from erro
        try:
            if e["animal_id"] is None:
                resposta, _item = M.registrar_chip(self.db, manejo_id, e["tag"], valor)
                e["animal_id"] = R.animal_do_brinco(self.db, e["tag"])["id"]
            else:
                resposta, _item = M.registrar_animal(self.db, manejo_id, R.animal(self.db, e["animal_id"]), e["tag"], valor=valor)
        except M.ErroManejo as erro:
            self.esperando = None
            self.app.mostrar(textos.ERRO, "Não gravado", detalhe=str(erro), som="erro", **textos.partes(e["tag"]))
            return True
        self._lembrar(e["animal_id"])
        e["pedem"].pop(0)
        if e["pedem"]:
            self._perguntar()
            return True
        self.esperando = None
        self._mostrar_gravado(e["animal_id"], {resposta}, e["avisos"])
        return True

    @acao
    def pular(self):
        """Desiste do peso ou do resultado do animal da tela, ou da troca de brinco. O que já foi gravado fica."""
        self.esperando = self.trocando = None
        self.app.esquecer_repeticao()
        self._aguardar()

    @acao
    def digitar(self, texto):
        """O chip, o número do brinco ou a marca de fogo. Devolve {limpar, achados, criar}: achados são os animais
        com o mesmo número, para escolher; criar diz que não há nenhum."""
        texto = (texto or "").strip()
        nada = {"limpar": False, "achados": [], "criar": False}
        if not texto or M.aberto(self.db) is None:
            return nada
        limpo = "".join(texto.split())
        if limpo.isdigit() and len(limpo) == 15:
            self.chip_lido(limpo)
            return {**nada, "limpar": True}
        achados = R.achar_animais(self.db, texto)
        if len(achados) == 1 and not self.trocando:
            self._passar(achados[0])
            return {**nada, "limpar": True}
        return {**nada, "achados": self._opcoes(achados), "criar": not achados}

    @staticmethod
    def _opcoes(animais):
        return [opcoes_de_animal(a) for a in animais]

    @acao
    def escolher(self, animal_id):
        """O animal certo entre os que têm o mesmo número."""
        self._passar(R.animal(self.db, animal_id))

    @acao
    def criar(self, numero, cor=""):
        """Um animal sem chip que ainda não tem perfil. cor vazia: o número é a marca de fogo."""
        visual = ID.chave_visual(cor, numero) if cor else None
        if cor and visual is None:
            raise Recado("Número de brinco inválido.")
        animal = M.criar_animal(self.db, visual=visual, marca_fogo="" if cor else numero)
        self._passar(animal, avisos=("Perfil criado",))

    # ------------------------- um animal só -------------------------
    @acao
    def mudar_animal(self, animal_id, manejo_id, feito):
        """Põe ou tira um manejo só deste animal. Os próximos continuam com a lista."""
        animal, m = R.animal(self.db, animal_id), M.manejo(self.db, manejo_id)
        if animal is None or m is None:
            return
        if feito and m["tipo"] in M.COM_VALOR:
            M.conferir_animal(m, animal)
            self.esperando = {"tag": "", "animal_id": animal_id, "pedem": [manejo_id], "avisos": [],
                              "a_mao": True}        # ele já pode ter saído da balança
            self._perguntar()
            return
        sumiu = M.mudar_animal(self.db, manejo_id, animal, feito)
        self.app.esquecer_repeticao()
        if sumiu or not M.itens_do_animal(self.db, M.abertos(self.db), animal_id):
            self.passados = [i for i in self.passados if i != animal_id]
            self.app.mostrar(textos.ESPERA, "Tirado do manejo", detalhe="O perfil criado agora também saiu." if sumiu else "",
                             **textos.partes_do_animal(animal))
            return
        self._lembrar(animal_id)
        self._mostrar_gravado(animal_id, {M.FEITO})

    @acao
    def achar(self, texto):
        """Para a troca de brinco: os animais com este número, chip ou marca de fogo."""
        return self._opcoes(R.achar_animais(self.db, texto))

    @acao
    def trocar_brinco(self, animal_id, motivo, numero="", cor=""):
        """Com número, troca já o brinco numerado. Sem ele, espera o bastão ler o chip novo."""
        animal, visual = R.animal(self.db, animal_id), ID.chave_visual(cor, numero) if numero else None
        if numero and visual is None:
            raise Recado("Número de brinco inválido.")
        self.esperando = None
        self.trocando = {"animal_id": animal_id, "motivo": motivo}
        if numero:
            self._brinco_novo(visual)
            return
        self.app.mostrar(textos.ESPERA, "Leia o brinco novo", som="novo", detalhe=f"O chip antigo fica como {motivo.lower()}"
                         if animal["chip"] else "", **textos.partes_do_animal(animal))

    def _brinco_novo(self, tag):
        """Troca e já passa o animal: quem perdeu o brinco não tinha como ser lido."""
        espera = self.trocando
        animal = R.animal(self.db, espera["animal_id"])
        try:
            M.trocar_brinco(self.db, animal, tag, espera["motivo"])
        except (M.ErroManejo, ValueError) as e:
            self.app.mostrar(textos.ERRO, "Brinco não trocado", detalhe=str(e), som="erro", **textos.partes(tag))
            if ID.e_visual(tag):
                self.trocando = None
            return
        self.trocando = None
        manejos = M.abertos(self.db)
        ja_passou = any(m["id"] in M.itens_do_animal(self.db, manejos, animal["id"]) for m in manejos if m["tipo"] != M.TROCA)
        if ja_passou or not M.lista(manejos):
            self._lembrar(animal["id"])
            self.app.mostrar_animal(textos.OK, "Brinco trocado", R.animal(self.db, animal["id"]), som="ok")
            return
        self._passar(R.animal(self.db, animal["id"]), avisos=(f"Brinco trocado: {ID.formatar(tag)}",))
        self._lembrar(animal["id"])

    # ------------------------- corrigir -------------------------
    @acao
    def apagar(self, item_id=None, animal_id=None):
        """Tira um animal: de um manejo (item_id), do trabalho inteiro (animal_id), ou o último lido agora."""
        if item_id is None and animal_id is None:
            if self.trocando or self.esperando and self.esperando["animal_id"] not in self.passados:
                self.pular()
                return
            if not self.passados:
                return
            animal_id = self.passados[0]
        self.esperando = None
        if item_id is not None:
            i = self.db.con.execute("SELECT * FROM manejo_animais WHERE id=?", (item_id,)).fetchone()
            if i is None:
                return
            animal_id = i["animal_id"]
        quem = textos.partes_do_animal(R.animal(self.db, animal_id))
        sumiu = M.desfazer(self.db, item_id) if item_id is not None else M.tirar_animal(self.db, M.abertos(self.db), animal_id)
        if not M.itens_do_animal(self.db, M.abertos(self.db), animal_id):
            self.passados = [i for i in self.passados if i != animal_id]
        if animal_id == self._na_balanca:       # ainda pode estar em cima: lido de novo, é pesado de novo
            self._na_balanca = None
            self.app.balanca.plataforma.liberar()
        self.app.esquecer_repeticao()
        self.app.mostrar(textos.ESPERA, "Tirado do manejo", detalhe="O perfil criado agora também saiu." if sumiu else "",
                         **quem)

    @acao
    def ver_animais(self, lista="feitos"):
        manejos = M.abertos(self.db)
        if lista == "faltando":
            manejos = [m for m in manejos if m["tipo"] == M.IATF]
        self.app.abrir_janela(janelas.AnimaisDoManejo(self.app, manejos[0]["id"], lista, do_trabalho=lista == "feitos"))

    @acao
    def ver_feito(self, faltaram=False):
        """Do resumo de quem acabou de finalizar para o dia de curral no Histórico (ou só quem faltou)."""
        historico = self.app.paginas["historico"]
        historico.banco_trocado()
        historico.manejo_id, historico.faltaram = self.feito, bool(faltaram)
        self.app.abrir("historico")

    @acao
    def anteriores(self):
        """O Histórico é uma tela do programa, não uma janela por cima."""
        self.app.abrir("historico")

    @acao
    def lancar_no_fertili(self):
        self.app.abrir_janela(janelas.LancarNoFertili(self.app))

    @acao
    def ficha(self, animal_id):
        self.app.abrir_ficha(animal_id)
