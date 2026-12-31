"""A balança para as telas que pesam (Vender e Manejo): junta o cabo USB e o Bluetooth num peso só.

Nenhum peso duvidoso é gravado sozinho. O primeiro peso de uma balança nova espera a pessoa dizer que é o do visor. E,
se o formato do Bluetooth não é conhecido, ela digita o peso até o programa descobrir (inventario/balanca/aprendiz.py)
e ela aceitar.
"""

import collections
import logging
import time
from datetime import datetime

from inventario.balanca.aprendiz import Aprendiz, Firmeza, Regras
from inventario.balanca.conexao_ble import BalancaBLE
from inventario.balanca.conexao_usb import BalancaUSB
from inventario.balanca.protocolo import MontadorDePesos, Plataforma
from inventario.interface import janelas, textos

log = logging.getLogger("inventario.balanca")

PAGINAS = ("venda", "manejo", "pesar")
SEM_ENTENDER = 3                # mensagens sem peso até avisar que o formato não é conhecido
TIQUE_S = 0.8
CABO = "cabo"
DESLIGADA = {"estado": "desconectado", "texto": "Balança desligada"}
SEM_DADOS = {"bateria": None, "sinal": ""}


class Balanca:
    def __init__(self, app, ligar=True):
        self.app = app
        self.usb, self.ble = (BalancaUSB(app.fila), BalancaBLE(app.fila)) if ligar else (None, None)
        self.no_cabo, self.no_bluetooth = dict(DESLIGADA), dict(DESLIGADA)
        self.aparelho = dict(SEM_DADOS)         # só pelo Bluetooth
        self.plataforma = Plataforma()
        self.procurando = False
        self.segurada = False           # ligada pelo botão do alto: não desliga ao trocar de página
        self.registro = collections.deque(maxlen=800)
        self._ultima, self._vezes = "", 1
        self._aprendiz, self._firmeza = Aprendiz(), Firmeza()
        self.proposta = None
        self._zerar_mensagens()
        self._tique = 0.0
        self.regras = self._regras_guardadas()

    # ------------------------- ligar e desligar -------------------------
    def pagina_aberta(self, pagina):
        """O cabo e o Bluetooth só ficam ocupados enquanto se pesa."""
        if self.usb is None:
            return
        if self.segurada:
            return
        if pagina not in PAGINAS:
            self._desligar()
        elif self.app.pagina_anterior not in PAGINAS:
            self._ligar()

    def _ligar(self):
        self.usb.ligar()
        if self.endereco:
            self.ble.ligar(self.endereco)

    def _desligar(self):
        self.usb.desligar()
        self.ble.desligar()

    def segurar(self):
        """Liga já e deixa ligada em todas as páginas."""
        if self.usb and not self.segurada:
            self.segurada = True
            if self.app.pagina not in PAGINAS:
                self._ligar()

    def soltar(self):
        self.segurada = False
        if self.usb:
            self._desligar()

    def encerrar(self):
        if self.usb:
            self.usb.desligar()
            self.ble.encerrar()

    @property
    def endereco(self):
        return self.app.config.get("balanca_endereco", "")

    def procurar(self):
        if self.ble and not self.procurando:
            self.procurando = True
            self.segurar()
            self.ble.desligar()             # conectada, ela não aparece na busca
            self.ble.procurar()

    def encontradas(self, lista, erro):
        self.procurando = False
        if erro or not lista:
            self.app.avisar(erro or "Nenhuma balança encontrada. Ligue a S3 e tente de novo.", textos.ERRO)
            if self.endereco:
                self.ble.ligar(self.endereco)
            return
        self.app.abrir_janela(janelas.EscolherBalanca(self.app, lista))

    def conectar(self, endereco, nome):
        self.app.config.update(balanca_endereco=endereco, balanca_nome=nome)
        self.app.salvar_config()
        self.registro.clear()
        self.anotar(f"balança: {nome}")
        self.regras = self._regras_guardadas()
        if self.ble:
            self.ble.ligar(endereco)

    def esquecer(self):
        """Não usar mais esta balança pelo Bluetooth."""
        self.app.config.pop("balanca_endereco", None)
        self.app.salvar_config()
        if self.ble:
            self.ble.desligar()

    # ------------------------- confiança e formato, por balança -------------------------
    @property
    def _qual(self):
        return CABO if self.no_cabo["estado"] == "conectado" else self.endereco

    @property
    def confiada(self):
        return self._qual in self.app.config.get("balancas_conferidas", [])

    def confiar(self):
        """A pessoa viu no programa o mesmo peso do visor."""
        if self._qual and not self.confiada:
            self.app.config["balancas_conferidas"] = [*self.app.config.get("balancas_conferidas", []), self._qual]
            self.app.salvar_config()

    def _regras_guardadas(self):
        return Regras.abrir(self.app.config.get("balancas_formato", {}).get(self.endereco))

    def aceitar(self):
        if self.proposta is None:
            return
        self.regras, self.proposta = self.proposta, None
        self.app.config["balancas_formato"] = {**self.app.config.get("balancas_formato", {}), self.endereco: self.regras.guardar()}
        self.anotar(f"formato aceito: {self.regras.guardar()}")
        self.confiar()
        self.app.salvar_config()
        self._firmeza.zerar()

    def recusar(self):
        self.proposta = None
        self._aprendiz.zerar()

    def voltar_a_digitar(self):
        """O peso veio errado: esquece o formato e a confiança, e aprende de novo."""
        config = self.app.config
        config["balancas_formato"] = {k: v for k, v in config.get("balancas_formato", {}).items() if k != self.endereco}
        config["balancas_conferidas"] = [b for b in config.get("balancas_conferidas", []) if b != self._qual]
        self.app.salvar_config()
        self.regras = None
        self.anotar("formato esquecido")
        self._zerar_mensagens()

    # ------------------------- o que chega -------------------------
    def _zerar_mensagens(self):
        self.plataforma.zerar()
        self._firmeza.zerar()
        self._aprendiz.zerar()
        self._montadores = collections.defaultdict(MontadorDePesos)
        self._mensagens = 0
        self.proposta = None

    @property
    def situacao(self):
        """O cabo vale mais que o Bluetooth; sem nenhum dos dois, conta o que está sendo tentado."""
        if self.no_cabo["estado"] == "conectado":
            return self.no_cabo
        return self.no_bluetooth if self.endereco else self.no_cabo

    @property
    def conectada(self):
        return self.situacao["estado"] == "conectado"

    def mudou_situacao(self, no_cabo, estado, texto):
        antes = self.situacao["estado"] == "conectado"
        nova = {"estado": estado, "texto": texto}
        if no_cabo:
            trocou, self.no_cabo = self.no_cabo["estado"] != estado, nova
        else:
            trocou, self.no_bluetooth = self.no_bluetooth["estado"] != estado, nova
            if trocou:
                self.aparelho = dict(SEM_DADOS)
            self.anotar(texto)
        if trocou and (antes or self.conectada):
            self._zerar_mensagens()
        if antes and not self.conectada and self.app.pagina in PAGINAS and estado != "desconectado":
            self.app.avisar("A balança desconectou. Digite o peso ou confira a balança.", textos.ERRO)
            self.app.som("erro")

    def sobre_o_aparelho(self, dados):
        if self.no_bluetooth["estado"] == "conectado":
            self.aparelho = {**self.aparelho, **dados}
            if "bateria" in dados:
                self.anotar(f"bateria {dados['bateria']}%")

    def peso_do_cabo(self, peso):
        if self.no_cabo["estado"] != "conectado":
            self.mudou_situacao(True, "conectado", "Balança no cabo USB")
        self._pesou(peso)

    def dados_do_bluetooth(self, canal, dados):
        self.anotar(f"{canal} {dados.hex(' ').upper()} |{''.join(chr(b) if 32 <= b <= 126 else '.' for b in dados)}|")
        if self.no_cabo["estado"] == "conectado":
            return
        self._mensagens += 1
        if self.regras is None:
            self._aprendiz.receber(canal, dados)
            for peso in self._montadores[canal].receber(dados):
                self._pesou(peso)
        elif self.regras.le(canal):
            kg = self.regras.ler(canal, dados)
            if kg is None:                  # não se entende: o peso de antes já não vale
                self._firmeza.zerar()
                self.plataforma.perder()
            else:
                self._pesou(self._firmeza.receber(kg))

    def tique(self):
        """Chamado o tempo todo pela interface. A balança pode só avisar quando o peso muda, e parada ele firma."""
        agora = time.monotonic()
        if self.regras is None or agora - self._tique < TIQUE_S or not self.conectada:
            return False
        self._tique = agora
        peso = self._firmeza.de_novo()
        if peso is None or self._qual == CABO:
            return False
        self._pesou(peso)
        return True

    def _pesou(self, peso):
        self.plataforma.receber(peso)
        if self.app.pagina in PAGINAS:
            self.app.paginas[self.app.pagina].peso_chegou()

    # ------------------------- o que as páginas usam -------------------------
    @property
    def firme(self):
        """O peso que pode ser gravado sozinho agora, ou None."""
        return self.plataforma.firme if self.confiada else None

    def digitado(self, kg):
        """O peso de quem está em cima foi digitado: ensina o formato e não pode ir para o próximo animal."""
        self.plataforma.ocupar()
        if self.no_bluetooth["estado"] != "conectado" or self._qual == CABO:
            return
        self.anotar(f"DIGITADO {kg} kg")
        if self.regras is None and self.plataforma.agora is None:
            self.proposta = self._aprendiz.digitado(float(kg))
            if self.proposta:
                self.anotar(f"formato proposto: {self.proposta.guardar()}")
                self.app.abrir_janela(janelas.FormatoDaBalanca(self.app, list(self._aprendiz.provas)))

    def estado(self):
        p = self.plataforma.agora
        return {**self.situacao, **(SEM_DADOS if self._qual == CABO else self.aparelho), "cabo": self._qual == CABO, "procurando": self.procurando, "kg": textos.em_kg(p.kg) if p else "", "estavel": bool(p and p.estavel),
                "usado": self.plataforma.usado, "vazia": p is None or p.kg < self.plataforma.vazia_kg,
                "aprendendo": self.conectada and p is None and self._mensagens >= SEM_ENTENDER,
                "conferir": self.plataforma.firme is not None and not self.confiada,
                "bluetooth": bool(self.endereco), "registro": bool(self.registro), "aprendida": self.regras is not None}

    def anotar(self, linha):
        """O registro para descobrir o formato. Mensagens iguais seguidas viram uma só, contada."""
        if linha == self._ultima and self.registro:
            self._vezes += 1
            self.registro[-1] = f"{self.registro[-1].partition('  ×')[0]}  ×{self._vezes} vezes"
            return
        self._ultima, self._vezes = linha, 1
        self.registro.append(f"{datetime.now():%H:%M:%S} {linha}")
