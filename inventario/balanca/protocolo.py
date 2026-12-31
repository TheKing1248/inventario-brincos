"""O que a balança S3 (Datamars / Tru-Test) manda, e quando um peso pode ser usado.

Pelo cabo USB ela é uma porta serial (9600 8N1). O programa pergunta {RW} e ela responde:

    [402.5]     peso estável
    [U402.5]    ainda balançando

A resposta não diz a unidade: a balança tem de estar em kg. Fonte: o componente ACBrBAL do Projeto ACBr, testado
por eles numa S3. Aqui ainda não foi testado com a balança de verdade.
"""

import re
from collections import namedtuple

PEDIR_PESO = b"{RW}"
VELOCIDADE = 9600

VAZIA_KG = 20.0             # abaixo disto não há animal em cima
VARIACAO_KG = 2.0           # quanto o peso estável pode oscilar no mesmo animal
RESTO_MAXIMO = 64

Peso = namedtuple("Peso", "kg estavel")

_RESPOSTA = re.compile(rb"\[\s*([Uu]?)\s*(-?\d{1,5}(?:\.\d{1,3})?)\s*\]")


class MontadorDePesos:
    """Junta os pedaços que chegam da balança em pesos inteiros."""

    def __init__(self):
        self.resto = b""

    def receber(self, dados):
        self.resto += bytes(dados)
        pesos, fim = [], 0
        for achado in _RESPOSTA.finditer(self.resto):
            pesos.append(Peso(float(achado[2]), not achado[1]))
            fim = achado.end()
        self.resto = self.resto[fim:][-RESTO_MAXIMO:]
        return pesos


class Plataforma:
    """Acompanha quem está em cima da balança. Um peso serve para um animal só: depois de usado, o próximo só vale
    quando a balança esvaziar. Sem isso, o peso de um animal entraria no seguinte."""

    def __init__(self, vazia_kg=VAZIA_KG):
        self.vazia_kg = vazia_kg
        self.zerar()

    def zerar(self):
        """Esquece o que viu: a balança caiu ou foi trocada."""
        self.agora = None           # o último Peso, para mostrar
        self._usado = False
        self._anterior = None

    def perder(self):
        """Não há peso agora, mas quem está em cima continua o mesmo."""
        self.agora = self._anterior = None

    def receber(self, peso):
        """Um peso chegou. Devolve True quando já há peso firme para o animal que está em cima."""
        anterior, self.agora = self.agora, peso
        self._anterior = anterior
        if peso.kg < self.vazia_kg:
            self._usado = False
        return self.firme is not None

    @property
    def firme(self):
        """O peso, em kg, que pode ser gravado agora; None se não há. São precisos dois estáveis seguidos e iguais:
        o primeiro ainda pode ser do animal subindo."""
        a, b = self._anterior, self.agora
        if self._usado or a is None or b is None or not (a.estavel and b.estavel) or b.kg < self.vazia_kg:
            return None
        return b.kg if abs(a.kg - b.kg) <= VARIACAO_KG else None

    @property
    def usado(self):
        """O animal que está em cima já foi gravado."""
        return self._usado

    def liberar(self):
        """O animal que está em cima vai ser pesado de novo."""
        self._usado = False
        self._anterior = None

    def ocupar(self):
        """O peso de quem está em cima foi digitado: o que a balança mostra não pode ir para o próximo animal."""
        if self.agora is not None and self.agora.kg >= self.vazia_kg:
            self._usado = True

    def usar(self):
        """Pega o peso firme para um animal. Devolve None se não há."""
        kg = self.firme
        if kg is not None:
            self._usado = True
        return kg
