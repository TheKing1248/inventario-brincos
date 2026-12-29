"""A porta serial do cabo USB no Windows (COM3, COM4...), pela biblioteca pyserial.

Precisa do driver CH340, que o Windows costuma instalar sozinho quando o cabo é ligado.
"""

import logging

import serial
from serial.tools import list_ports

from inventario.bastao.protocolo import CONVERSOR_USB, VELOCIDADE_USB

log = logging.getLogger("inventario.bastao")


def procurar_portas():
    """As portas em que o bastão pode estar. Outros aparelhos seriais (impressora, balança) ficam de fora."""
    return sorted(p.device for p in list_ports.comports() if (p.vid, p.pid) == CONVERSOR_USB)


class Porta:
    """Aberta em 115200 8N1, sem controle de fluxo. O programa só lê: nenhum byte é enviado."""

    def __init__(self, caminho):
        self.caminho = caminho
        self._serial = serial.Serial(caminho, VELOCIDADE_USB)
        self._serial.reset_input_buffer()       # sobra de antes de abrir pode ser meia linha

    def ler(self, espera):
        """Os bytes que chegaram; b"" se nada chegou nesse tempo; None se o cabo saiu."""
        try:
            self._serial.timeout = espera
            dados = self._serial.read(1)
            return dados + self._serial.read(self._serial.in_waiting) if dados else b""
        except (serial.SerialException, OSError) as e:     # tirar o cabo com a porta aberta dá erro de leitura
            log.debug("Porta %s fechou: %s", self.caminho, e)
            return None

    def fechar(self):
        self._serial.close()
