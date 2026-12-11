"""Numeração de versões, histórico e escolha da pasta de dados."""

import os
import re
import sys
import unittest
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ferramentas"))

import nova_versao as NV          # noqa: E402
from inventario import VERSAO, caminhos   # noqa: E402


class TestVersao(unittest.TestCase):
    def test_proxima_versao(self):
        self.assertEqual(NV.proxima_versao("1.4.2", "correcao"), "1.4.3")
        self.assertEqual(NV.proxima_versao("1.4.2", "recurso"), "1.5.0")
        self.assertEqual(NV.proxima_versao("1.4.2", "grande"), "2.0.0")
        self.assertEqual(NV.proxima_versao("1.0", "recurso"), "1.1.0")

    def test_versao_do_programa_e_lida_e_esta_no_historico(self):
        self.assertEqual(NV.versao_atual(), VERSAO)
        self.assertTrue(re.fullmatch(r"\d+\.\d+(\.\d+)?", VERSAO))
        with open(NV.ARQ_HISTORICO, encoding="utf-8") as f:
            self.assertIn(f"## {VERSAO} (", f.read(), "toda versão tem de estar anotada em VERSOES.md")

    def test_anotar_historico_poe_a_versao_nova_no_topo(self):
        texto = f"# Versões\n\n{NV.MARCA}\n\n## 1.0 (x)\n"
        novo = NV.anotar_historico(texto, "1.1.0", "recurso", "empacotamento", date(2026, 12, 11))
        self.assertLess(novo.index("## 1.1.0 (11/12/2026)"), novo.index("## 1.0 (x)"))
        self.assertIn("**Recurso novo:** empacotamento", novo)
        self.assertEqual(novo.count(NV.MARCA), 1)

    def test_pasta_de_dados(self):
        self.assertEqual(caminhos.pasta_de_dados(False, {}), os.path.join(caminhos.PASTA_PROJETO, "dados"))
        empacotado = caminhos.pasta_de_dados(True, {})
        self.assertTrue(empacotado.endswith("Library/Application Support/Inventário de Brincos"))
        self.assertEqual(caminhos.pasta_de_dados(True, {"INVENTARIO_DADOS": "/x"}), "/x")


if __name__ == "__main__":
    unittest.main()
