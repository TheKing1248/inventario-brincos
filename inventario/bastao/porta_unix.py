"""A porta serial do cabo USB no macOS e no Linux, só com o que já vem no Python (termios)."""

import fcntl
import glob
import logging
import os
import plistlib
import select
import subprocess
import sys
import termios

from inventario.bastao.protocolo import CONVERSOR_USB, VELOCIDADE_USB

log = logging.getLogger("inventario.bastao")

PORTAS_MAC = ("/dev/cu.usbserial*", "/dev/cu.wchusbserial*")
PORTAS_LINUX = "/dev/ttyUSB*"
VELOCIDADE = getattr(termios, f"B{VELOCIDADE_USB}")


def _portas_do_conversor(aparelhos, dentro=False):
    """As portas seriais que pertencem ao conversor do bastão, na árvore que o ioreg devolve."""
    for a in aparelhos:
        achou = (a.get("idVendor"), a.get("idProduct")) == CONVERSOR_USB if "idVendor" in a else dentro
        if achou and a.get("IOCalloutDevice"):
            yield a["IOCalloutDevice"]
        yield from _portas_do_conversor(a.get("IORegistryEntryChildren", ()), achou)


def _procurar_no_mac():
    candidatas = sorted(p for padrao in PORTAS_MAC for p in glob.glob(padrao))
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


def _aparelho_no_linux(porta):
    """(fabricante, produto) do aparelho USB dono da porta, segundo o /sys; None se não for USB."""
    pasta = os.path.realpath(f"/sys/class/tty/{os.path.basename(porta)}/device")
    while len(pasta) > 1:
        try:
            with open(os.path.join(pasta, "idVendor")) as v, open(os.path.join(pasta, "idProduct")) as p:
                return int(v.read(), 16), int(p.read(), 16)
        except FileNotFoundError:
            pasta = os.path.dirname(pasta)      # a porta fica alguns níveis abaixo do aparelho
    return None


def _procurar_no_linux():
    return [p for p in sorted(glob.glob(PORTAS_LINUX)) if _aparelho_no_linux(p) == CONVERSOR_USB]


def procurar_portas():
    """As portas em que o bastão pode estar. Outros aparelhos seriais (impressora, balança) ficam de fora."""
    return _procurar_no_mac() if sys.platform == "darwin" else _procurar_no_linux()


class Porta:
    """Aberta só para leitura, em 115200 8N1, sem controle de fluxo."""

    def __init__(self, caminho):
        self.caminho = caminho
        self._fd = _abrir(caminho)

    def ler(self, espera):
        """Os bytes que chegaram; b"" se nada chegou nesse tempo; None se o cabo saiu."""
        pronto, _, _ = select.select([self._fd], [], [], espera)
        if not pronto:
            return b"" if os.path.exists(self.caminho) else None
        try:
            return os.read(self._fd, 4096) or None
        except BlockingIOError:
            return b""
        except OSError as e:                        # tirar o cabo com a porta aberta dá erro de leitura
            log.debug("Porta %s fechou: %s", self.caminho, e)
            return None

    def fechar(self):
        os.close(self._fd)


def _abrir(caminho):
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
