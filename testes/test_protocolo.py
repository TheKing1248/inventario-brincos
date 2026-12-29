import unittest

import testes  # noqa: F401  (pasta de dados temporária)
from inventario.bastao.protocolo import (MontadorDeLinhas, calcular_codigo, eventos_da_linha, extrair_tag,
                                         extrair_tipo, formatar_tag, parece_bastao, problema_da_linha)

REAL = "UFDXB    901 025000195597*BBC5"         # linha mandada pelo bastão de verdade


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

    def test_codigo_da_linha_real_confere(self):
        self.assertEqual(calcular_codigo("UFDXB    901 025000195597*"), "BBC5")
        self.assertIsNone(problema_da_linha(REAL))
        self.assertIsNone(problema_da_linha(REAL.replace("BBC5", "bbc5")))

    def test_qualquer_caractere_trocado_e_recusado(self):
        for i, original in enumerate(REAL):
            for novo in "0123456789 *AF":
                if novo != original:
                    texto = REAL[:i] + novo + REAL[i + 1:]
                    with self.subTest(texto=texto):
                        self.assertIsNotNone(problema_da_linha(texto))

    def test_linha_cortada_e_recusada_em_qualquer_ponto(self):
        for fim in range(4, len(REAL)):
            with self.subTest(texto=REAL[:fim]):
                self.assertIsNotNone(problema_da_linha(REAL[:fim]))
        self.assertIsNotNone(problema_da_linha(REAL + REAL), "duas linhas coladas")

    def test_bastao_que_nao_manda_codigo_continua_aceito(self):
        for texto in ("982 000123456789", "LA 982000123456789", "R HDX 0982000123456789"):
            with self.subTest(texto=texto):
                self.assertEqual(eventos_da_linha(texto)[1][:2], ("tag", "982000123456789"))

    def test_eventos_de_cada_linha(self):
        self.assertEqual(eventos_da_linha(REAL), [("bruto", REAL), ("tag", "901025000195597", "FDXB", REAL)])
        ruim = REAL.replace("195597", "195697")
        eventos = eventos_da_linha(ruim)
        self.assertEqual([e[0] for e in eventos], ["bruto", "recusada"])
        self.assertIn("calculado 2019", eventos[1][2])
        self.assertEqual(eventos_da_linha("ERROR"), [("bruto", "ERROR")], "o cabo manda isto depois de cada leitura")

    def test_montador_junta_os_pedacos(self):
        m = MontadorDeLinhas()
        bytes_do_cabo = (REAL + "\r\r\nERROR\r\n").encode() * 2
        linhas = [l for i in range(0, len(bytes_do_cabo), 7) for l in m.receber(bytes_do_cabo[i:i + 7])]
        self.assertEqual(linhas, [REAL, "ERROR"] * 2)
        self.assertEqual(m.descarregar(), [])
        m.receber(b"982 000123456789")
        self.assertEqual(m.descarregar(), ["982 000123456789"])
        self.assertEqual(m.resto, "")


if __name__ == "__main__":
    unittest.main()
