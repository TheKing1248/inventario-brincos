"""O programa por trás da tela: a página aberta, as sessões, o destino das leituras do bastão e o fechamento.

A lógica de negócio fica em inventario/estoque.py, rebanho.py e contagem.py, e o acesso a dados em
inventario/armazenamento/. Aqui só se decide o que mostrar e quando chamar cada parte.

Tudo aqui roda numa thread só (ver ponte.py) e nada depende da janela: estado() devolve o que a tela
deve mostrar, e executar() faz o que ela pediu.
"""

import collections
import logging
import os
import queue
import threading
import time
from datetime import datetime

from inventario import VERSAO, atualizacao, caminhos, estoque, recuperacao, registro
from inventario import contagem as C
from inventario import manejo as M
from inventario import rebanho as R
from inventario import pesagem as PS
from inventario import venda as V
from inventario.bastao.leitor import LeitorBastao
from inventario.bastao.protocolo import conecta_sozinho, extrair_temperatura
from inventario.interface import acoes, backup, emissao, janelas, textos
from inventario.interface.acoes import Recado, acao
from inventario.interface.balanca import PAGINAS as PESAM
from inventario.interface.balanca import Balanca
from inventario.interface.inicio import preparar_sem_tela
from inventario.interface.paginas.animais import Animais
from inventario.interface.paginas.brincos import Brincos
from inventario.interface.paginas.celular import Celular
from inventario.interface.paginas.contagem import Contagem
from inventario.interface.paginas.diferencas import Diferencas
from inventario.interface.paginas.estoque import Estoque
from inventario.interface.paginas.fazendas import Fazendas
from inventario.interface.paginas.historico import Historico
from inventario.interface.paginas.identificar import Identificar
from inventario.interface.paginas.inicio import Inicio
from inventario.interface.paginas.manejo import Manejo
from inventario.interface.paginas.monitor import Monitor
from inventario.interface.paginas.pesar import Pesar
from inventario.interface.paginas.pontos import Pontos
from inventario.interface.paginas.resultado import Resultado
from inventario.interface.paginas.sessoes import Sessoes
from inventario.interface.paginas.transferir import Transferir
from inventario.interface.paginas.trocar import Trocar
from inventario.interface.paginas.venda import Venda
from inventario.interface.util import tocar_som

log = logging.getLogger("inventario.app")

IGNORAR_REPETICAO_S = 1.5   # o bastão às vezes repete a mesma leitura em sequência

# Os três modos do programa, escolhidos na tela inicial, e as páginas do menu de cada um, na ordem dos atalhos Cmd+1, 2, 3…
ESTOQUE, GADO, CAMPO = "estoque", "gado", "campo"   # brincos fora dos animais; animais que já têm brinco; pontos da fazenda
MENU = {ESTOQUE: (("entrada", "Entrada"), ("saida", "Saída"), ("conferencia", "Conferência"), ("brincos", "Brincos")),
        GADO: (("contagem", "Contagem"), ("manejo", "Manejo"), ("trocar", "Trocar brinco"), ("animais", "Animais"),
               ("identificar", "Identificar"), ("transferir", "Transferir"), ("venda", "Vender"), ("pesar", "Só pesar")),
        CAMPO: (("pontos", "Pontos"),)}
MODO_DA_PAGINA = {**{p: modo for modo, paginas in MENU.items() for p, _ in paginas},
                  "resultado": ESTOQUE, "sessoes": ESTOQUE, "fazendas": GADO, "historico": GADO}     # as outras servem aos dois
REBANHO = tuple(p for p, modo in MODO_DA_PAGINA.items() if modo == GADO)
TRABALHO = (*estoque.MODOS, "identificar", "transferir", "contagem", "manejo", "trocar", "venda", "pesar")    # páginas em que se passa o bastão


class Programa:
    def __init__(self, preparacao=None, iniciar_bastao=True):
        """preparacao vem da abertura (configuração, banco aberto e verificado, escolhas do usuário)."""
        prep = preparacao or preparar_sem_tela()
        self.config = prep.config
        self.db = prep.db
        self.inicio_uso = datetime.now()
        self.sessoes_do_uso = []          # sessões abertas ou feitas neste uso (para o relatório geral)
        self.fila = queue.Queue()         # eventos que as threads do bastão (Bluetooth e cabo) deixam aqui
        self.bastao = LeitorBastao(self.fila) if iniciar_bastao else None
        self.conexao = {"estado": "desconectado", "texto": "Bastão desconectado", "cabo": False, "bateria": None, "sinal": "", "ultima": "",
                        "responde": False, "caiu": False}
        self._desligando = False            # a pessoa mandou desconectar: não é queda
        self.recebido = collections.deque(maxlen=500)       # linhas do monitor do bastão
        self.sessao_id = None
        self.ultima_tag = None
        self.registros = []               # leituras desta sessão feitas agora, na ordem, para poder apagar
        self.finalizada = None            # sessão que acabou de ser finalizada (para "Ver relatório")
        self.ultima_verificacao = ""
        self.pagina = self.pagina_anterior = None
        self.balanca = Balanca(self, iniciar_bastao)
        self.modo_do_programa = None      # ESTOQUE, GADO, CAMPO ou None na tela inicial
        self.painel = {}
        self.aviso = None                 # recado curto que some sozinho
        self.janelas = []                 # fichas e janelinhas abertas, a de cima por último
        self._ultimo_evento = ("", 0.0)
        self._ultimo_resultado = None
        self._contador = 0
        self._saindo = False
        self._conteudo_n = 1              # muda quando o conteúdo da tela muda (ver estado)
        self._conteudo = (0, None)
        # nova: o versao.json publicado; estado: "", procurando, baixando, pronta; app: o .app novo, já conferido
        self.atualizacao = {"nova": None, "estado": "", "erro": "", "app": None, "procurada": False}

        c = self.config
        self.modo = c.get("modo", "conferencia") if c.get("modo") in estoque.MODOS else "conferencia"
        self.lote, self.local = c.get("entrada_lote", ""), c.get("entrada_local", "")
        self.motivo = c.get("motivo_saida") if c.get("motivo_saida") in estoque.MOTIVOS_SAIDA else "removido"

        self.estoque = Estoque(self)
        self.paginas = {"inicio": Inicio(self), "trocar": Trocar(self), **{modo: self.estoque for modo in estoque.MODOS},
                        "brincos": Brincos(self), "resultado": Resultado(self), "sessoes": Sessoes(self),
                        "monitor": Monitor(self), "identificar": Identificar(self), "transferir": Transferir(self),
                        "contagem": Contagem(self), "manejo": Manejo(self), "animais": Animais(self), "fazendas": Fazendas(self),
                        "celular": Celular(self), "diferencas": Diferencas(self), "pontos": Pontos(self), "venda": Venda(self), "pesar": Pesar(self),
                        "historico": Historico(self)}
        self._comecar(prep)

    def _comecar(self, prep):
        aberta = self.db.sessao_aberta()
        retomada = prep.interrupcao and prep.interrupcao["sessao"] is not None
        if retomada:
            self._recuperar(prep)
        elif aberta:
            self.sessao_id = aberta["id"]
            self.sessoes_do_uso.append(aberta["id"])
            self.modo = aberta["modo"] or "conferencia"
        # a sessão interrompida é do Estoque: o programa volta direto para ela
        self.abrir(self.modo if retomada else "inicio")
        self._resultado_inicial(prep)
        if retomada and prep.acao_interrupcao == "retomar":
            n = prep.interrupcao["brincos_lidos"]
            self.aguardar("Sessão retomada", f"{textos.plural(n, 'brinco já lido', 'brincos já lidos')}. "
                                             "Continue de onde parou.")
        elif retomada:
            self.finalizar_sessao()
        self._registrar_estado()
        if self.bastao and self.config.get("conectar_auto", True):
            self.bastao.ligar_cabo()
            if self.config.get("endereco"):
                self.conectar_bastao(self.config["endereco"], self.config.get("nome", ""))
            else:
                self.procurar_bastao()

    # ======================= o que a tela mostra e pede =======================
    def estado(self, conhecido=None):
        """Tudo o que a tela precisa. O conteúdo da página (que pode ser uma lista grande) só vai
        junto quando mudou desde o que a tela já tem (conhecido)."""
        pagina = self.paginas[self.pagina]
        if self._conteudo[0] != self._conteudo_n:
            self._conteudo = (self._conteudo_n, {"pagina": pagina.dados(), "janelas": [j.estado() for j in self.janelas]})
        n, conteudo = self._conteudo
        trabalho = self.pagina in TRABALHO
        return {"fase": "pronto", "versao_programa": VERSAO, "pagina": self.pagina,
                "modo": self.modo_do_programa, "paginas": MENU.get(self.modo_do_programa, ()),
                "trabalho": trabalho, "painel": self.painel if trabalho else None, "conexao": self.conexao,
                "balanca": self.balanca.estado(),
                "som": self.config.get("som", True), "conectar_auto": self.config.get("conectar_auto", True),
                "debug": self.config.get("debug", False), "aviso": self.aviso,
                "conteudo_n": n, "conteudo": None if conhecido == n else conteudo}

    def executar(self, nome, dados=None):
        """nome: "app.x" (este objeto), "pagina.x" (a página na tela), "janela:7.x" (a janela de número 7)."""
        alvo, _, metodo = nome.partition(".")
        if alvo == "app":
            objeto = self
        elif alvo == "pagina":
            objeto = self.paginas[self.pagina]
        elif alvo.startswith("janela:"):
            objeto = next((j for j in self.janelas if str(j.id) == alvo[7:]), None)
            if objeto is None:
                return None                     # já foi fechada (um segundo clique, por exemplo)
        else:
            raise LookupError(f"ação desconhecida: {nome}")
        try:
            return acoes.executar(objeto, metodo, dados)
        finally:
            self.mudou()

    def mudou(self):
        """O conteúdo da tela tem de ser refeito na próxima vez que ela pedir."""
        self._conteudo_n += 1

    def _numerar(self):
        self._contador += 1
        return self._contador

    def mostrar(self, cor, frase, numero="", prefixo="", cor_brinco="", detalhe="", som=None):
        """O painel: a cor toma a tela inteira, com a frase, o número gigante e um detalhe."""
        self.painel = {"n": self._numerar(), "cor": cor, "frase": frase, "numero": numero, "prefixo": prefixo,
                       "cor_brinco": cor_brinco, "detalhe": detalhe}
        self.mudou()
        if som:
            self.som(som)

    def mostrar_brinco(self, cor, frase, tag, detalhe="", som=None):
        self.mostrar(cor, frase, detalhe=detalhe, som=som, **textos.partes(tag))

    def mostrar_animal(self, cor, frase, a, detalhe="", som=None):
        self.mostrar(cor, frase, detalhe=detalhe, som=som, **textos.partes_do_animal(a))

    def aguardar(self, titulo="", detalhe=""):
        """Painel em repouso: o título vai grande, no lugar do número."""
        self.painel = {"n": self._numerar(), "cor": textos.ESPERA, "frase": "", "titulo": titulo or "Passe o bastão",
                       "numero": "", "prefixo": "", "cor_brinco": "", "detalhe": detalhe}
        self.mudou()

    def avisar(self, texto, cor=textos.OK):
        self.aviso = {"n": self._numerar(), "texto": texto, "cor": cor}

    def som(self, tipo):
        if self.config.get("som", True):
            tocar_som(tipo)

    # ======================= páginas e janelas =======================
    def pagina_do_modo(self, modo):
        """Por onde o modo abre: o trabalho em andamento ou, sem nenhum, a última página usada nele."""
        em_andamento = self.em_andamento()[modo]
        if em_andamento:
            return em_andamento[0]
        guardada = self.config.get(f"pagina_{modo}")
        return guardada if guardada in dict(MENU[modo]) else MENU[modo][0][0]

    def em_andamento(self):
        """{modo: (página, nome do trabalho que ficou aberto) ou None}. Os pontos são marcados no celular."""
        do_estoque = do_gado = None
        if self.sessao_id:
            modo = self.db.sessao(self.sessao_id)["modo"] or "conferencia"
            do_estoque = modo, textos.MODOS[modo][0]
        if V.aberta(self.db) is not None:
            do_gado = "venda", "Venda"
        elif PS.aberta(self.db) is not None:
            do_gado = "pesar", "Pesagem"
        elif M.aberto(self.db) is not None:
            do_gado = "manejo", "Manejo"
        elif C.aberta(self.db) is not None:
            do_gado = "contagem", "Contagem"
        return {ESTOQUE: do_estoque, GADO: do_gado, CAMPO: None}

    @acao
    def escolher_modo(self, modo):
        if modo in MENU:
            self.abrir(self.pagina_do_modo(modo))

    @acao
    def abrir(self, pagina):
        """Põe uma página na tela. As leituras do bastão passam a ir para ela.

        Só olhar não muda nada: abrir Saída com uma Entrada em andamento não encerra a Entrada; ela é
        finalizada quando o primeiro brinco for lido no outro modo (ver _garantir_sessao)."""
        if pagina not in self.paginas:
            pagina = "conferencia"
        self.janelas.clear()
        if pagina in estoque.MODOS:
            if self.modo != pagina or self.pagina != pagina:
                self.finalizada = None
            self.modo = pagina
        self.pagina_anterior, self.pagina = self.pagina, pagina
        self.modo_do_programa = None if pagina == "inicio" else MODO_DA_PAGINA.get(pagina, self.modo_do_programa)
        self.balanca.pagina_aberta(pagina)
        self.aguardar()
        self.paginas[pagina].ao_abrir()
        modo = MODO_DA_PAGINA.get(pagina)
        if modo and pagina in dict(MENU[modo]) and self.config.get(f"pagina_{modo}") != pagina:
            self.config[f"pagina_{modo}"] = pagina
            self.salvar_config()
        log.info("Página na tela: %s", pagina)

    def abrir_janela(self, janela):
        janela.id = self._numerar()
        self.janelas.append(janela)
        self.mudou()
        return janela

    def fechar_janela(self, janela):
        if janela in self.janelas:
            self.janelas.remove(janela)
            self.mudou()

    # ======================= atualização pelo GitHub =======================
    def depois_de_abrir(self):
        """Chamado uma vez, com a janela de verdade no ar: percebe que acabou de ser atualizado e procura versão nova."""
        anterior = self.config.get("versao_em_uso")
        if anterior != VERSAO:
            self.config["versao_em_uso"] = VERSAO
            self.config.salvar()
            if anterior and atualizacao.troca_sozinho():
                atualizacao.limpar_depois_de_atualizar()
                self.avisar(f"Programa atualizado para a versão {VERSAO}")
        ultima = self.config.get("atualizacao_procurada_em", 0)
        if self.config.get("procurar_atualizacao", True) and time.time() - ultima > atualizacao.HORAS_ENTRE_BUSCAS * 3600:
            self.procurar_atualizacao()

    def procurar_atualizacao(self, procurar=atualizacao.procurar):
        """Pergunta ao GitHub, sem travar a tela. A resposta chega pela fila."""
        if self.atualizacao["estado"]:
            return
        self.atualizacao.update(estado="procurando", erro="")

        def trabalho():
            try:
                self.fila.put(("atualizacao", "achada", procurar()))
            except atualizacao.ErroAtualizacao as e:
                self.fila.put(("atualizacao", "falha", str(e)))
            except Exception as e:                      # nunca derruba o programa
                log.exception("Erro ao procurar versão nova")
                self.fila.put(("atualizacao", "falha", f"Não deu para procurar: {e}"))
        threading.Thread(target=trabalho, name="atualizacao", daemon=True).start()

    def baixar_atualizacao(self, baixar=atualizacao.baixar, abrir=atualizacao.abrir_pacote):
        """Baixa, confere e abre o pacote numa pasta à parte. Nada é trocado ainda."""
        nova = self.atualizacao["nova"]
        if nova is None or self.atualizacao["estado"]:
            return
        motivo = atualizacao.impedimento(nova)
        if motivo:
            raise Recado(motivo)
        self.atualizacao.update(estado="baixando", erro="")

        def trabalho():
            try:
                self.fila.put(("atualizacao", "baixada", abrir(baixar(nova), nova)))
            except atualizacao.ErroAtualizacao as e:
                self.fila.put(("atualizacao", "falha", str(e)))
            except Exception as e:
                log.exception("Erro ao baixar a versão nova")
                self.fila.put(("atualizacao", "falha", f"O download falhou: {e}"))
        threading.Thread(target=trabalho, name="atualizacao", daemon=True).start()

    def _sobre_a_atualizacao(self, tipo, valor):
        a = self.atualizacao
        estava, a["estado"] = a["estado"], ""
        if tipo == "falha":
            a["erro"] = valor
            log.warning("Atualização: %s", valor)
        elif tipo == "achada":
            a.update(procurada=True, erro="", nova=valor if atualizacao.e_nova(valor) else None)
            self.config["atualizacao_procurada_em"] = int(time.time())
            self.config.salvar()
            log.info("Versão publicada: %s (aqui: %s)", valor["versao"], VERSAO)
        elif tipo == "baixada" and estava == "baixando":
            a.update(estado="pronta", app=valor)
        self.mudou()

    def armar_troca(self, preparar=atualizacao.preparar_troca):
        """A tela vai fechar o programa para atualizar. Guarda uma cópia do banco e deixa a troca armada.
        Devolve None, ou o motivo de não poder trocar."""
        a = self.atualizacao
        if a["estado"] != "pronta" or not a["app"]:
            return "A versão nova ainda não foi baixada."
        try:
            self.db.backup(os.path.join(caminhos.PASTA_DADOS, "antes_de_atualizar"), manter=3, automatico=True)
            preparar(a["app"])
        except Exception as e:
            log.exception("Não deu para armar a troca")
            a.update(estado="", erro=str(e))
            self.mudou()
            return str(e)
        return None

    @acao
    def abrir_atualizacao(self, procurar=False):
        if procurar:
            self.procurar_atualizacao()
        self.abrir_janela(janelas.Atualizacao(self))

    @acao
    def abrir_backup(self):
        self.abrir_janela(janelas.Backup(self))

    @acao
    def abrir_relatorios(self):
        self.abrir_janela(janelas.Relatorios(self))

    @acao
    def levar_para_o_celular(self, caminho):
        """Grava as fazendas e os animais para o aplicativo Android contar e consultar no campo."""
        self.paginas["celular"].levar(caminho)

    @acao
    def trazer_do_celular(self, caminho):
        """Importa as leituras e as contagens feitas no aplicativo Android."""
        return self.paginas["celular"].trazer(caminho)

    @acao
    def nova_fazenda(self):
        """Cadastra a fazenda sem sair da tela em que a pessoa está (o primeiro manejo, a primeira contagem)."""
        self.abrir_janela(janelas.Fazenda(self))

    @acao
    def editar_brinco(self, tag=None):
        """tag=None abre em branco para cadastrar."""
        return self.abrir_janela(janelas.FichaDoBrinco(self, tag))

    def abrir_ficha(self, animal_id):
        return self.abrir_janela(janelas.FichaDoAnimal(self, animal_id))

    # ======================= preferências =======================
    @acao
    def alternar_som(self):
        self.config["som"] = not self.config.get("som", True)
        self.config.salvar()

    @acao
    def alternar_conectar_auto(self):
        self.config["conectar_auto"] = not self.config.get("conectar_auto", True)
        self.config.salvar()

    @acao
    def alternar_debug(self):
        ligado = self.config["debug"] = not self.config.get("debug", False)
        self.config.salvar()
        registro.ativar_debug(ligado)
        if ligado:
            self.abrir_janela(janelas.Debug(self))
        else:
            self.janelas = [j for j in self.janelas if not isinstance(j, janelas.Debug)]

    def salvar_config(self):
        self.config.update(modo=self.modo, entrada_lote=self.lote, entrada_local=self.local, motivo_saida=self.motivo)
        self.config.salvar()
        self._registrar_estado()

    # ======================= recuperação após travamento =======================
    def _recuperar(self, prep):
        """Põe de volta a sessão interrompida, com o mesmo modo e as mesmas opções."""
        r = prep.interrupcao
        sid = self.sessao_id = r["sessao"]["id"]
        self.sessoes_do_uso.append(sid)
        self.modo = r["sessao"]["modo"] or "conferencia"
        if r.get("lote") is not None:
            self.lote = r["lote"]
        if r.get("local") is not None:
            self.local = r["local"]
        if r.get("motivo_saida") in estoque.MOTIVOS_SAIDA:
            self.motivo = r["motivo_saida"]
        if prep.acao_interrupcao == "retomar":
            self.db.registrar_interrupcao(sid)
        if r["ultima_leitura"] is not None:
            self.ultima_tag = r["ultima_leitura"]["tag"]
        log.warning("Sessão %s recuperada após fechamento inesperado (%s)", sid, prep.acao_interrupcao)
        self.salvar_config()

    def _registrar_estado(self):
        """Guarda o contexto atual para retomar caso o programa caia (ver inventario/recuperacao.py)."""
        recuperacao.registrar({"sessao_id": self.sessao_id, "modo": self.modo, "lote": self.lote,
                               "local": self.local, "motivo_saida": self.motivo, "ultima_tag": self.ultima_tag})

    def _resultado_inicial(self, prep):
        """Mostra o que a abertura encontrou, se não foi normal."""
        v = self._ultimo_resultado = prep.verificacao
        self.ultima_verificacao = f"Verificado ao abrir: {backup.texto_verificacao(v)}"
        if not v["ok"]:
            self.avisar("O banco de dados tem problemas. Restaure o backup mais recente em ••• → Backup.", textos.ERRO)
        elif prep.situacao_selo == "diferente":
            log.warning("O arquivo do banco mudou desde o último selo; foi verificado e está íntegro")

    # ======================= bastão =======================
    @acao
    def procurar_bastao(self):
        if self.bastao:
            self._desligando = self.conexao["estado"] == "conectado"
            self.bastao.desconectar()
            self.bastao.procurar(8)

    def conectar_bastao(self, endereco, nome):
        self.config["endereco"], self.config["nome"] = endereco, nome
        self.config.salvar()
        if self.bastao:
            self.bastao.conectar(endereco)

    @acao
    def desconectar_bastao(self):
        self._desligando = self.conexao["estado"] == "conectado"
        if self.bastao:
            self.bastao.desconectar_tudo()
        self.config.pop("endereco", None)
        self.config.salvar()

    @acao
    def apagar_guardadas(self):
        """Abre a pergunta; quem apaga é o botão dela."""
        if not self.bastao or not self.conexao["responde"]:
            raise Recado("Conecte o bastão por Bluetooth para apagar as leituras dele.")
        if not any(isinstance(j, janelas.ApagarGuardadas) for j in self.janelas):
            self.abrir_janela(janelas.ApagarGuardadas(self))

    def _sobre_as_guardadas(self, situacao, quantas):
        janela = next((j for j in self.janelas if isinstance(j, janelas.ApagarGuardadas)), None)
        if janela:
            janela.resposta(situacao, quantas)
            self.mudou()
        elif situacao in ("apagadas", "sem_confirmacao"):       # fechou a janela antes do resultado
            self.avisar(*textos.resultado_de_apagar(situacao, quantas))

    def _dispositivos_encontrados(self, lista):
        bastoes = [d for d in lista if d[3]]
        if len(bastoes) == 1 and conecta_sozinho(bastoes[0][1]):
            self.conectar_bastao(*bastoes[0][:2])
        elif lista:
            self._status("desconectado", "Escolha o bastão na lista ou procure de novo.")      # a busca acabou
            self.abrir_janela(janelas.EscolherBastao(self, lista))
        else:
            self._status("erro", "Nenhum bastão encontrado. Ligue o bastão e tente de novo.")

    def _status(self, estado, texto):
        # valem enquanto a conexão durar: não voltam a ser informados quando o cabo entra ou sai
        antes = self.conexao if estado == "conectado" else {}
        caiu = self.conexao["estado"] == "conectado" and estado in ("desconectado", "erro") and not self._desligando
        self.conexao = {"estado": estado, "texto": texto, "cabo": estado == "conectado" and "cabo" in texto,
                        "bateria": antes.get("bateria"), "sinal": antes.get("sinal", ""), "ultima": self.conexao.get("ultima", ""), "responde": antes.get("responde", False),
                        "caiu": caiu or (self.conexao.get("caiu", False) and estado != "conectado")}
        if estado != "conectado":
            self._desligando = False
        if caiu:                                # ninguém pediu: quem está no curral precisa perceber sem olhar o canto da tela
            self.avisar("O bastão desconectou. As leituras não chegam até ele voltar.", textos.ERRO)
            self.som("erro")
        self._anotar(f"[{estado}] {texto}")

    def _sobre_o_bastao(self, dados):
        if "bateria" in dados:
            self.conexao = {**self.conexao, "bateria": dados["bateria"]}
            self._anotar(f"[bateria] {dados['bateria']}%")
        if "sinal" in dados:
            self.conexao = {**self.conexao, "sinal": dados["sinal"]}
        if "versao" in dados:
            self.conexao = {**self.conexao, "responde": True}
            self._anotar(f"[versão do bastão] {dados['versao']}")
        if "hora" in dados:
            self._anotar("[hora] relógio do bastão acertado" if dados["hora"] else "[hora] o bastão não aceitou a hora")

    def _anotar(self, linha):
        self.recebido.append(f"{datetime.now():%H:%M:%S}  {linha}")
        if self.pagina == "monitor":
            self.mudou()

    def processar_fila(self):
        """Trata os eventos que as threads do bastão deixaram na fila. Devolve quantos foram.

        Um erro num evento é registrado e mostrado, mas nunca interrompe o laço: a leitura do
        bastão tem de continuar funcionando."""
        tratados = 0
        while True:
            try:
                ev = self.fila.get_nowait()
            except queue.Empty:
                return tratados + self._firmar_peso()
            tratados += 1
            try:
                self._tratar_evento(ev)
            except Exception as e:
                log.exception("Erro ao tratar o evento %r", ev)
                self.mostrar(textos.ERRO, "Erro ao gravar a leitura", detalhe=f"{e}. Leia o brinco de novo.", som="erro")

    def _firmar_peso(self):
        try:
            return self.balanca.tique()
        except Exception as e:
            log.exception("Erro ao gravar o peso da balança")
            self.mostrar(textos.ERRO, "Erro ao gravar o peso", detalhe=f"{e}. Digite o peso.", som="erro")
            return True

    def _tratar_evento(self, ev):
        if ev[0] not in ("bruto", "peso", "dados_balanca"):
            log.debug("Evento da fila do bastão: %r", ev)
        if ev[0] == "status":
            self._status(ev[1], ev[2])
        elif ev[0] == "dispositivos":
            self._status("procurando", f"{len(ev[1])} aparelho(s) encontrado(s)")
            self._dispositivos_encontrados(ev[1])
        elif ev[0] == "bruto":
            self._anotar(f"recebido: {ev[1]}")
        elif ev[0] == "tag":
            self.leitura_do_bastao(ev[1], ev[2], ev[3])
        elif ev[0] == "recusada":
            self.leitura_recusada(ev[2])
        elif ev[0] == "aparelho":
            self._sobre_o_bastao(ev[1])
        elif ev[0] == "guardadas":
            self._sobre_as_guardadas(ev[1], ev[2])
        elif ev[0] == "atualizacao":
            self._sobre_a_atualizacao(ev[1], ev[2])
        elif ev[0] == "balanca":
            self.balanca.mudou_situacao(True, ev[1], ev[2])
        elif ev[0] == "balanca_ble":
            self.balanca.mudou_situacao(False, ev[1], ev[2])
        elif ev[0] == "peso":
            self.balanca.peso_do_cabo(ev[1])
        elif ev[0] == "dados_balanca":
            self.balanca.dados_do_bluetooth(ev[1], ev[2])
        elif ev[0] == "sobre_balanca":
            self.balanca.sobre_o_aparelho(ev[1])
        elif ev[0] == "registro_balanca":
            self.balanca.anotar(ev[1])
        elif ev[0] == "balancas":
            self.balanca.encontradas(ev[1], ev[2])
        elif ev[0] == "celular":
            self.paginas["celular"].evento_bluetooth(*ev[1:])
            self.mudou()

    @acao
    def procurar_balanca(self):
        self.balanca.procurar()

    @acao
    def ligar_balanca(self):
        """Pelo botão do alto: fica ligada em todas as páginas."""
        self.balanca.segurar()

    @acao
    def desligar_balanca(self):
        self.balanca.soltar()

    @acao
    def conferir_balanca(self):
        """O peso na tela é o do visor: daqui em diante ele entra sozinho."""
        self.balanca.confiar()
        if self.pagina in PESAM:
            self.paginas[self.pagina].peso_chegou()

    @acao
    def esquecer_balanca(self):
        self.balanca.esquecer()

    @acao
    def voltar_a_digitar_o_peso(self):
        self.balanca.voltar_a_digitar()
        self.avisar("O peso da balança não entra mais sozinho. Digite o peso do visor.")

    @acao
    def ver_registro_da_balanca(self):
        self.abrir_janela(janelas.RegistroDaBalanca(self))

    # ======================= leituras =======================
    def leitura_do_bastao(self, tag, tipo, bruto):
        """Brinco lido pelo bastão: vai para a página que está na tela.

        Entrada, Saída e Conferência registram a leitura. As páginas do modo gado cuidam das delas. Nas
        outras páginas a leitura é só consulta: mostra o brinco na lista e não mexe no estoque."""
        self.conexao = {**self.conexao, "ultima": f"{datetime.now():%H:%M}"}
        graus = extrair_temperatura(bruto)
        nova = graus is not None and self.pagina != "monitor" and not self._acabou_de_ler(tag)
        painel = self.painel
        resultado = self._destinar_leitura(tag, tipo, bruto)
        if nova:
            self.db.inserir_temperatura(tag, graus)
            if self.painel is not painel:       # a leitura mudou o painel: a temperatura vai junto
                self.painel["detalhe"] = "  ·  ".join(p for p in (textos.temperatura(graus), self.painel["detalhe"]) if p)
            else:
                self.avisar(f"Temperatura: {textos.temperatura(graus)}")
        return resultado

    def _destinar_leitura(self, tag, tipo, bruto):
        self.mudou()
        if self.pagina in estoque.MODOS:
            return self.registrar_tag(tag, tipo, bruto)
        if self.pagina == "monitor" or self._repetida(tag):
            return None
        if self.janelas and self.pagina not in ("contagem", "manejo", "venda"):      # não podem perder animal
            self.som("erro")                                # há uma ficha aberta: a leitura não tem para onde ir
            return None
        if self.pagina in REBANHO:
            log.info("Rebanho: chip lido %s (página %s)", tag, self.pagina)
            return self.paginas[self.pagina].chip_lido(tag)
        if self.pagina == "inicio" and R.animal_do_brinco(self.db, tag) is not None:
            self.abrir("animais")
            return self.paginas["animais"].chip_lido(tag)
        if self.pagina not in ("brincos", "inicio"):        # Celular, Resultado, Pontos: quem está no meio de outra coisa fica onde está
            dono = R.animal_do_brinco(self.db, tag)
            self.avisar(f"Lido: {R.resumo(dono).partition(' · ')[2] if dono is not None else textos.partes(tag)['numero']}. "
                        "Nada foi gravado nesta tela.", textos.NOVO)
            self.som("novo")
            return None
        if self.pagina != "brincos":
            self.abrir("brincos")
        self.som("ok" if self.paginas["brincos"].consultar(tag) else "novo")
        return None

    def leitura_recusada(self, motivo):
        """O código de verificação não bateu: o número pode estar errado, então nada é gravado."""
        self._anotar(f"recusada: {motivo}")
        recado = "Passe o bastão de novo neste brinco. Nada foi gravado."
        ocupada = getattr(self.paginas.get(self.pagina), "esperando", None) or getattr(self.paginas.get(self.pagina), "trocando", None)
        if self.pagina in TRABALHO and not self.janelas and not ocupada:      # a pergunta do peso ou a troca continuam na tela
            self.mostrar(textos.ERRO, "Leitura com erro", detalhe=recado, som="erro")
            self.painel["titulo"] = "Leia de novo"          # grande, no lugar do número, como no aplicativo
        else:                                   # sem painel à vista
            self.avisar(f"Leitura com erro. {recado}", textos.ERRO)
            self.som("erro")

    def _repetida(self, tag):
        """O bastão às vezes manda a mesma leitura várias vezes em seguida."""
        repetida = self._acabou_de_ler(tag)
        if not repetida:
            self._ultimo_evento = (tag, time.monotonic())
        return repetida

    def _acabou_de_ler(self, tag):
        return self._ultimo_evento[0] == tag and time.monotonic() - self._ultimo_evento[1] < IGNORAR_REPETICAO_S

    def esquecer_repeticao(self):
        self._ultimo_evento = ("", 0.0)

    def registrar_digitado(self, tag, texto):
        """Leitura digitada. Diferente do bastão, que repete a mesma leitura várias vezes por segundo,
        quem digita o mesmo número duas vezes quer ver a resposta: a trava de repetição não vale aqui."""
        self.esquecer_repeticao()
        return self.registrar_tag(tag, "", f"manual: {texto}")

    def registrar_tag(self, tag, tipo, bruto):
        """Grava a leitura no modo atual e mostra o resultado. Devolve o resultado (ver estoque.py)."""
        if self._repetida(tag):
            log.debug("Brinco %s ignorado: repetição em menos de %.1f s", tag, IGNORAR_REPETICAO_S)
            return None
        modo = self._garantir_sessao()
        anterior = self.db.brinco(tag)          # para poder apagar esta leitura
        resultado, brinco = estoque.processar_leitura(self.db, self.sessao_id, tag, modo, tipo, bruto,
                                                      motivo_saida=self.motivo, lote=self.lote, local=self.local)
        self.ultima_tag = tag
        self._anotar_registro(tag, anterior)
        self._registrar_estado()
        cor, som, frase = self.texto_resultado(modo, resultado, brinco)
        detalhe = ""
        if brinco is not None:
            gravado = f"nº {brinco['numero_visual']}" if brinco["numero_visual"] and brinco["tipo"] != "visual" else ""
            detalhe = "  ·  ".join(p for p in (gravado, brinco["descricao"], brinco["lote"] and f"lote {brinco['lote']}",
                                               brinco["local"]) if p)
        self.mostrar_brinco(cor, frase, tag, detalhe, som)
        return resultado

    def _anotar_registro(self, tag, anterior):
        self.registros.append({"tag": tag, "leitura_id": self.db.ultima_leitura_id(self.sessao_id, tag),
                               "anterior": dict(anterior) if anterior is not None else None})

    def _garantir_sessao(self):
        """Abre uma sessão se não houver nenhuma neste modo. Devolve o modo atual.

        Cada modo tem sua própria sessão: a que ficou aberta em outro modo é finalizada aqui."""
        if self.sessao_id and self.sessao_da_tela() is None:
            self._encerrar_sessao()
        self.finalizada = None
        if self.sessao_id is None:
            self.sessao_id = self.db.nova_sessao(f"{textos.MODOS[self.modo][0]} {datetime.now():%d/%m/%Y %H:%M}",
                                                 modo=self.modo)
            self.sessoes_do_uso.append(self.sessao_id)
            log.info("Sessão %s criada automaticamente (%s)", self.sessao_id, self.modo)
        return self.modo

    def registrar_lote(self, tags, origem="lote"):
        """Várias leituras de uma vez, todas numa transação: ou entram todas, ou nenhuma.

        Cada brinco passa pelo mesmo processo de uma leitura, no modo atual. Devolve os resultados."""
        if not tags:
            return []
        modo = self._garantir_sessao()
        resultados, novos = [], len(self.registros)
        try:
            with self.db.transacao():
                for tag in tags:
                    anterior = self.db.brinco(tag)
                    resultados.append(estoque.processar_leitura(
                        self.db, self.sessao_id, tag, modo, "", f"{origem}: {tag}", motivo_saida=self.motivo,
                        lote=self.lote, local=self.local)[0])
                    self._anotar_registro(tag, anterior)
        except Exception:
            del self.registros[novos:]          # nada foi gravado: não há o que apagar
            raise
        self.ultima_tag = tags[-1]
        self.esquecer_repeticao()
        self._registrar_estado()
        log.info("Lote de %d brinco(s) registrado na sessão %s (%s)", len(tags), self.sessao_id, modo)
        self.som("ok")
        return resultados

    def desfazer_leituras(self, tag, ids, anterior):
        """Apaga leituras feitas agora há pouco e devolve o brinco ao estado de antes delas."""
        self.db.desfazer_leituras(ids, tag, anterior)
        self.registros = [r for r in self.registros if r["leitura_id"] not in ids]
        log.info("Leitura(s) %s do brinco %s apagada(s); brinco %s", ids, tag,
                 "removido do cadastro" if anterior is None else f"de volta a {anterior.get('status')!r}")
        self.esquecer_repeticao()
        if self.ultima_tag == tag and anterior is None:
            self.ultima_tag = None
        self._registrar_estado()
        self.mostrar_brinco(textos.ESPERA, "Leitura apagada", tag, "O brinco voltou ao que era.")

    @staticmethod
    def texto_resultado(modo, resultado, brinco):
        """(cor, som, frase) do resultado de uma leitura."""
        cor, som, frase = textos.RESULTADOS[resultado]
        if resultado == estoque.NAO_CADASTRADO and modo == "saida":
            cor, som, frase = textos.ERRO, "erro", "Não está no cadastro, nada saiu"
        if resultado == estoque.INATIVO:
            frase = f"Consta como {brinco['status']}, fora do estoque"
        return cor, som, frase

    # ======================= sessões =======================
    def sessao_da_tela(self):
        """A sessão aberta, se ela for do modo escolhido; senão None."""
        if self.sessao_id and (self.db.sessao(self.sessao_id)["modo"] or "conferencia") == self.modo:
            return self.sessao_id
        return None

    def ultima_sessao(self, modo):
        """A sessão mais recente desse modo, ou None se ainda não houve nenhuma."""
        return next((s for s in self.db.listar_sessoes() if (s["modo"] or "conferencia") == modo), None)

    def nova_sessao(self, nome, local=""):
        if self.sessao_id:
            self._encerrar_sessao()
        self.sessao_id = self.db.nova_sessao(nome, local, self.modo)
        self.sessoes_do_uso.append(self.sessao_id)
        log.info("Nova sessão %s: %r (%s)", self.sessao_id, nome, self.modo)
        self._registrar_estado()
        self.abrir(self.modo)

    def reabrir_sessao(self, sid):
        """Continua uma sessão antiga: as próximas leituras entram nela."""
        if self.sessao_id and self.sessao_id != sid:
            self._encerrar_sessao()
        self.db.reabrir_sessao(sid)
        log.info("Sessão %s reaberta", sid)
        if sid != self.sessao_id:
            self.registros = []
        self.sessao_id = sid
        if sid not in self.sessoes_do_uso:
            self.sessoes_do_uso.append(sid)
        self.modo = self.db.sessao(sid)["modo"] or "conferencia"
        self.salvar_config()
        self.abrir(self.modo)
        n = len(self.db.leituras_sessao(sid))
        self.aguardar("Sessão retomada", f"{textos.plural(n, 'brinco já lido', 'brincos já lidos')}. "
                                         "As próximas leituras entram nela.")

    def finalizar_sessao(self):
        """Fecha a sessão sem fazer pergunta. A conferência termina mostrando o que falta."""
        if not self.sessao_id:
            return
        sid = self.sessao_id
        modo = self.db.sessao(sid)["modo"] or "conferencia"
        feitos = sum(1 for l in self.db.leituras_sessao(sid) if l["resultado"] in estoque.EFEITO_DO_MODO[modo])
        ok = self._encerrar_sessao()
        self.finalizada = sid
        if modo == "conferencia" and ok:
            self.paginas["resultado"].mostrar_sessao(sid)
            self.abrir("resultado")
            return
        self.mostrar(textos.ESPERA, f"{textos.MODOS[modo][0]} finalizada", str(feitos), detalhe=textos.MODOS[modo][1])

    def _encerrar_sessao(self):
        """Fecha a sessão atual e verifica a integridade do banco. Devolve True se íntegro.

        O relatório fica no botão "Ver relatório"; quem desligou "Só emitir quando eu pedir" recebe sozinho."""
        sid = self.sessao_id
        log.info("Encerrando sessão %s", sid)
        self.db.fechar_sessao(sid)
        self.sessao_id = None
        self.registros = []
        self._registrar_estado()
        ok = self.verificar_integridade()
        if (emissao.opcao(self, "relatorio_sessao_auto") and not emissao.opcao(self, "confirmar_relatorio")
                and self.db.leituras_sessao(sid)):
            try:
                emissao.gerar_sessao(self, sid, self._ultimo_resultado)
            except Exception:
                log.exception("Falha ao gerar o relatório da sessão %s", sid)
        return ok

    def verificar_integridade(self):
        """Verifica o banco; se íntegro, grava o selo SHA-256. Avisa se houver problema."""
        resultado = self._ultimo_resultado = self.db.verificar_integridade()
        texto = backup.texto_verificacao(resultado)
        self.ultima_verificacao = f"Banco verificado em {datetime.now():%d/%m %H:%M}: {texto}"
        if resultado["ok"]:
            self.db.selar()
        else:
            log.error("Problema de integridade: %s", texto)
            self.avisar("Problema no banco de dados. Pare de usar e restaure o backup mais recente em ••• → Backup.",
                        textos.ERRO)
        return resultado["ok"]

    def banco_trocado(self):
        """Depois de restaurar um backup: o que apontava para o banco anterior deixa de valer."""
        self.sessoes_do_uso.clear()
        self.ultima_tag = None
        self.registros = []              # Cmd+Z não pode apagar, no banco restaurado, um registro do banco antigo
        self.finalizada = None
        for pagina in set(self.paginas.values()):
            pagina.banco_trocado()
        aberta = self.db.sessao_aberta()
        if aberta:
            self.db.fechar_sessao(aberta["id"])
        self.db.selar()
        self.salvar_config()
        self.abrir("conferencia" if self.pagina == "resultado" else self.pagina)

    # ======================= encerramento =======================
    def sair(self, silencioso=False, sem_backup=False):
        """Fecha o programa: backup automático, verificação, selo, relatório geral e marca de
        fechamento normal. Devolve None, ou o erro do backup, caso em que nada foi fechado.

        silencioso=True é usado quando o sistema manda encerrar (Terminal fechado, desligamento do
        Mac): fecha mesmo que o backup falhe, porque não há como esperar resposta."""
        if self._saindo:                 # segundo pedido enquanto o primeiro ainda trabalha
            return None
        self._saindo = True
        log.info("Fechando o programa%s", " (pedido do sistema)" if silencioso else "")
        try:
            if self.config.get("backup_auto") and self.config.get("pasta_backup") and not sem_backup:
                try:
                    backup.fazer(self, self.config["pasta_backup"], automatico=True)
                except Exception as e:
                    log.exception("Backup automático falhou")
                    if not silencioso:
                        self._saindo = False
                        return str(e)
            selo, resultado = None, None
            try:
                resultado = self.db.verificar_integridade()
                if resultado["ok"]:
                    selo = self.db.selar()
            except Exception:
                log.exception("Falha ao verificar/selar o banco no fechamento")
            if emissao.opcao(self, "relatorio_geral_auto") and not emissao.opcao(self, "confirmar_relatorio"):
                try:
                    emissao.gerar_geral(self, resultado, selo, abrir_depois=False if silencioso else None)
                except Exception:
                    log.exception("Falha ao gerar o relatório geral")
        except Exception:
            log.exception("Erro durante o fechamento; fechando assim mesmo")
        # nada daqui para baixo pode impedir a janela de fechar
        for passo in (self.balanca.encerrar, (lambda: self.bastao and self.bastao.encerrar()), self.paginas["celular"].encerrar, self.db.fechar, recuperacao.marcar_fechamento_normal):
            try:
                passo()
            except Exception:
                log.exception("Falha num passo do fechamento")
        log.info("Programa fechado normalmente")
        return None
