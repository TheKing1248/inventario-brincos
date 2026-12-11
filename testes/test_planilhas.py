import os
import tempfile
import unittest

import testes  # noqa: F401
from inventario.armazenamento.planilhas import exportar_csv, ler_cadastro_csv


class TestPlanilhas(unittest.TestCase):
    def arquivo(self, conteudo):
        caminho = os.path.join(tempfile.mkdtemp(), "c.csv")
        with open(caminho, "w", encoding="utf-8") as f:
            f.write(conteudo)
        return caminho

    def test_com_cabecalho(self):
        regs, ign = ler_cadastro_csv(self.arquivo(
            "Brinco;Numero;Descricao;Lote;Situação\n901 025000111111;20;Mimosa;C;vendido\nabc;1;x;y;ativo\n"))
        self.assertEqual(ign, 1)
        tag, campos = regs[0]
        self.assertEqual(tag, "901025000111111")
        self.assertEqual(campos["numero_visual"], "20")
        self.assertEqual(campos["status"], "vendido")

    def test_coluna_numero_do_brinco_nao_confunde(self):
        regs, _ = ler_cadastro_csv(self.arquivo("Numero do brinco,Numero visual\n901025000111111,7\n"))
        self.assertEqual(regs[0], ("901025000111111", {"numero_visual": "7"}))

    def test_sem_cabecalho(self):
        regs, _ = ler_cadastro_csv(self.arquivo("901025000111111\n901025000222222\n"))
        self.assertEqual([r[0] for r in regs], ["901025000111111", "901025000222222"])

    def test_exportar(self):
        caminho = os.path.join(tempfile.mkdtemp(), "s.csv")
        exportar_csv(caminho, ["a", "b"], [("1", "ç")])
        with open(caminho, encoding="utf-8-sig") as f:
            self.assertEqual(f.read().splitlines(), ["a;b", "1;ç"])

    def test_situacao_com_maiuscula_vira_minuscula(self):
        regs, _ = ler_cadastro_csv(self.arquivo("Brinco;Situação\n901025000111111;Ativo\n"))
        self.assertEqual(regs[0][1]["status"], "ativo")

    def test_exportar_neutraliza_formula(self):
        caminho = os.path.join(tempfile.mkdtemp(), "f.csv")
        exportar_csv(caminho, ["d"], [("=HYPERLINK(\"x\")",), ("-5",), ("normal",)])
        import csv
        with open(caminho, encoding="utf-8-sig", newline="") as f:
            valores = [linha[0] for linha in csv.reader(f, delimiter=";")]
        self.assertEqual(valores[1:], ["'=HYPERLINK(\"x\")", "'-5", "normal"])

    def test_importacao_e_tudo_ou_nada(self):
        from unittest import mock
        from inventario.armazenamento.banco import Banco
        from inventario.armazenamento.planilhas import importar_cadastro
        db = Banco(os.path.join(tempfile.mkdtemp(), "i.db"))
        original = db.salvar_brinco
        chamadas = []

        def falha_no_segundo(tag, **campos):
            chamadas.append(tag)
            if len(chamadas) == 2:
                raise OSError("disco cheio")
            original(tag, **campos)
        with mock.patch.object(db, "salvar_brinco", side_effect=falha_no_segundo):
            with self.assertRaises(OSError):
                importar_cadastro(db, self.arquivo("901025000111111\n901025000222222\n"))
        self.assertIsNone(db.brinco("901025000111111"))


if __name__ == "__main__":
    unittest.main()
