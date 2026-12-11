import os
import sqlite3
import tempfile
import unittest

import testes  # noqa: F401
from inventario import estoque as E
from inventario.armazenamento.banco import Banco

A, B, C, D = "901025000000001", "901025000000002", "901025000000003", "901025000000004"


class TestModos(unittest.TestCase):
    def setUp(self):
        self.db = Banco(os.path.join(tempfile.mkdtemp(), "t.db"))

    def tearDown(self):
        self.db.fechar()

    def ler(self, sessao, tag, modo, **kw):
        return E.processar_leitura(self.db, sessao, tag, modo, **kw)[0]

    def test_entrada(self):
        s = self.db.nova_sessao("e", modo="entrada")
        self.assertEqual(self.ler(s, A, "entrada", lote="L1"), E.ADICIONADO)
        self.assertEqual(self.ler(s, A, "entrada"), E.JA_LIDO)
        self.assertEqual(self.db.brinco(A)["lote"], "L1")
        self.db.salvar_brinco(B, status="vendido")
        self.assertEqual(self.ler(s, B, "entrada"), E.READICIONADO)
        self.assertEqual(self.db.brinco(B)["status"], "ativo")
        s2 = self.db.nova_sessao("e2", modo="entrada")
        self.assertEqual(self.ler(s2, A, "entrada"), E.JA_NO_ESTOQUE)

    def test_saida(self):
        self.db.salvar_brinco(A, status="ativo")
        self.db.salvar_brinco(B, status="morto")
        s = self.db.nova_sessao("s", modo="saida")
        self.assertEqual(self.ler(s, A, "saida", motivo_saida="vendido"), E.REMOVIDO)
        self.assertEqual(self.db.brinco(A)["status"], "vendido")
        self.assertEqual(self.ler(s, B, "saida"), E.JA_FORA)
        self.assertEqual(self.ler(s, C, "saida"), E.NAO_CADASTRADO)
        self.assertIsNone(self.db.brinco(C), "saída não deve cadastrar brinco desconhecido")

    def test_conferencia_e_conciliacao(self):
        for t in (A, B):
            self.db.salvar_brinco(t, status="ativo", lote="L1")
        self.db.salvar_brinco(C, status="vendido")
        s = self.db.nova_sessao("c")
        self.assertEqual(self.ler(s, A, "conferencia"), E.ENCONTRADO)
        self.assertEqual(self.ler(s, C, "conferencia"), E.INATIVO)
        self.assertEqual(self.ler(s, D, "conferencia"), E.NAO_CADASTRADO)
        enc, falt, novos, fora = self.db.conciliacao(s)
        self.assertEqual([b["tag"] for b in enc], [A])
        self.assertEqual([b["tag"] for b in falt], [B])
        self.assertEqual([n["tag"] for n in novos], [D])
        self.assertEqual([b["tag"] for b in fora], [C])
        self.assertEqual({l["tag"] for l in self.db.lidos_fora_do_estoque(s)}, {C, D})

    def test_definir_situacao(self):
        E.definir_situacao(self.db, [A, B], "ativo", lote="Novo")
        self.assertEqual(self.db.em_estoque(), 2)
        E.definir_situacao(self.db, [A], "perdido")
        self.assertEqual(self.db.brinco(A)["lote"], "Novo", "lote vazio não deve apagar o lote")
        self.assertEqual(self.db.em_estoque(), 1)


class TestAtomicidade(unittest.TestCase):
    def test_falha_ao_registrar_leitura_desfaz_entrada(self):
        from unittest import mock
        db = Banco(os.path.join(tempfile.mkdtemp(), "a.db"))
        sid = db.nova_sessao("x", modo="entrada")
        with mock.patch.object(db, "inserir_leitura", side_effect=sqlite3.OperationalError("disk I/O error")):
            with self.assertRaises(sqlite3.OperationalError):
                E.processar_leitura(db, sid, "901025000000009", "entrada")
        self.assertIsNone(db.brinco("901025000000009"), "o brinco não pode entrar no estoque sem registro")
        self.assertEqual(E.processar_leitura(db, sid, "901025000000009", "entrada")[0], E.ADICIONADO)

    def test_status_e_normalizado(self):
        db = Banco(os.path.join(tempfile.mkdtemp(), "b.db"))
        db.salvar_brinco("901025000000010", status="Ativo")
        self.assertEqual(db.brinco("901025000000010")["status"], "ativo")
        with self.assertRaises(ValueError):
            db.salvar_brinco("901025000000010", status="sumiu")


if __name__ == "__main__":
    unittest.main()
