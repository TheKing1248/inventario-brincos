"""Leitura do bastão pelo cabo USB, numa thread própria.

Pelo cabo, o bastão aparece no computador como uma porta serial (conversor CH340). O programa só escuta:
nenhum byte é enviado ao bastão. Achar e abrir a porta muda em cada sistema: porta_unix.py (macOS e
Linux) e porta_windows.py.

A thread procura a porta a cada segundo. Assim basta pôr o cabo, e tirar o cabo não dá erro. Os eventos
são os mesmos do Bluetooth (ver conexao_ble.py).
"""

import logging
import sys
import threading

from inventario.bastao.protocolo import MontadorDeLinhas, eventos_da_linha

if sys.platform == "win32":
    from inventario.bastao.porta_windows import Porta, procurar_portas
else:
    from inventario.bastao.porta_unix import Porta, procurar_portas

log = logging.getLogger("inventario.bastao")

INTERVALO_PROCURA_S = 1.0
PAUSA_FIM_DE_LINHA_S = 0.5


class LeitorUSB:
    def __init__(self, fila, procurar=procurar_portas):
        self.fila = fila
        self._procurar = procurar
        self._ligado = threading.Event()
        self._acordar = threading.Event()
        self._encerrado = False
        self._thread = threading.Thread(target=self._laco, name="bastao-usb", daemon=True)
        self._thread.start()

    # ---------- chamadas feitas pela interface (thread principal); nenhuma espera ----------
    def ligar(self):
        """Passa a usar o bastão sempre que ele estiver no cabo."""
        self._ligado.set()

    def desligar(self):
        """Larga a porta e não volta a ela até ligar() ser chamado."""
        self._ligado.clear()
        self._acordar.set()

    def encerrar(self):
        self._encerrado = True
        self._ligado.set()
        self._acordar.set()

    # ---------- dentro da thread do cabo ----------
    def _laco(self):
        falhou = None                               # porta que já deu erro: avisa uma vez só
        while True:
            self._ligado.wait()
            if self._encerrado:
                return
            self._acordar.clear()
            portas = []
            try:
                portas = self._procurar()
                if portas:
                    self._escutar(portas[0])
                falhou = None
            except Exception as e:
                if falhou != portas:
                    log.exception("Falha na leitura pelo cabo USB")
                    self.fila.put(("status", "erro", f"O cabo USB está ligado, mas não deu para usá-lo: {e}"))
                falhou = portas
            self._acordar.wait(INTERVALO_PROCURA_S)

    def _escutar(self, caminho):
        porta = Porta(caminho)
        log.info("Bastão no cabo USB: %s", caminho)
        self.fila.put(("status", "conectado", "Conectado pelo cabo USB"))
        montador = MontadorDeLinhas()
        try:
            while self._ligado.is_set() and not self._encerrado:
                dados = porta.ler(PAUSA_FIM_DE_LINHA_S)
                if dados is None:
                    break
                if not dados:
                    self._entregar(montador.descarregar())
                    continue
                log.debug("Bytes recebidos pelo cabo: hex=%s texto=%r", dados.hex(" "), dados)
                self._entregar(montador.receber(dados))
        finally:
            porta.fechar()
            log.info("Cabo USB desconectado: %s", caminho)
            self.fila.put(("status", "desconectado", "Cabo USB desconectado"))

    def _entregar(self, linhas):
        for linha in linhas:
            for evento in eventos_da_linha(linha):
                self.fila.put(evento)
