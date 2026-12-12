"""Regras da contagem do rebanho (balanço)."""

import os
import tempfile
import unittest

import testes  # noqa: F401
from inventario import contagem as C
from inventario import rebanho as R
from inventario import relatorios
from inventario.armazenamento.banco import Banco

chip = lambda n: f"9010250000000{n:02d}"


class TestContagem(unittest.TestCase):
    def setUp(self):
        self.db = Banco(os.path.join(tempfile.mkdtemp(), "t.db"))
        self.boa_vista = R.salvar_fazenda(self.db, "Boa Vista")
        self.santa_rita = R.salvar_fazenda(self.db, "Santa Rita")
        # Boa Vista: animais 1 e 2 no lote L1, 3 no lote L2; Santa Rita: animal 4
        for n, fazenda, lote in ((1, self.boa_vista, "L1"), (2, self.boa_vista, "L1"), (3, self.boa_vista, "L2"),
                                 (4, self.santa_rita, "L1")):
            R.identificar_animal(self.db, fazenda, chip=chip(n), lote=lote)

    def tearDown(self):
        self.db.fechar()

    def test_contar_um_lote_do_inicio_ao_fim(self):
        cid = C.iniciar(self.db, self.boa_vista, "l1", responsavel="Zé", observacao="pasto alagado")
        c = C.contagem(self.db, cid)
        self.assertEqual((c["nome"], c["fazenda"], c["lote"]), (C.nome_sugerido(), "Boa Vista", "l1"))
        self.assertEqual(C.resumo(self.db, cid), {"esperados": 2, "contados": 0, "faltando": 2, "de_fora": 0,
                                                 "sem_animal": 0})
        self.assertEqual(C.registrar_chip(self.db, cid, chip(1))[0], C.CONTADO)
        self.assertEqual(C.registrar_chip(self.db, cid, chip(1)), (C.JA_CONTADO, None))
        self.assertEqual(C.registrar_chip(self.db, cid, chip(3))[0], C.OUTRO_LOTE)
        self.assertEqual(C.registrar_chip(self.db, cid, chip(4))[0], C.OUTRA_FAZENDA)
        self.assertEqual(C.registrar_chip(self.db, cid, chip(77))[0], C.SEM_ANIMAL)
        self.assertEqual(C.registrar_chip(self.db, cid, chip(77)), (C.JA_CONTADO, None))
        self.assertEqual(C.resumo(self.db, cid), {"esperados": 2, "contados": 1, "faltando": 1, "de_fora": 2,
                                                 "sem_animal": 1})
        self.assertEqual([a["id"] for a in C.faltando(self.db, cid)], [2])
        evento = R.linha_do_tempo(self.db, 1)[0]
        self.assertEqual(evento["tipo"], R.CONTAGEM)
        self.assertIn("Boa Vista, lote l1", evento["descricao"])
        self.assertIn("consta em Santa Rita", R.linha_do_tempo(self.db, 4)[0]["descricao"])

        totais = C.finalizar(self.db, cid)
        self.assertEqual(totais["faltando"], 1)
        with self.assertRaises(C.ErroContagem):
            C.registrar_chip(self.db, cid, chip(2))          # finalizada: não aceita mais leitura
        R.transferir(self.db, 2, self.santa_rita)           # o rebanho muda depois…
        self.assertEqual([a["id"] for a in C.faltando(self.db, cid)], [2], "…e a contagem antiga não muda")
        self.assertEqual(C.resumo(self.db, cid), totais)
        self.assertIsNone(C.aberta(self.db))
        self.assertTrue(self.db.verificar_integridade()["ok"])

    def test_fazenda_inteira_quando_o_lote_fica_vazio(self):
        cid = C.iniciar(self.db, self.boa_vista)
        self.assertEqual(C.resumo(self.db, cid)["esperados"], 3)
        self.assertEqual(C.registrar_chip(self.db, cid, chip(3))[0], C.CONTADO)
        self.assertEqual(C.lotes_da_fazenda(self.db, self.boa_vista), ["L1", "L2"])

    def test_so_uma_contagem_por_vez_e_fazenda_obrigatoria(self):
        with self.assertRaises(C.ErroContagem):
            C.iniciar(self.db, None)
        cid = C.iniciar(self.db, self.boa_vista)
        with self.assertRaises(C.ErroContagem):
            C.iniciar(self.db, self.santa_rita)
        self.assertEqual(C.aberta(self.db)["id"], cid)
        C.alterar_observacao(self.db, cid, "faltou luz")
        self.assertEqual(C.contagem(self.db, cid)["observacao"], "faltou luz")

    def test_desfazer_leitura_tira_o_evento_do_animal(self):
        cid = C.iniciar(self.db, self.boa_vista, "L1")
        _r, item = C.registrar_chip(self.db, cid, chip(1))
        self.assertEqual(len(R.linha_do_tempo(self.db, 1)), 3)
        C.desfazer_item(self.db, item)
        self.assertEqual(len(R.linha_do_tempo(self.db, 1)), 2)
        self.assertEqual(C.resumo(self.db, cid)["contados"], 0)
        self.assertEqual(C.registrar_chip(self.db, cid, chip(1))[0], C.CONTADO, "pode ser lido de novo")

    def test_trazer_os_de_fora_transfere_e_corrige_o_lote(self):
        cid = C.iniciar(self.db, self.boa_vista, "L1")
        C.registrar_chip(self.db, cid, chip(3))             # outro lote
        C.registrar_chip(self.db, cid, chip(4))             # outra fazenda
        self.assertEqual(C.trazer_de_fora(self.db, cid), 2)
        self.assertEqual([(R.animal(self.db, i)["fazenda"], R.animal(self.db, i)["lote"]) for i in (3, 4)],
                         [("Boa Vista", "L1"), ("Boa Vista", "L1")])
        self.assertEqual(C.resumo(self.db, cid), {"esperados": 4, "contados": 2, "faltando": 2, "de_fora": 0,
                                                 "sem_animal": 0})
        self.assertEqual(C.trazer_de_fora(self.db, cid), 0)
        self.assertTrue(self.db.verificar_integridade()["ok"])

    def test_relatorio_da_contagem(self):
        cid = C.iniciar(self.db, self.boa_vista, "L1", nome="Balanço <2026>", observacao="chuva")
        for n in (1, 4, 77):
            C.registrar_chip(self.db, cid, chip(n))
        C.finalizar(self.db, cid)
        texto = relatorios.relatorio_contagem(self.db, cid)
        for trecho in ("Balanço &lt;2026&gt;", "Boa Vista", "chuva", "Faltando", "De outra fazenda", "Chip sem animal",
                       "901 025000000002", "consta em Santa Rita"):
            self.assertIn(trecho, texto)
        self.assertEqual([c["id"] for c in C.listar(self.db)], [cid])


if __name__ == "__main__":
    unittest.main()
