"""Leitura pelo cabo USB, com uma porta serial de mentira (pty), e a junção do cabo com o Bluetooth."""

import os
import plistlib
import queue
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import testes  # noqa: F401
from inventario.bastao import conexao_usb as U
from inventario.bastao.leitor import LeitorBastao

WINDOWS = sys.platform == "win32"
if WINDOWS:
    from inventario.bastao import porta_windows as P
else:
    import termios
    from inventario.bastao import porta_unix as P

LINHA = "UFDXB    901 025000195597*BBC5"
DO_CABO = (LINHA + "\r\r\nERROR\r\n").encode()          # exatamente como o bastão real manda
TAG = ("tag", "901025000195597", "FDXB", LINHA)
RUIM = ("recusada", "x", "motivo")


@unittest.skipIf(WINDOWS, "a porta de mentira (pty) não existe no Windows")
class TestLeitorUSB(unittest.TestCase):
    def setUp(self):
        self.fila = queue.Queue()
        self.portas = []
        mock.patch.object(U, "INTERVALO_PROCURA_S", 0.02).start()
        self.addCleanup(mock.patch.stopall)
        self.leitor = U.LeitorUSB(self.fila, procurar=lambda: list(self.portas))
        self.addCleanup(self._fim)

    def _fim(self):
        self.leitor.encerrar()
        self.leitor._thread.join(3)
        self.assertFalse(self.leitor._thread.is_alive())

    def por_o_cabo(self):
        self.mestre, escravo = os.openpty()
        self.portas[:] = [os.ttyname(escravo)]
        self.addCleanup(lambda: os.close(escravo))
        self.assertEqual(self.proximo(), ("status", "conectado", "Conectado pelo cabo USB"))
        return escravo

    def proximo(self):
        return self.fila.get(timeout=3)

    def test_le_recusa_e_percebe_o_cabo_saindo(self):
        self.leitor.ligar()
        escravo = self.por_o_cabo()
        self.assertEqual(termios.tcgetattr(escravo)[4], termios.B115200)
        os.write(self.mestre, DO_CABO[:11])
        os.write(self.mestre, DO_CABO[11:])
        self.assertEqual([self.proximo() for _ in range(3)], [("bruto", LINHA), TAG, ("bruto", "ERROR")])
        os.write(self.mestre, DO_CABO.replace(b"195597", b"195697"))
        self.assertEqual([self.proximo()[0] for _ in range(3)], ["bruto", "recusada", "bruto"])
        os.set_blocking(self.mestre, False)
        with self.assertRaises(BlockingIOError, msg="o programa não pode enviar nada ao bastão"):
            os.read(self.mestre, 1)
        self.portas.clear()
        os.close(self.mestre)
        self.assertEqual(self.proximo()[1], "desconectado")

    def test_so_usa_o_cabo_depois_de_ligar_e_larga_ao_desligar(self):
        mestre, escravo = os.openpty()
        self.addCleanup(lambda: (os.close(mestre), os.close(escravo)))
        self.portas[:] = [os.ttyname(escravo)]
        with self.assertRaises(queue.Empty):
            self.fila.get(timeout=0.2)
        self.leitor.ligar()
        self.assertEqual(self.proximo()[1], "conectado")
        self.leitor.desligar()
        self.assertEqual(self.proximo()[1], "desconectado")
        with self.assertRaises(queue.Empty):
            self.fila.get(timeout=0.2)

    def test_porta_que_nao_abre_avisa_uma_vez_so(self):
        self.portas[:] = ["/dev/nao-existe"]
        self.leitor.ligar()
        self.assertEqual(self.proximo()[:2], ("status", "erro"))
        with self.assertRaises(queue.Empty):
            self.fila.get(timeout=0.2)


@unittest.skipIf(WINDOWS, "só no macOS e no Linux")
class TestProcurarPortas(unittest.TestCase):
    BASTAO, OUTRO = "/dev/cu.usbserial-120", "/dev/cu.usbserial-9"

    def procurar(self, arvore):
        saida = mock.Mock(stdout=plistlib.dumps(arvore) if arvore is not None else b"")
        with mock.patch.object(P.glob, "glob", side_effect=[[self.OUTRO, self.BASTAO], []]), \
                mock.patch.object(P.subprocess, "run", return_value=saida):
            return P._procurar_no_mac()

    @staticmethod
    def aparelho(produto, porta):
        serial = {"IORegistryEntryChildren": [{"IOCalloutDevice": porta}]}
        return {"idVendor": 0x1A86, "idProduct": produto, "IORegistryEntryChildren": [serial]}

    def test_so_a_porta_do_conversor_do_bastao(self):
        dois = [self.aparelho(0x7523, self.BASTAO), self.aparelho(0x0001, self.OUTRO)]
        self.assertEqual(self.procurar(dois), [self.BASTAO])
        hub = [{"idVendor": 5, "idProduct": 5, "IORegistryEntryChildren": dois}]
        self.assertEqual(self.procurar(hub), [self.BASTAO])
        self.assertEqual(self.procurar([]), [])
        self.assertEqual(self.procurar(None), [])

    def test_sem_conseguir_conferir_nao_abre_porta_nenhuma(self):
        with mock.patch.object(P.glob, "glob", side_effect=[[self.OUTRO], []]), \
                mock.patch.object(P.subprocess, "run", side_effect=subprocess.TimeoutExpired("ioreg", 5)):
            self.assertEqual(P._procurar_no_mac(), [])


    def test_no_linux_so_a_porta_do_conversor_do_bastao(self):
        raiz = os.path.realpath(tempfile.mkdtemp())
        for nome, produto in (("ttyUSB0", "7523"), ("ttyUSB1", "0001")):
            aparelho = os.path.join(raiz, "usb", nome + "-aparelho")
            os.makedirs(os.path.join(aparelho, "1-1:1.0", nome))
            os.makedirs(os.path.join(raiz, "tty", nome))
            os.symlink(os.path.join(aparelho, "1-1:1.0", nome), os.path.join(raiz, "tty", nome, "device"))
            for arquivo, valor in (("idVendor", "1a86"), ("idProduct", produto)):
                with open(os.path.join(aparelho, arquivo), "w") as f:
                    f.write(valor + "\n")
        realpath = os.path.realpath
        with mock.patch.object(P.glob, "glob", return_value=["/dev/ttyUSB1", "/dev/ttyUSB0", "/dev/ttyUSB9"]), \
                mock.patch.object(P.os.path, "realpath",
                                  side_effect=lambda c: realpath(c.replace("/sys/class/tty", raiz + "/tty"))):
            self.assertEqual(P._procurar_no_linux(), ["/dev/ttyUSB0"])


@unittest.skipUnless(WINDOWS, "só no Windows")
class TestPortaWindows(unittest.TestCase):
    """O leitor inteiro, com a biblioteca da porta serial de mentira."""

    def test_so_a_porta_do_conversor_do_bastao(self):
        portas = [mock.Mock(device=d, vid=v, pid=p) for d, v, p in
                  (("COM1", None, None), ("COM9", 0x1A86, 0x0001), ("COM4", 0x1A86, 0x7523))]
        with mock.patch.object(P.list_ports, "comports", return_value=portas):
            self.assertEqual(P.procurar_portas(), ["COM4"])

    def test_le_e_percebe_o_cabo_saindo(self):
        fila, chegou = queue.Queue(), bytearray(DO_CABO)

        def ler(n):
            if not chegou:
                raise P.serial.SerialException("cabo fora")
            parte = bytes(chegou[:n])
            del chegou[:n]
            return parte
        porta = mock.Mock(read=ler)
        type(porta).in_waiting = mock.PropertyMock(side_effect=lambda: min(len(chegou), 7))
        with mock.patch.object(P.serial, "Serial", return_value=porta):
            leitor = U.LeitorUSB(fila, procurar=lambda: ["COM4"])
            leitor.ligar()
            eventos = [fila.get(timeout=3) for _ in range(5)]
            leitor.encerrar()
            leitor._thread.join(3)
        self.assertEqual(eventos[0], ("status", "conectado", "Conectado pelo cabo USB"))
        self.assertEqual(eventos[1:4], [("bruto", LINHA), TAG, ("bruto", "ERROR")])
        self.assertEqual(eventos[4][1], "desconectado")
        porta.write.assert_not_called()
        porta.close.assert_called()


class TestLeitorBastao(unittest.TestCase):
    CONECTADO_USB = ("status", "conectado", "Conectado pelo cabo USB")
    CONECTADO_BLE = ("status", "conectado", "Conectado: RFID_UART")
    PROCURANDO = ("status", "procurando", "Procurando o bastão…")

    def setUp(self):
        self.fila = queue.Queue()
        self.b = LeitorBastao(self.fila, ble=mock.Mock(), usb=mock.Mock())

    def manda(self, caminho, *eventos):
        for e in eventos:
            self.b._receber(caminho, e)
        saiu = []
        while not self.fila.empty():
            saiu.append(self.fila.get())
        return saiu

    def test_mesma_leitura_pelos_dois_caminhos_vale_uma(self):
        self.assertEqual(self.manda("usb", TAG), [TAG])
        self.assertEqual(self.manda("ble", TAG), [])
        self.assertEqual(self.manda("ble", RUIM), [], "a mesma leitura já chegou inteira pelo cabo")
        outra = ("tag", "901025000000001", "FDXB", "y")
        self.assertEqual(self.manda("ble", outra), [outra])
        self.assertEqual(self.manda("ble", RUIM), [RUIM])

    def test_repeticao_no_mesmo_caminho_passa(self):
        self.assertEqual(self.manda("usb", TAG, TAG), [TAG, TAG], "quem trata a repetição é a tela")

    def test_bluetooth_procurando_nao_esconde_o_cabo(self):
        self.assertEqual(self.manda("ble", self.PROCURANDO), [self.PROCURANDO])
        self.assertEqual(self.manda("usb", self.CONECTADO_USB), [self.CONECTADO_USB])
        self.assertEqual(self.manda("ble", self.PROCURANDO, self.CONECTADO_BLE), [])
        self.assertEqual(self.manda("usb", ("status", "desconectado", "Cabo USB desconectado")), [self.CONECTADO_BLE])

    def test_erro_do_cabo_nao_esconde_o_bluetooth(self):
        erro = ("status", "erro", "cabo")
        self.assertEqual(self.manda("usb", erro), [erro])
        self.manda("ble", self.CONECTADO_BLE)
        self.assertEqual(self.manda("usb", erro), [])

    def test_busca_sem_resultado_nao_incomoda_quem_usa_o_cabo(self):
        nada, um = ("dispositivos", [("a", "TV", -50, False)]), ("dispositivos", [("b", "RFID_UART", -50, True)])
        self.assertEqual(self.manda("ble", nada), [nada])
        self.manda("usb", self.CONECTADO_USB)
        self.assertEqual(self.manda("ble", nada), [self.CONECTADO_USB])
        self.assertEqual(self.manda("ble", um), [um, self.CONECTADO_USB])

    def test_desconectar_larga_so_o_bluetooth_e_desconectar_tudo_larga_os_dois(self):
        self.b.desconectar()
        self.b.usb.desligar.assert_not_called()
        self.b.desconectar_tudo()
        self.b.usb.desligar.assert_called_once()
        self.b.procurar()
        self.b.usb.ligar.assert_called_once()


if __name__ == "__main__":
    unittest.main()
