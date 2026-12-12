import os
import sqlite3
import tempfile
import unittest

import testes  # noqa: F401
from inventario.armazenamento import integridade
from inventario.armazenamento.banco import Banco


class TestIntegridade(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.mkdtemp()
        self.caminho = os.path.join(self.pasta, "t.db")
        self.db = Banco(self.caminho)
        self.db.salvar_brinco("901025000000001", status="ativo")

    def test_banco_novo_e_integro(self):
        self.assertTrue(self.db.verificar_integridade()["ok"])

    def test_selo_confere_e_detecta_alteracao(self):
        self.db.selar()
        self.db.fechar()
        self.assertEqual(integridade.conferir_selo(self.caminho)[0], "ok")
        con = sqlite3.connect(self.caminho)
        con.execute("UPDATE brincos SET descricao='alterado por fora'")
        con.commit()
        con.close()
        self.assertEqual(integridade.conferir_selo(self.caminho)[0], "diferente")

    def test_sem_selo(self):
        self.assertEqual(integridade.conferir_selo(self.caminho)[0], "sem_selo")

    def test_detecta_inconsistencia(self):
        self.db.con.execute("UPDATE brincos SET status='xyz'")
        self.db.con.execute("INSERT INTO leituras (sessao_id, tag, lido_em) VALUES (999, '901025000000001', 'x')")
        r = self.db.verificar_integridade()
        self.assertFalse(r["ok"])
        self.assertEqual(len(r["consistencia"]), 2)

    def test_detecta_arquivo_corrompido(self):
        self.db.selar()
        self.db.fechar()
        with open(self.caminho, "r+b") as f:     # estraga duas páginas inteiras de tabelas (a 2ª e a 3ª)
            f.seek(4096)
            f.write(b"\xff" * 8192)
        try:
            r = integridade.verificar_arquivo(self.caminho)
            self.assertFalse(r["ok"])
        except sqlite3.DatabaseError:
            pass   # também é um jeito válido de detectar: o SQLite recusa o arquivo

    def test_backup_verificado_e_rotacao(self):
        pasta = os.path.join(self.pasta, "bk")
        manual, _ = self.db.backup(pasta)                                  # backup manual: nunca apagado
        estranho = os.path.join(pasta, "inventario_auto_meu_importante.db")  # nome fora do padrão: intocado
        open(estranho, "w").close()
        criados = [self.db.backup(pasta, manter=2, automatico=True)[0] for _ in range(3)]
        self.assertEqual(len(set(criados)), 3, "backups no mesmo segundo não podem se sobrescrever")
        self.assertEqual(sorted(os.listdir(pasta)),
                         sorted([os.path.basename(manual), os.path.basename(estranho)]
                                + [os.path.basename(c) for c in criados[1:]]))
        self.assertTrue(integridade.verificar_arquivo(criados[-1])["ok"])

    def test_rotacao_nunca_apaga_o_recem_criado(self):
        pasta = os.path.join(self.pasta, "bk")
        os.makedirs(pasta)
        futuro = os.path.join(pasta, "inventario_auto_2099-01-01_000000.db")  # data maior que a de hoje
        open(futuro, "w").close()
        novo, _ = self.db.backup(pasta, manter=1, automatico=True)
        self.assertTrue(os.path.exists(novo))

    def test_inconsistencia_nao_impede_backup(self):
        self.db.con.execute("UPDATE brincos SET status='xyz'")
        self.db.con.commit()
        destino, avisos = self.db.backup(os.path.join(self.pasta, "bk"))
        self.assertTrue(os.path.exists(destino))
        self.assertTrue(avisos)

    def test_restaurar(self):
        copia, _ = self.db.backup(os.path.join(self.pasta, "bk"))
        self.db.salvar_brinco("901025000000002")
        self.db.restaurar(copia)
        self.assertIsNone(self.db.brinco("901025000000002"))
        self.assertIsNotNone(self.db.brinco("901025000000001"))
        self.assertTrue(self.db.verificar_integridade()["ok"])

    def test_restaurar_arquivo_corrompido_nao_altera(self):
        ruim = os.path.join(self.pasta, "ruim.db")
        with open(ruim, "wb") as f:
            f.write(b"isto nao e um banco" * 100)
        with self.assertRaises(Exception):
            self.db.restaurar(ruim)
        self.assertIsNotNone(self.db.brinco("901025000000001"))

    def test_selo_ilegivel_conta_como_diferente(self):
        self.db.selar()
        self.db.fechar()
        with open(integridade.caminho_selo(self.caminho), "w") as f:
            f.write('{"sha256": "abc')                           # selo cortado no meio
        self.assertEqual(integridade.conferir_selo(self.caminho)[0], "diferente")

    def test_transacao_desfaz_tudo_em_erro(self):
        with self.assertRaises(RuntimeError):
            with self.db.transacao():
                self.db.salvar_brinco("901025000000003")
                raise RuntimeError("queda simulada")
        self.assertIsNone(self.db.brinco("901025000000003"))

    def test_arquivo_que_nao_e_banco_vira_problema_e_nao_excecao(self):
        ruim = os.path.join(self.pasta, "foto.db")
        with open(ruim, "wb") as f:
            f.write(b"isto nao e um banco" * 100)
        resultado = integridade.verificar_arquivo(ruim)
        self.assertFalse(resultado["ok"])
        self.assertTrue(resultado["estrutura"])

    def test_substituir_banco_ilegivel_por_backup(self):
        from inventario.armazenamento.banco import substituir_por_backup
        copia, _ = self.db.backup(os.path.join(self.pasta, "bk"))
        self.db.selar()
        self.db.fechar()
        with open(self.caminho, "wb") as f:                      # o banco "estragou"
            f.write(b"lixo" * 500)
        with self.assertRaises(sqlite3.DatabaseError):
            Banco(self.caminho)
        with self.assertRaises(RuntimeError):                    # um arquivo ruim não serve de backup
            substituir_por_backup(self.caminho, self.caminho)
        guardados = substituir_por_backup(self.caminho, copia)
        self.assertIn("t.db", os.listdir(guardados), "o arquivo com defeito é guardado, não apagado")
        self.db = Banco(self.caminho)
        self.assertIsNotNone(self.db.brinco("901025000000001"))
        self.assertTrue(self.db.verificar_integridade()["ok"])

    def test_brinco_visual_e_consistente(self):
        self.db.salvar_brinco("V-AMARELO-0123")
        self.assertTrue(self.db.verificar_integridade()["ok"])
        self.db.con.execute("UPDATE brincos SET tipo='eletronico' WHERE tag='V-AMARELO-0123'")
        self.assertFalse(self.db.verificar_integridade()["ok"])

if __name__ == "__main__":
    unittest.main()
