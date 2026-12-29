"""Bastão simulado: quadros do CT Data Helper e respostas (sem Bluetooth)."""

import os
import sys
import unittest
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                "ferramentas"))

from simulador_bastao import BastaoSimulado, crc16, quadro    # noqa: E402


class TesteSimulador(unittest.TestCase):
    def setUp(self):
        self.bastao = BastaoSimulado()

    def test_acerta_data_e_hora(self):
        pacote = bytes.fromhex("0AFF08201A0C160E1E0067")
        descricao, resposta = self.bastao.receber(pacote)
        self.assertEqual(self.bastao.hora, datetime(2026, 12, 22, 14, 30))
        self.assertIn("22/12/2026 14:30:00", descricao)
        self.assertEqual(resposta, bytes.fromhex("0B000200F3"))

    def test_quadros_lidos_no_aplicativo(self):
        for comando, texto in ((0x22, "0AFF0222D3"), (0x25, "0AFF0225D0"), (0x40, "0AFF0240B5"),
                               (0x42, "0AFF0242B3"), (0x90, "0AFF029065")):
            self.assertEqual(quadro(comando), bytes.fromhex(texto))
        self.assertEqual(quadro(0x23, b"\0\0\1\1"), bytes.fromhex("0AFF062300000101CC"))

    def test_recusa_quadro_estragado_ou_data_invalida(self):
        for texto in ("0AFF08201A0C160E1E0068", "0AFF0325D0", "0102", ""):
            descricao, resposta = self.bastao.receber(bytes.fromhex(texto))
            self.assertIsNone(resposta)
            self.assertIn("desconhecido", descricao)
        self.assertIsNone(self.bastao.receber(quadro(0x20, b"\x1a\x0d\x16\0\0\0"))[1])
        self.assertIsNone(self.bastao.receber(quadro(0x20, b""))[1])
        self.assertIsNone(self.bastao.hora)

    def test_apagar_zera_a_contagem(self):
        self.assertEqual(self.bastao.receber(quadro(0x40))[1][3:-1], b"\x00\0\0\0\x03")
        self.bastao.receber(quadro(0x42))
        self.assertEqual(self.bastao.receber(quadro(0x40))[1][3:-1], b"\x00\0\0\0\0")

    def test_respostas_iguais_as_da_gravacao(self):
        for pergunta, resposta in (("0AFF0224D1", "0B000800000401140000D4"),
                                   ("0AFF0222D3", "0B0004000437B6"),
                                   ("FE00FE01", "80")):
            self.assertEqual(self.bastao.receber(bytes.fromhex(pergunta))[1],
                             bytes.fromhex(resposta))

    def test_leitura_usa_o_codigo_das_linhas_reais(self):
        self.assertEqual(crc16("UFDXB    901 025000195597*"), 0xBBC5)
        self.assertTrue(self.bastao.receber(quadro(0x90))[1].endswith(b"\r"))


if __name__ == "__main__":
    unittest.main()
