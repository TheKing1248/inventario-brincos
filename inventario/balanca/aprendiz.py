"""Descobre, pelos pesos que a pessoa digita, como a balança escreve o peso no Bluetooth.

O fabricante não publica o formato. Enquanto ele não é conhecido, a pessoa lê o visor e digita o peso, e o programa
procura nas mensagens da balança o lugar que explica o que foi digitado. Uma regra só é proposta quando explica três
pesos bem diferentes, e quem a põe para valer é a pessoa. São as mesmas regras de ScaleLearner.kt, no app; o texto
guardado ("canal|jeito|posição|divisor") também é o mesmo.
"""

import math
import re
import struct
import time
from collections import deque, namedtuple

from inventario.balanca.protocolo import Peso

IGUAL_KG = 0.5              # diferença aceita entre o digitado e o lido
MINIMO_KG = 20.0
MAXIMO_KG = 3000.0
LONGE_KG = 5.0              # três animais de peso parecido não provam nada
PROVAS = 3
AMOSTRAS = 12
MAIOR_POSICAO = 40          # uma mensagem comprida não é só um peso: procurar nela toda levaria a coincidências
BALANCO_KG = 1.0
PARADO_S = 2.0

INTEIROS = ("u2l", "u2b", "i3l", "i3b", "i4l", "i4b")
REAIS = ("f4l", "f4b")
TEXTO = "txt"
DIVISORES = (1, 2, 5, 10, 20, 100, 200, 1000)

_NUMERO = re.compile(r"-?[0-9]+(?:[.,][0-9]+)?")


class Regra(namedtuple("Regra", "canal jeito posicao divisor")):
    __slots__ = ()

    def ler(self, dados):
        """O peso em kg, ou None se a mensagem não tem um neste lugar."""
        bruto = self._texto(dados) if self.jeito == TEXTO else self._binario(dados)
        if bruto is None or not math.isfinite(bruto):
            return None
        kg = bruto / self.divisor
        return kg if abs(kg) <= MAXIMO_KG else None

    def _texto(self, dados):
        if any(not 32 <= b <= 126 and b not in (9, 10, 13) for b in dados):
            return None
        numeros = _NUMERO.findall(dados.decode("ascii"))
        return float(numeros[self.posicao].replace(",", ".")) if self.posicao < len(numeros) else None

    def _binario(self, dados):
        tamanho, ordem = int(self.jeito[1]), "little" if self.jeito[2] == "l" else "big"
        pedaco = dados[self.posicao:self.posicao + tamanho]
        if len(pedaco) < tamanho:
            return None
        if self.jeito[0] == "f":
            return struct.unpack("<f" if ordem == "little" else ">f", pedaco)[0]
        return float(int.from_bytes(pedaco, ordem, signed=self.jeito[0] == "i"))


def _todas(canal, dados):
    for posicao in range(min(len(dados), MAIOR_POSICAO)):
        for jeito in INTEIROS:
            for divisor in DIVISORES:
                yield Regra(canal, jeito, posicao, divisor)
        for jeito in REAIS:
            yield Regra(canal, jeito, posicao, 1)
        for divisor in (1, 10, 100):
            yield Regra(canal, TEXTO, posicao, divisor)


class Regras:
    """As regras que explicam a balança. Onde duas discordam não há peso: nenhuma das duas está provada."""

    def __init__(self, regras):
        self.regras = list(regras)

    def guardar(self):
        return ";".join("|".join(map(str, r)) for r in self.regras)

    @classmethod
    def abrir(cls, texto):
        regras = []
        for parte in str(texto or "").split(";"):
            campos = parte.split("|")
            if (len(campos) == 4 and campos[1] in INTEIROS + REAIS + (TEXTO,) and campos[2].isdecimal()
                    and campos[3].isdecimal() and int(campos[3])):
                regras.append(Regra(campos[0], campos[1], int(campos[2]), int(campos[3])))
        return cls(regras) if regras else None

    def le(self, canal):
        return any(r.canal == canal for r in self.regras)

    def ler(self, canal, dados):
        valores = [v for v in (r.ler(dados) for r in self.regras if r.canal == canal) if v is not None]
        if not valores or any(abs(v - valores[0]) > IGUAL_KG for v in valores):
            return None
        return math.floor(valores[0] * 10 + 0.5) / 10


class Aprendiz:
    def __init__(self):
        self.zerar()

    def zerar(self):
        self._agora, self._amostras = {}, deque(maxlen=AMOSTRAS)
        self.provas = []            # os pesos digitados que a proposta explica, para mostrar a quem decide

    def receber(self, canal, dados):
        self._agora[canal] = bytes(dados)

    def digitado(self, kg):
        """A pessoa digitou o que o visor mostra. Devolve as Regras, quando já dá para propor."""
        if not self._agora or kg < MINIMO_KG:
            return None
        self._amostras.append((dict(self._agora), float(kg)))
        explicam = []
        for canal, dados in self._agora.items():
            for regra in _todas(canal, dados):
                kgs = [k for visto, k in self._amostras if canal in visto and _igual(regra.ler(visto[canal]), k)]
                if len(kgs) * 3 >= len(self._amostras) * 2 and _diferentes(kgs) >= PROVAS:
                    explicam.append((regra, kgs))
        if not explicam:
            return None
        melhor, provas = max(explicam, key=lambda e: len(e[1]))
        self.provas = list(dict.fromkeys(provas))
        return Regras(r for r, kgs in explicam if len(kgs) == len(provas) and r.canal == melhor.canal)


def _igual(lido, digitado):
    return lido is not None and abs(lido - digitado) <= IGUAL_KG


def _diferentes(kgs):
    quantos, ultimo = 0, -1000.0
    for kg in sorted(kgs):
        if kg - ultimo >= LONGE_KG:
            quantos, ultimo = quantos + 1, kg
    return quantos


class Firmeza:
    """O formato descoberto não diz se o peso está firme: firme é o que não muda por dois segundos."""

    def __init__(self, relogio=time.monotonic):
        self._relogio = relogio
        self.zerar()

    def zerar(self):
        self._inicio = self._ultimo = None
        self._desde = 0.0

    def receber(self, kg):
        if self._inicio is None or abs(kg - self._inicio) > BALANCO_KG:
            self._inicio, self._desde = kg, self._relogio()
        self._ultimo = kg
        return self.de_novo()

    def de_novo(self):
        """A balança pode só avisar quando o peso muda: calada, ela continua com o último."""
        return None if self._ultimo is None else Peso(self._ultimo, self._relogio() - self._desde >= PARADO_S)
