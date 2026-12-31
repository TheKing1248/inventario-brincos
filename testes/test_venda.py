"""Venda de gado: as regras, a tela e a balança, sem balança nem bastão de verdade."""

import json
import os
import tempfile
import unittest
from decimal import Decimal

from inventario import preco as P
from inventario import rebanho as R
from inventario import relatorios
from inventario import venda as V
from inventario.balanca.protocolo import Peso
from inventario.interface import textos
from inventario.interface.acoes import Recado
from testes.test_interface import ComPrograma

CHIPS = [f"9000000000002{n:02d}" for n in range(6)]


class TestVenda(ComPrograma):
    def setUp(self):
        super().setUp()
        self.fazenda = R.salvar_fazenda(self.db, "Modelo")
        self.animais = [R.identificar_animal(self.db, self.fazenda, chip=c, categoria="Boi")["animal_id"] for c in CHIPS[:3]]
        self.pedir("app.abrir", pagina="venda")
        self.app.config["balancas_conferidas"] = ["", "cabo"]        # o primeiro peso já foi conferido com o visor

    def comecar(self, **dados):
        return self.pedir("pagina.iniciar", **{"fazenda_id": self.fazenda, "comprador": "Comprador Teste", "tipo": "arroba",
                                               "preco": "300", "rendimento": "50", **dados})

    def balanca(self, *pesos):
        """Cada peso: número = estável; texto = balançando."""
        for p in pesos:
            self.app.fila.put(("peso", Peso(float(p), not isinstance(p, str))))
        self.app.processar_fila()

    def situacoes(self):
        return [R.animal(self.db, i)["situacao"] for i in self.animais]

    def pesos(self):
        return [i["kg"] for i in reversed(V.itens(self.db, V.aberta(self.db)["id"]))]

    def test_venda_inteira_com_balanca(self):
        self.comecar()
        self.assertEqual(self.bastao(CHIPS[0]), "Falta o peso")
        self.balanca("300", "410", 402.5)
        self.assertEqual(self.app.painel["frase"], "Falta o peso", "um peso estável só ainda não basta")
        self.balanca(402.5)
        self.assertEqual((self.app.painel["frase"], self.app.painel["numero"]), ("Na venda", "402,5"))
        self.assertIn("R$ 4.025,00", self.app.painel["detalhe"])
        self.balanca(0, 380, 380)                           # o seguinte sobe antes de ser lido
        self.assertEqual(self.bastao(CHIPS[1]), "Na venda")
        d = self.pagina()
        self.assertEqual((d["animais"], d["kg"], d["media"], d["valor"]), (2, "782,5", "391,3", "R$ 7.825,00"))
        self.assertEqual(self.situacoes(), ["rebanho"] * 3, "ninguém sai antes do fim")
        self.assertEqual(self.pedir("pagina.finalizar"), 2)
        self.assertEqual(self.situacoes(), ["vendido", "vendido", "rebanho"])
        evento = R.linha_do_tempo(self.db, self.animais[0])[0]["descricao"]
        self.assertEqual(evento, "Vendido · para Comprador Teste · 402,5 kg · R$ 4.025,00")
        self.assertTrue(self.db.verificar_integridade()["ok"])

    def test_o_peso_de_um_nunca_vai_para_o_outro(self):
        self.comecar()
        self.balanca(400, 400)
        self.bastao(CHIPS[0])
        self.bastao(CHIPS[1])                               # o primeiro ainda está em cima
        self.balanca(400, 400)
        self.assertEqual(self.pesos(), ["400", ""])
        self.balanca(5, 350, 350)
        self.assertEqual(self.pesos(), ["400", "350"])
        # peso digitado com o animal em cima: o seguinte espera a balança esvaziar
        self.bastao(CHIPS[2])
        self.balanca(0, "500")
        self.assertTrue(self.pedir("pagina.digitar_peso", texto="501"))
        self.bastao(CHIPS[3])
        self.balanca(500, 500)
        self.assertEqual(self.pesos(), ["400", "350", "501", ""])

    def test_repetido_pesar_de_novo_e_tirar(self):
        self.comecar()
        self.balanca(400, 400)
        self.bastao(CHIPS[0])
        self.assertEqual(self.bastao(CHIPS[0]), "Já está na venda")
        self.assertEqual(self.app.painel["cor"], textos.REPETIDO)
        item = self.pagina()["ultimos"][0]["id"]
        self.pedir("pagina.pesar_de_novo", item_id=item)
        self.balanca(410, 410)
        self.assertEqual(self.pesos(), ["410"])
        self.pedir("pagina.apagar")
        self.assertEqual(self.pesos(), [])
        self.bastao(CHIPS[0])
        self.balanca(410, 410)
        self.assertEqual(self.pesos(), ["410"], "tirado e lido de novo, ainda na balança")

    def test_chip_sem_perfil(self):
        self.comecar()
        self.bastao(CHIPS[4])
        animal = R.animal_do_brinco(self.db, CHIPS[4])
        self.assertIsNotNone(animal)
        self.pedir("pagina.apagar")
        self.assertIsNone(R.animal_do_brinco(self.db, CHIPS[4]), "o perfil criado na leitura sai junto")
        self.bastao(CHIPS[4])
        R.corrigir_animal(self.db, R.animal_do_brinco(self.db, CHIPS[4])["id"], lote="Dez")
        self.pedir("pagina.apagar")
        self.assertIsNotNone(R.animal_do_brinco(self.db, CHIPS[4]), "com histórico, fica")
        self.assertTrue(self.db.verificar_integridade()["ok"])

    def test_vendido_nao_entra_de_novo_e_reabrir(self):
        self.comecar(preco="")
        self.bastao(CHIPS[0])
        self.pedir("pagina.finalizar")
        self.pedir("app.abrir", pagina="venda")
        self.comecar()
        self.assertEqual(self.bastao(CHIPS[0]), "Já foi vendido")
        primeira = V.listar(self.db)[1]["id"]
        with self.assertRaises(R.ErroRebanho):
            V.reabrir(self.db, primeira)                    # há outra em andamento
        self.pedir("pagina.cancelar")
        self.pedir("pagina.anteriores")
        self.na_janela("reabrir", venda_id=primeira)
        self.assertEqual(self.situacoes()[0], "rebanho")
        self.assertEqual(self.pagina()["animais"], 1)

    def test_sobrevive_ao_fechamento_e_abre_no_inicio(self):
        self.comecar()
        self.bastao(CHIPS[0])
        self.pedir("app.abrir", pagina="inicio")
        self.assertEqual(self.pagina()["modos"][1]["aberto"], "Venda em andamento")
        self.app.paginas["venda"].venda_id = None           # como num programa recém-aberto
        self.pedir("app.escolher_modo", modo="gado")
        self.assertEqual((self.tela()["pagina"], self.pagina()["animais"]), ("venda", 1))

    def test_combinado_erros_e_balanca_na_tela(self):
        with self.assertRaises(Recado):
            self.comecar(preco="abc")
        with self.assertRaises(R.ErroRebanho):
            self.comecar(data="31/02/2026")
        self.assertIsNone(V.aberta(self.db))
        self.comecar(preco="")
        self.bastao(CHIPS[0])
        for ruim in ("5", "9000", "abc"):
            with self.assertRaises(R.ErroRebanho):
                self.pedir("pagina.digitar_peso", texto=ruim)
        self.pedir("pagina.digitar_peso", texto="450.5 kg")
        self.assertEqual(self.pagina()["valor"], "")
        self.pedir("pagina.ver_combinado")
        self.na_janela("salvar", tipo="cabeca", preco="3.500,00", comprador="Outro", data="")
        self.assertEqual(self.pagina()["valor"], "R$ 3.500,00")
        self.balanca("120.5")
        self.assertEqual({k: self.tela()["balanca"][k] for k in ("estado", "kg", "estavel")},
                         {"estado": "conectado", "kg": "120,5", "estavel": False})
        self.app.fila.put(("balanca", "procurando", "Procurando"))
        self.app.processar_fila()
        self.assertEqual((self.tela()["balanca"]["kg"], self.app.aviso["cor"]), ("", textos.ERRO))

    def test_relatorio_e_planilha(self):
        self.comecar(tipo="kg", preco="10,50")
        self.bastao(CHIPS[0])
        self.pedir("pagina.digitar_peso", texto="402,5")
        self.bastao(CHIPS[1])
        self.pedir("pagina.finalizar")
        html = relatorios.relatorio_venda(self.db, 1)
        for texto in ("Comprador Teste", "402,5", "R$ 4.226,25", "sem peso", "R$ 10,50 por kg vivo"):
            self.assertIn(texto, html)
        self.pedir("pagina.anteriores")
        caminho = os.path.join(tempfile.mkdtemp(), "v.csv")
        self.na_janela("planilha", venda_id=1, caminho=caminho)
        with open(caminho, encoding="utf-8-sig") as f:
            self.assertIn("4226,25", f.read())
        json.dumps(self.janela())

    def test_contas(self):
        self.assertEqual(textos.em_kg(Decimal("16402.5")), "16.402,5")
        self.assertEqual(textos.em_kg(Decimal("16402.0")), "16.402")
        self.assertEqual(V.peso_escrito(400.0), "400")
        self.assertEqual(P.valor(P.ler("cabeca", "3500"), ""), 350000)

    # ------------------------- do celular -------------------------
    def do_celular(self, *vendas):
        from testes.test_celular import gravar
        self.pedir("app.abrir", pagina="celular")
        return self.pedir("app.trazer_do_celular", caminho=gravar(os.path.join(tempfile.mkdtemp(), "c.json"), extra={"vendas": list(vendas)}))

    VENDA = {"chave": "abc", "fazenda": "Modelo", "comprador": "Do campo", "documento": "GTA 1", "preco": "arroba:30000:50",
             "data": "2026-12-20", "observacao": "", "inicio": "2026-12-20 08:00:00", "fim": "2026-12-20 09:00:00"}

    def passou(self, chip, kg, **extra):
        return {"chip": chip, "kg": kg, "da_balanca": True, "passou_em": "2026-12-20 08:10:00", **extra}

    def test_venda_do_celular(self):
        R.mudar_situacao(self.db, self.animais[1], "morto")
        venda = {**self.VENDA, "animais": [self.passou(CHIPS[0], "402,5"), self.passou(CHIPS[1], ""), self.passou(CHIPS[5], "390"),
                                           self.passou(CHIPS[2], "9999"), self.passou("123", "300")]}
        r = self.do_celular(venda)
        self.assertEqual((r["vendas"], r["animais"], r["sem_efeito"], r["ignoradas"]), (1, 1, 1, 2))
        self.assertEqual(self.situacoes(), ["vendido", "morto", "rebanho"])
        evento = next(e for e in R.linha_do_tempo(self.db, self.animais[0]) if e["tipo"] == R.BAIXA)
        self.assertEqual((evento["data"][:10], evento["descricao"]), ("2026-12-20", "Vendido · para Do campo · 402,5 kg · R$ 4.025,00"))
        self.assertEqual(self.do_celular(venda)["vendas"], 0, "de novo não duplica")
        self.assertIn("abc", V.chaves_recebidas(self.db))
        V.reabrir(self.db, 1)
        self.assertEqual(self.do_celular(venda)["vendas"], 0, "reaberta aqui, a do celular não entra por cima")
        V.cancelar(self.db, 1)
        self.assertEqual(self.do_celular(venda)["vendas"], 0, "nem depois de cancelada")
        self.assertTrue(self.db.verificar_integridade()["ok"])

    def test_venda_do_celular_incompleta_recusa_tudo(self):
        for errada in ({"chave": ""}, {"data": "ontem"}, {"preco": "x"}, {"fim": None}):
            with self.assertRaises(Recado):
                self.do_celular({**self.VENDA, "animais": [self.passou(CHIPS[0], "400")], **errada})
        self.assertEqual((V.listar(self.db), self.situacoes()), ([], ["rebanho"] * 3))


if __name__ == "__main__":
    unittest.main()
