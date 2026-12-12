import os
import tempfile
import unittest

import testes  # noqa: F401
from inventario import estoque as E
from inventario import identificacao as ID
from inventario.armazenamento.banco import Banco
from inventario.armazenamento.planilhas import ler_cadastro_csv


class TestIdentificacao(unittest.TestCase):
    def test_chave_visual(self):
        self.assertEqual(ID.chave_visual("amarelo", " 01 23 "), "V-AMARELO-0123")
        self.assertEqual(ID.chave_visual("Azul", "12a"), "V-AZUL-12A")
        self.assertIsNone(ID.chave_visual("Dourado", "1"), "cor fora da lista")
        self.assertIsNone(ID.chave_visual("Azul", ""))
        self.assertIsNone(ID.chave_visual("Azul", "1-2*"))

    def test_formatar_e_decompor(self):
        self.assertEqual(ID.formatar("V-VERMELHO-7"), "Vermelho nº 7")
        self.assertEqual(ID.formatar("901025000195597"), "901 025000195597")
        self.assertEqual(ID.decompor_visual("V-AZUL-12"), ("Azul", "12"))

    def test_validacao(self):
        for valida in ("901025000195597", "V-AZUL-12"):
            self.assertTrue(ID.chave_valida(valida), valida)
        for invalida in ("V-AZUL-1-2", "V-AZUL-", "abc", "90102500019559X", ""):
            self.assertFalse(ID.chave_valida(invalida), invalida)

    def test_cores_primarias_primeiro(self):
        self.assertEqual(ID.CORES_BRINCO[:3], ("Amarelo", "Azul", "Vermelho"))


class TestBrincoVisualNoEstoque(unittest.TestCase):
    def setUp(self):
        self.db = Banco(os.path.join(tempfile.mkdtemp(), "t.db"))

    def test_entrada_cadastra_com_cor_e_numero(self):
        s = self.db.nova_sessao("e", modo="entrada")
        chave = ID.chave_visual("Verde", "0042")
        self.assertEqual(E.processar_leitura(self.db, s, chave, "entrada")[0], E.ADICIONADO)
        b = self.db.brinco(chave)
        self.assertEqual((b["tipo"], b["cor"], b["numero_visual"]), ("visual", "Verde", "0042"))
        self.assertEqual(self.db.brinco(chave)["status"], "ativo")
        self.assertEqual(len(self.db.listar_brincos(tipo="visual")), 1)
        self.assertEqual(len(self.db.listar_brincos(tipo="eletronico")), 0)

    def test_conferencia_filtrada_por_tipo(self):
        self.db.salvar_brinco("901025000000001", status="ativo")
        self.db.salvar_brinco("V-AZUL-1", status="ativo")
        s = self.db.nova_sessao("c")
        E.processar_leitura(self.db, s, "901025000000001", "conferencia")
        _, falt_todos, _, _ = self.db.conciliacao(s)
        _, falt_chip, _, _ = self.db.conciliacao(s, tipo="eletronico")
        self.assertEqual([b["tag"] for b in falt_todos], ["V-AZUL-1"])
        self.assertEqual(falt_chip, [])

    def test_planilha_com_brinco_visual(self):
        caminho = os.path.join(tempfile.mkdtemp(), "c.csv")
        with open(caminho, "w", encoding="utf-8") as f:
            f.write("Chip;Numero;Cor\n901025000111111;5;\n;0099;amarelo\n;12;Dourado\n")
        regs, ignorados = ler_cadastro_csv(caminho)
        self.assertEqual([r[0] for r in regs], ["901025000111111", "V-AMARELO-0099"])
        self.assertEqual(regs[1][1]["cor"], "Amarelo")
        self.assertEqual(ignorados, 1)

    def test_cor_fora_da_lista_nao_e_valida(self):
        self.assertFalse(ID.chave_valida("V-XYZ-1"))
        self.assertTrue(ID.chave_valida("V-ROXO-1"))


class TestFaixaDeNumeros(unittest.TestCase):
    def test_faixa_simples_e_com_zeros_a_esquerda(self):
        self.assertEqual(ID.faixa_de_numeros("7", "12"), ["7", "8", "9", "10", "11", "12"])
        self.assertEqual(ID.faixa_de_numeros("0098", "0102"), ["0098", "0099", "0100", "0101", "0102"])
        self.assertEqual(ID.faixa_de_numeros(" 5 ", "5"), ["5"])
        self.assertEqual(ID.faixa_de_numeros("098", "1001")[-1], "1001", "o final pode ter mais algarismos")

    def test_faixa_com_letras_na_frente(self):
        faixa = ID.faixa_de_numeros("R08", "R50")
        self.assertEqual((len(faixa), faixa[:3], faixa[-1]), (43, ["R08", "R09", "R10"], "R50"))
        self.assertEqual(ID.faixa_de_numeros("r08", "50"), faixa, "minúsculas e final sem as letras também valem")
        self.assertEqual(ID.faixa_de_numeros("AB9", "AB11"), ["AB9", "AB10", "AB11"])
        self.assertEqual(ID.faixa_de_numeros("R098", "R101"), ["R098", "R099", "R100", "R101"])
        self.assertEqual(ID.faixa_de_numeros("2A07", "2A09"), ["2A07", "2A08", "2A09"], "só o número do fim varia")
        for numero in faixa:
            self.assertEqual(ID.decompor_visual(ID.chave_visual("Azul", numero)), ("Azul", numero))

    def test_faixas_invalidas_explicam_o_motivo(self):
        for inicial, final, trecho in (("", "10", "Informe"), ("R08", "RX", "algarismos"), ("10", "5", "menor"),
                                       ("R08", "S50", "as letras têm de ser as mesmas"), ("8", "R50", "letras"),
                                       ("R50", "R08", "menor"), ("A" * 19 + "8", "A" * 19 + "12", "comprido"),
                                       ("1", str(ID.LIMITE_DO_LOTE + 1), "máximo")):
            with self.assertRaises(ValueError) as erro:
                ID.faixa_de_numeros(inicial, final)
            self.assertIn(trecho, str(erro.exception))
        self.assertEqual(len(ID.faixa_de_numeros("1", str(ID.LIMITE_DO_LOTE))), ID.LIMITE_DO_LOTE)


if __name__ == "__main__":
    unittest.main()
