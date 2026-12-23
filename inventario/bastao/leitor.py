"""O bastão visto pela interface: junta o Bluetooth e o cabo USB numa fila só.

Os dois funcionam ao mesmo tempo, sem nada para escolher. Esta classe cuida do que isso traz:
    - com os dois ligados, a mesma leitura pode chegar pelos dois caminhos: só a primeira passa;
    - com o cabo funcionando, "Procurando o bastão…" do Bluetooth não aparece como se faltasse conexão.
"""

import threading
import time

from inventario.bastao.conexao_ble import LeitorBLE
from inventario.bastao.conexao_usb import LeitorUSB

MESMA_LEITURA_S = 1.5       # diferença máxima entre a chegada por um caminho e pelo outro
SEM_CONEXAO = ("status", "desconectado", "Bastão desconectado")


class _Caminho:
    """O que cada leitor enxerga como fila: entrega ao LeitorBastao dizendo por onde o evento veio."""

    def __init__(self, nome, entregar):
        self.nome, self._entregar = nome, entregar

    def put(self, evento):
        self._entregar(self.nome, evento)


class LeitorBastao:
    def __init__(self, fila, ble=LeitorBLE, usb=LeitorUSB):
        self.fila = fila
        self._trava = threading.Lock()              # os dois leitores entregam cada um da sua thread
        self._status = {"ble": SEM_CONEXAO, "usb": SEM_CONEXAO}
        self._ultima = (None, None, 0.0)            # caminho, brinco, quando
        self.ble = ble(_Caminho("ble", self._receber))
        self.usb = usb(_Caminho("usb", self._receber))

    # ---------- chamadas feitas pela interface ----------
    def ligar_cabo(self):
        self.usb.ligar()

    def procurar(self, segundos=8):
        self.usb.ligar()
        self.ble.procurar(segundos)

    def conectar(self, endereco):
        self.ble.conectar(endereco)

    def desconectar(self):
        """Larga o bastão Bluetooth. O do cabo continua."""
        self.ble.desconectar()

    def desconectar_tudo(self):
        self.usb.desligar()
        self.ble.desconectar()

    def contar_guardadas(self):
        """Só por Bluetooth: pelo cabo, o programa não envia nada ao bastão."""
        self.ble.contar_guardadas()

    def apagar_guardadas(self, confirmadas):
        self.ble.apagar_guardadas(confirmadas)

    def encerrar(self):
        self.usb.encerrar()
        self.ble.encerrar()

    # ---------- chamado pelas threads do Bluetooth e do cabo ----------
    def _receber(self, caminho, evento):
        with self._trava:
            if evento[0] == "status":
                self._mudou_status(caminho, evento)
            elif evento[0] == "dispositivos":
                self._dispositivos(evento)
            elif evento[0] in ("tag", "recusada") and self._ja_veio_pelo_outro(caminho, evento):
                return
            else:
                self.fila.put(evento)

    def _no_cabo(self):
        return self._status["usb"][1] == "conectado"

    def _mudou_status(self, caminho, evento):
        self._status[caminho] = evento
        if caminho == "ble" and self._no_cabo():
            return                                  # o cabo já está recebendo: nada muda para o usuário
        if caminho == "usb" and evento[1] == "desconectado":
            evento = self._status["ble"]            # tirou o cabo: vale a situação do Bluetooth
        elif caminho == "usb" and evento[1] == "erro" and self._status["ble"][1] == "conectado":
            return
        self.fila.put(evento)

    def _dispositivos(self, evento):
        """Com o cabo funcionando, não achar bastão no Bluetooth não é problema: não avisa nem pergunta."""
        if not self._no_cabo():
            self.fila.put(evento)
            return
        if any(provavel for _end, _nome, _rssi, provavel in evento[1]):
            self.fila.put(evento)
        self.fila.put(self._status["usb"])

    def _ja_veio_pelo_outro(self, caminho, evento):
        agora = time.monotonic()
        outro, tag, quando = self._ultima
        recente = outro not in (None, caminho) and agora - quando < MESMA_LEITURA_S
        if evento[0] == "recusada":
            return recente                          # a mesma leitura já chegou inteira pelo outro caminho
        if recente and tag == evento[1]:
            return True
        self._ultima = (caminho, evento[1], agora)
        return False
