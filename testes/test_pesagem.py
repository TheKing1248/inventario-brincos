"""Só pesar: animais sem número, na tela, com a balança e vindos do celular."""

import json
import os
import unittest

from inventario import pesagem as PS
from inventario import rebanho as R
from inventario.armazenamento import celular
from inventario.balanca.protocolo import Peso
from testes.test_interface import ComPrograma


class TestSoPesar(ComPrograma):
    def setUp(self):
        super().setUp()
        self.pedir("app.abrir", pagina="pesar")

    def balanca(self, *pesos):
        for p in pesos:
            self.app.fila.put(("peso", Peso(float(p), not isinstance(p, str))))
        self.app.processar_fila()

    def pesos(self):
        return [i["kg"] for i in reversed(PS.itens(self.db, PS.listar(self.db)[0]["id"]))]

    def test_balanca_e_digitado_na_mesma_lista(self):
        self.balanca(200, 200)                              # sem pesagem aberta, nada acontece
        self.pedir("pagina.iniciar", nome="Bezerros")
        self.balanca(0, 180, 180)
        self.assertTrue(self.tela()["balanca"]["conferir"], "o primeiro peso de uma balança nova é conferido")
        self.assertEqual(self.pesos(), [])
        self.pedir("app.conferir_balanca")
        self.balanca(180, 180, 3, "100", 202.5, 202.5, 202.5)
        self.assertEqual(self.pesos(), ["180", "202,5"], "um peso por animal")
        self.pedir("pagina.digitar", texto="190 kg")
        self.balanca(202.5, 202.5)
        d = self.pagina()
        self.assertEqual((d["animais"], d["kg"], d["leve"], d["pesado"]), (3, "572,5", "180", "202,5"))
        self.assertEqual([u["texto"] for u in d["ultimos"]], ["Animal 3", "Animal 2", "Animal 1"])
        self.bastao("900000000000001")
        self.assertEqual(self.app.painel["frase"], "Aqui é só o peso")
        self.assertEqual(R.contar(self.db)[1], 0, "o rebanho não muda")
        with self.assertRaises(R.ErroRebanho):
            self.pedir("pagina.digitar", texto="5")
        self.pedir("pagina.corrigir", item_id=d["ultimos"][0]["id"], texto="195")
        self.pedir("pagina.apagar")
        self.balanca(202.5, 202.5)
        self.assertEqual(self.pesos(), ["180", "202,5"], "o apagado não volta sozinho")
        self.pedir("pagina.finalizar")
        self.assertFalse(self.pagina()["andando"])
        self.pedir("pagina.anteriores")
        self.assertEqual(self.app.janelas[-1].dados()["abertas"], [])
        self.na_janela("continuar", pesagem_id=PS.listar(self.db)[0]["id"])
        self.assertTrue(self.pagina()["andando"])
        self.assertEqual(self.app.em_andamento()["gado"], ("pesar", "Pesagem"))
        self.pedir("pagina.cancelar")
        self.assertEqual(PS.listar(self.db), [])

    def test_balanca_ligada_em_todas_as_paginas(self):
        self.pedir("app.abrir", pagina="inicio")
        self.balanca(0, "350")
        self.assertEqual(self.tela()["balanca"]["kg"], "350")

    def trazer(self, *pesagens):
        caminho = os.path.join(os.path.dirname(self.db.caminho), "c.json")
        vazio = {c: [] for c in ("sessoes", "cadastros", "contagens", "iatfs", "manejos", "perfis", "conjuntos", "pontos")}
        with open(caminho, "w", encoding="utf-8") as f:
            json.dump(celular.embalar(celular.FORMATO_VOLTA, {**vazio, "pesagens": list(pesagens)}), f)
        return celular.importar(self.db, caminho)

    def test_do_celular_uma_vez_so(self):
        p = {"chave": "abc", "inicio": "2026-12-30 08:00:00", "fim": "2026-12-30 09:00:00",
             "pesos": [{"kg": "180", "da_balanca": True, "pesado_em": "2026-12-30 08:01:00"}, {"kg": "202,5"}]}
        self.assertEqual(self.trazer(p)["pesagens"], 1)
        self.assertEqual(self.trazer(p)["pesagens"], 0)
        self.assertEqual(self.pesos(), ["180", "202,5"])
        self.assertIn("abc", PS.chaves_recebidas(self.db))
        PS.apagar(self.db, PS.listar(self.db)[0]["id"])
        self.assertEqual(self.trazer(p)["pesagens"], 0, "apagada aqui, não volta")
        for ruim in ({**p, "chave": "x", "pesos": []}, {**p, "chave": "y", "pesos": [{"kg": "9999"}]}, {**p, "chave": "z", "fim": "?"}):
            with self.assertRaises(celular.ErroCelular):
                self.trazer(ruim)
        self.assertEqual(PS.listar(self.db), [])


if __name__ == "__main__":
    unittest.main()
