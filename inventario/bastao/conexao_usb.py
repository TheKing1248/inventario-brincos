"""Leitura do bastão pelo cabo USB, numa thread própria.

Pelo cabo, o bastão aparece no Mac como uma porta serial (conversor CH340), sem instalar nada. O
programa só escuta: a porta é aberta apenas para leitura e nenhum byte é enviado ao bastão.

A thread procura a porta a cada segundo. Assim basta pôr o cabo, e tirar o cabo não dá erro. Os eventos
são os mesmos do Bluetooth (ver conexao_ble.py).
"""

import fcntl
import glob
import logging
import os
import plistlib
import select
import subprocess
import termios
import threading

from inventario.bastao.protocolo import MontadorDeLinhas, eventos_da_linha

log = logging.getLogger("inventario.bastao")

PORTAS = ("/dev/cu.usbserial*", "/dev/cu.wchusbserial*")
CONVERSOR = (0x1A86, 0x7523)        # fabricante e produto do CH340 que vem no bastão
VELOCIDADE = termios.B115200
INTERVALO_PROCURA_S = 1.0
PAUSA_FIM_DE_LINHA_S = 0.5


def _portas_do_conversor(aparelhos, dentro=False):
    """As portas seriais que pertencem ao conversor do bastão, na árvore que o ioreg devolve."""
    for a in aparelhos:
        achou = (a.get("idVendor"), a.get("idProduct")) == CONVERSOR if "idVendor" in a else dentro
        if achou and a.get("IOCalloutDevice"):
            yield a["IOCalloutDevice"]
        yield from _portas_do_conversor(a.get("IORegistryEntryChildren", ()), achou)


def procurar_portas():
    """As portas em que o bastão pode estar. Outros aparelhos seriais (impressora, balança) ficam de fora."""
    candidatas = sorted(p for padrao in PORTAS for p in glob.glob(padrao))
    if not candidatas:
        return []
    try:
        saida = subprocess.run(["/usr/sbin/ioreg", "-a", "-r", "-l", "-c", "IOUSBHostDevice"],
                               capture_output=True, timeout=5, check=True).stdout
        do_bastao = set(_portas_do_conversor(plistlib.loads(saida) if saida else []))
    except (OSError, subprocess.SubprocessError, plistlib.InvalidFileException, ValueError) as e:
        log.warning("Não deu para conferir de quem são as portas seriais %s: %s", candidatas, e)
        return []
    return [p for p in candidatas if p in do_bastao]


def abrir_porta(caminho):
    """Abre a porta só para leitura, em 115200 8N1, sem controle de fluxo. Devolve o descritor."""
    fd = os.open(caminho, os.O_RDONLY | os.O_NOCTTY | os.O_NONBLOCK)
    try:
        if hasattr(termios, "TIOCEXCL"):
            fcntl.ioctl(fd, termios.TIOCEXCL)       # dois programas na mesma porta dividiriam as leituras
        cc = termios.tcgetattr(fd)[6]
        cc[termios.VMIN], cc[termios.VTIME] = 1, 0
        termios.tcsetattr(fd, termios.TCSANOW, [
            termios.IGNBRK, 0, termios.CS8 | termios.CREAD | termios.CLOCAL, 0, VELOCIDADE, VELOCIDADE, cc])
        termios.tcflush(fd, termios.TCIFLUSH)       # sobra de antes de abrir pode ser meia linha
    except BaseException:
        os.close(fd)
        raise
    return fd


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

    def _escutar(self, porta):
        fd = abrir_porta(porta)
        log.info("Bastão no cabo USB: %s", porta)
        self.fila.put(("status", "conectado", "Conectado pelo cabo USB"))
        montador = MontadorDeLinhas()
        try:
            while self._ligado.is_set() and not self._encerrado:
                pronto, _, _ = select.select([fd], [], [], PAUSA_FIM_DE_LINHA_S)
                if not pronto:
                    self._entregar(montador.descarregar())
                    if not os.path.exists(porta):
                        break
                    continue
                try:
                    dados = os.read(fd, 4096)
                except BlockingIOError:
                    continue
                except OSError as e:                # tirar o cabo com a porta aberta dá erro de leitura
                    log.debug("Porta %s fechou: %s", porta, e)
                    break
                if not dados:
                    break
                log.debug("Bytes recebidos pelo cabo: hex=%s texto=%r", dados.hex(" "), dados)
                self._entregar(montador.receber(dados))
        finally:
            os.close(fd)
            log.info("Cabo USB desconectado: %s", porta)
            self.fila.put(("status", "desconectado", "Cabo USB desconectado"))

    def _entregar(self, linhas):
        for linha in linhas:
            for evento in eventos_da_linha(linha):
                self.fila.put(evento)
