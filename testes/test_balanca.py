"""A balança S3: o texto que ela manda, o peso de cada animal e o cabo, com uma balança simulada."""

import os
import queue
import sys
import threading
import time
import unittest
from decimal import Decimal

from inventario import preco as P
from inventario.balanca.conexao_usb import BalancaUSB
from inventario.balanca.protocolo import MontadorDePesos, Peso, Plataforma


class Protocolo(unittest.TestCase):
    def test_estavel_e_balancando(self):
        self.assertEqual(MontadorDePesos().receber(b"[U401.0]\r\n[402.5]\r\n"), [Peso(401.0, False), Peso(402.5, True)])

    def test_resposta_em_pedacos(self):
        m = MontadorDePesos()
        self.assertEqual(m.receber(b"[40"), [])
        self.assertEqual(m.receber(b"2.5]"), [Peso(402.5, True)])

    def test_lixo_e_erro_nao_viram_peso(self):
        m = MontadorDePesos()
        self.assertEqual(m.receber(b"(14)^[abc]402.5" + b"x" * 500), [])
        self.assertLessEqual(len(m.resto), 64)
        self.assertEqual(m.receber(b"[-1.5]"), [Peso(-1.5, True)])


class UmPesoPorAnimal(unittest.TestCase):
    def por(self, p, *pesos):
        for kg, estavel in pesos:
            p.receber(Peso(kg, estavel))
        return p.firme

    def test_so_vale_estavel_e_repetido(self):
        p = Plataforma()
        self.assertIsNone(self.por(p, (0, True), (300, False), (402, True)))
        self.assertEqual(self.por(p, (402.5, True)), 402.5)

    def test_o_mesmo_peso_nao_serve_para_dois(self):
        p = Plataforma()
        self.por(p, (402, True), (402, True))
        self.assertEqual(p.usar(), 402)
        self.assertIsNone(self.por(p, (402, True), (402, True)))
        self.assertIsNone(p.usar())
        self.assertEqual(self.por(p, (3, True), (380, True), (380, True)), 380)

    def test_balanca_vazia_nao_e_peso(self):
        self.assertIsNone(self.por(Plataforma(), (0, True), (0, True)))

    def test_entrou_outro_com_um_ainda_em_cima(self):
        p = Plataforma()
        self.assertIsNone(self.por(p, (400, True), (790, True)))


@unittest.skipIf(sys.platform == "win32", "usa um terminal falso do Unix")
class PeloCabo(unittest.TestCase):
    def test_pergunta_e_recebe(self):
        import pty
        from inventario.balanca.portas import Porta
        mestre, escravo = pty.openpty()
        pedidos = []

        def balanca():
            while True:
                try:
                    dado = os.read(mestre, 64)
                except OSError:
                    return
                pedidos.append(dado)
                os.write(mestre, b"[402.5]\r\n")

        threading.Thread(target=balanca, daemon=True).start()
        fila = queue.Queue()
        b = BalancaUSB(fila, procurar=lambda: [os.ttyname(escravo)], abrir=Porta)
        b.ligar()
        try:
            self.assertEqual(fila.get(timeout=5)[:2], ("balanca", "conectado"))
            self.assertEqual(fila.get(timeout=5), ("peso", Peso(402.5, True)))
        finally:
            b.desligar()
        self.assertEqual(set(b"".join(pedidos).replace(b"{RW}", b"")), set())
        fim = time.monotonic() + 5
        while fila.get(timeout=5)[:2] != ("balanca", "desconectado"):
            self.assertLess(time.monotonic(), fim)

    def test_porta_que_nao_responde_nao_e_balanca(self):
        class Muda:
            def __init__(self, _): pass
            def escrever(self, _): pass
            def ler(self, _): return None
            def fechar(self): pass
        fila = queue.Queue()
        b = BalancaUSB(fila, procurar=lambda: ["x"], abrir=Muda)
        b.ligar()
        self.assertEqual(fila.get(timeout=5)[:2], ("balanca", "procurando"))
        b.desligar()


class Conta(unittest.TestCase):
    def test_arroba(self):
        p = P.ler(P.ARROBA, "320,00", "50%")
        self.assertEqual(P.valor(p, "450"), 480000)         # 450 kg × 50% ÷ 15 = 15 @
        self.assertEqual(P.descrever(p), "R$ 320,00 por arroba, rendimento 50%")

    def test_kg_e_cabeca(self):
        self.assertEqual(P.valor(P.ler(P.KG, "10,55"), "402,5"), 424638)    # 4246,375 arredonda para cima
        self.assertEqual(P.valor(P.ler(P.CABECA, "R$ 3.500"), "1"), 350000)

    def test_vai_e_volta(self):
        for p in (P.ler(P.ARROBA, "320", "52,5"), P.ler(P.KG, "10,5"), P.ler(P.CABECA, "3500")):
            self.assertEqual(P.abrir(P.guardar(p)), p)
        self.assertEqual(P.guardar(P.ler(P.ARROBA, "320", "50")), "arroba:32000:50")
        self.assertIsNone(P.abrir(""))

    def test_recusa(self):
        for tipo, texto, r in ((P.KG, "abc", ""), (P.KG, "0", ""), (P.ARROBA, "320", "90"), ("x", "1", ""), (P.KG, "-5", "")):
            with self.assertRaises(P.ErroPreco):
                P.ler(tipo, texto, r)
        with self.assertRaises(P.ErroPreco):
            P.abrir("arroba:1")

    def test_reais(self):
        self.assertEqual(P.reais(132050), "R$ 1.320,50")
        self.assertEqual(P.arrobas("450", Decimal(50)), 15)


if __name__ == "__main__":
    unittest.main()
