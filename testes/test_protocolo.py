import unittest

import testes  # noqa: F401  (pasta de dados temporária)
from inventario.bastao.protocolo import extrair_tag, extrair_tipo, formatar_tag, parece_bastao


class TestProtocolo(unittest.TestCase):
    def test_linha_real_do_bastao(self):
        linha = "UFDXB    901 025000195597*BBC5"
        self.assertEqual(extrair_tag(linha), "901025000195597")
        self.assertEqual(extrair_tipo(linha), "FDXB")

    def test_formatos_alternativos(self):
        casos = {"982 000123456789": "982000123456789", "0982 000123456789": "982000123456789",
                 "LA 982000123456789": "982000123456789", "R HDX 0982000123456789": "982000123456789"}
        for texto, esperado in casos.items():
            with self.subTest(texto=texto):
                self.assertEqual(extrair_tag(texto), esperado)

    def test_rejeita_invalidos(self):
        for texto in ("lixo 12345", "901 0250001955971", "", "UFDXB *1234567890123456"):
            with self.subTest(texto=texto):
                self.assertIsNone(extrair_tag(texto))

    def test_formatar(self):
        self.assertEqual(formatar_tag("901025000195597"), "901 025000195597")
        self.assertEqual(formatar_tag(None), "")

    def test_reconhece_bastao(self):
        self.assertTrue(parece_bastao("RFID_UART", []))
        self.assertTrue(parece_bastao(None, ["0000FFE0-0000-1000-8000-00805F9B34FB"]))
        self.assertFalse(parece_bastao("JBL Xtreme 2", []))


if __name__ == "__main__":
    unittest.main()
