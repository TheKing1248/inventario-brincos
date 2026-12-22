"""Numeração de versões, histórico e escolha da pasta de dados."""

import hashlib
import os
import re
import sys
import tempfile
import unittest
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ferramentas"))

import assinaturas as AS          # noqa: E402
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
        self.assertTrue(empacotado.replace(os.sep, "/").endswith("Library/Application Support/Inventário de Brincos"))
        self.assertEqual(caminhos.pasta_de_dados(True, {"INVENTARIO_DADOS": "/x"}), "/x")


class TestAssinaturas(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.mkdtemp()
        self.dmg = os.path.join(self.pasta, AS.nome_do_dmg("9.9.9"))
        with open(self.dmg, "wb") as f:
            f.write(b"conteudo do instalador")
        self.lista = os.path.join(self.pasta, "SHA256SUMS.txt")

    def test_hash_e_arquivo_de_assinatura(self):
        valor, destino = AS.gravar_assinatura(self.dmg)
        self.assertEqual(valor, hashlib.sha256(b"conteudo do instalador").hexdigest())
        with open(destino, encoding="utf-8") as f:      # formato aceito por "shasum -a 256 -c"
            self.assertEqual(f.read(), f"{valor}  Inventario-de-Brincos-9.9.9.dmg\n")

    def test_lista_fica_em_ordem_de_versao_e_corrige_linha_repetida(self):
        for versao, valor in (("1.10.0", "c" * 64), ("1.2.0", "a" * 64), ("1.9.1", "b" * 64), ("1.2.0", "d" * 64)):
            AS.registrar_na_lista(AS.nome_do_dmg(versao), valor, self.lista)
        with open(self.lista, encoding="utf-8") as f:
            linhas = f.read().splitlines()
        self.assertEqual([linha[:1] for linha in linhas], ["d", "b", "c"], "1.2.0 < 1.9.1 < 1.10.0, sem repetir")

    def test_conferir_aceita_o_arquivo_certo_e_acusa_o_alterado(self):
        valor, _ = AS.gravar_assinatura(self.dmg)
        AS.registrar_na_lista(os.path.basename(self.dmg), valor, self.lista)
        certo, linhas = AS.conferir(self.dmg, self.lista)
        self.assertTrue(certo, linhas)
        with open(self.dmg, "ab") as f:
            f.write(b"!")                                # um byte a mais já muda o hash
        certo, linhas = AS.conferir(self.dmg, self.lista)
        self.assertFalse(certo)
        self.assertEqual(sum("NÃO CONFERE" in linha for linha in linhas), 2, "acusa no .sha256 e na lista")

    def test_conferir_sem_registro_nao_passa(self):
        certo, linhas = AS.conferir(self.dmg, self.lista)
        self.assertFalse(certo)
        self.assertIn("nenhum registro", linhas[-1])

    def test_notas_da_versao_trazem_o_hash_e_a_descricao(self):
        texto = "# Versões\n\n## 1.4.0 (11/12/2026)\n\n**Recurso novo:** hash\n\n## 1.3.1 (x)\n\n**Correção:** outra\n"
        self.assertEqual(AS.descricao_da_versao("1.4.0", texto), "**Recurso novo:** hash")
        self.assertEqual(AS.descricao_da_versao("7.0.0", texto), "")
        notas = AS.notas_da_versao("1.4.0", "f" * 64, "o que mudou")
        self.assertIn("f" * 64, notas)
        self.assertIn("shasum -a 256 -c Inventario-de-Brincos-1.4.0.dmg.sha256", notas)

    def test_todo_instalador_gerado_aqui_tem_hash_registrado(self):
        if not os.path.isdir(AS.PASTA_VERSOES) or not os.path.exists(AS.ARQ_LISTA):
            self.skipTest("sem instaladores nesta máquina")
        with open(AS.ARQ_LISTA, encoding="utf-8") as f:
            lista = AS.ler_lista(f.read())
        for nome in sorted(n for n in os.listdir(AS.PASTA_VERSOES) if n.endswith(".dmg")):
            self.assertEqual(lista.get(nome), AS.sha256_do_arquivo(os.path.join(AS.PASTA_VERSOES, nome)), nome)


if __name__ == "__main__":
    unittest.main()
