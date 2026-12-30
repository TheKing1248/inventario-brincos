"""As portas seriais em que a balança pode estar, em cada sistema. A do bastão (conversor CH340) fica de fora."""

import sys

from inventario.balanca.protocolo import VELOCIDADE

if sys.platform == "win32":
    import serial
    from serial.tools import list_ports

    from inventario.bastao.protocolo import CONVERSOR_USB

    def procurar():
        return sorted(p.device for p in list_ports.comports() if p.vid and (p.vid, p.pid) != CONVERSOR_USB)

    class Porta:
        def __init__(self, caminho):
            self._serial = serial.Serial(caminho, VELOCIDADE, write_timeout=1)
            self._serial.reset_input_buffer()

        def escrever(self, dados):
            self._serial.write(dados)

        def ler(self, espera):
            """Os bytes que chegaram; b"" se nada chegou nesse tempo; None se o cabo saiu."""
            try:
                self._serial.timeout = espera
                dados = self._serial.read(1)
                return dados + self._serial.read(self._serial.in_waiting) if dados else b""
            except (serial.SerialException, OSError):
                return None

        def fechar(self):
            self._serial.close()

else:
    import fcntl
    import glob
    import os
    import select
    import termios

    from inventario.bastao import porta_unix

    # a S3 tem USB próprio; o nome usbserial aparece com cabo conversor
    PADROES = ("/dev/cu.usbmodem*", "/dev/cu.usbserial*") if sys.platform == "darwin" else ("/dev/ttyACM*", "/dev/ttyUSB*")

    def procurar():
        do_bastao = set(porta_unix.procurar_portas())
        achadas = sorted(p for padrao in PADROES for p in glob.glob(padrao))
        if sys.platform == "darwin" and not do_bastao:
            # sem a certeza de qual é a do bastão, a de conversor não é tocada
            achadas = [p for p in achadas if "usbmodem" in p]
        return [p for p in achadas if p not in do_bastao]

    class Porta:
        def __init__(self, caminho):
            self._fd = os.open(caminho, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
            try:
                if hasattr(termios, "TIOCEXCL"):
                    fcntl.ioctl(self._fd, termios.TIOCEXCL)
                cc = termios.tcgetattr(self._fd)[6]
                cc[termios.VMIN], cc[termios.VTIME] = 1, 0
                v = getattr(termios, f"B{VELOCIDADE}")
                termios.tcsetattr(self._fd, termios.TCSANOW, [
                    termios.IGNBRK, 0, termios.CS8 | termios.CREAD | termios.CLOCAL, 0, v, v, cc])
                termios.tcflush(self._fd, termios.TCIFLUSH)
            except BaseException:
                os.close(self._fd)
                raise

        def escrever(self, dados):
            try:
                os.write(self._fd, dados)
            except OSError:                 # cheia, ou o cabo saiu: a leitura seguinte diz qual
                pass

        def ler(self, espera):
            """Os bytes que chegaram; b"" se nada chegou nesse tempo; None se o cabo saiu."""
            pronto, _, _ = select.select([self._fd], [], [], espera)
            if not pronto:
                return b""
            try:
                return os.read(self._fd, 1024) or None
            except BlockingIOError:
                return b""
            except OSError:
                return None

        def fechar(self):
            os.close(self._fd)
