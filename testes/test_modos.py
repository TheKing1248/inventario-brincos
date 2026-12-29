"""Os dois modos do programa, a troca de brinco fora de um manejo, os registros novos e a baixa do animal."""

import unittest
from datetime import date, timedelta

from inventario import contagem as C
from inventario import exportacao, fertili
from inventario import manejo as M
from inventario import rebanho as R
from inventario.interface import textos
from testes.test_interface import ComPrograma

CHIPS = [f"9000000000001{n:02d}" for n in range(6)]


class TestModos(ComPrograma):
    def setUp(self):
        super().setUp()
        self.fazenda = R.salvar_fazenda(self.db, "Modelo")

    def animal(self, chip, **dados):
        feito = R.identificar_animal(self.db, self.fazenda, chip=chip, **dados)
        return feito["animal_id"]

    def test_cada_modo_tem_so_as_paginas_dele(self):
        self.pedir("app.abrir", pagina="inicio")
        self.assertEqual([m["modo"] for m in self.pagina()["modos"]], ["estoque", "gado", "campo"])
        self.pedir("app.escolher_modo", modo="estoque")
        self.assertEqual([p for p, _ in self.tela()["paginas"]], ["entrada", "saida", "conferencia", "brincos"])
        self.pedir("app.abrir", pagina="inicio")
        self.pedir("app.escolher_modo", modo="gado")
        self.assertEqual(self.tela()["pagina"], "contagem")
        self.assertNotIn("entrada", dict(self.tela()["paginas"]))
        self.pedir("app.abrir", pagina="celular")
        self.assertEqual(self.tela()["modo"], "gado", "o que serve aos dois não tira do modo")

    def test_o_modo_abre_no_trabalho_que_ficou_aberto(self):
        self.pedir("app.abrir", pagina="manejo")
        self.pedir("pagina.iniciar", tipo="vacina", fazenda_id=self.fazenda, produto="Raiva")
        self.pedir("app.abrir", pagina="animais")
        self.pedir("app.abrir", pagina="inicio")
        self.assertEqual(self.pagina()["modos"][1]["aberto"], "Manejo em andamento")
        self.pedir("app.escolher_modo", modo="gado")
        self.assertEqual(self.tela()["pagina"], "manejo")

    def test_bastao_no_inicio_so_consulta(self):
        self.animal(CHIPS[0])
        for chip, pagina in ((CHIPS[0], "animais"), (CHIPS[1], "brincos")):
            self.pedir("app.abrir", pagina="inicio")
            self.bastao(chip)
            self.assertEqual(self.tela()["pagina"], pagina)
        self.assertEqual(self.db.contagens()[1], 0)

    def test_contagem_mostra_o_animal_e_troca_o_brinco(self):
        a = self.animal(CHIPS[0], marca_fogo="77", categoria="Vaca", lote="Dez")
        self.animal(CHIPS[1])
        self.pedir("app.abrir", pagina="contagem")
        self.app.paginas["contagem"].contagem_id = C.iniciar(self.db, self.fazenda)
        self.bastao(CHIPS[0])
        self.assertIn("Vaca", self.app.painel["detalhe"])
        self.assertIn("Falta 1", self.app.painel["detalhe"])
        self.pedir("pagina.trocar_brinco")
        self.pedir("pagina.digitar", texto="77")
        self.assertTrue(self.pagina()["escolhido"])
        self.bastao(CHIPS[1])
        self.assertEqual(self.app.painel["cor"], textos.ERRO, "brinco de outro animal não serve")
        self.assertTrue(self.pagina()["escolhido"], "continua à espera do brinco certo")
        self.bastao(CHIPS[2])
        self.assertEqual(R.animal(self.db, a)["chip"], CHIPS[2])
        self.assertEqual(self.pagina()["voltar"]["pagina"], "contagem")
        self.pedir("pagina.desfazer")
        self.assertEqual(R.animal(self.db, a)["chip"], CHIPS[0])
        self.assertIsNotNone(C.aberta(self.db))

    def test_conferir_o_brinco_novo_nao_comeca_outra_troca(self):
        a = self.animal(CHIPS[0])
        self.pedir("app.abrir", pagina="trocar")
        self.bastao(CHIPS[0])
        self.bastao(CHIPS[1])
        self.app.esquecer_repeticao()
        self.bastao(CHIPS[1])
        self.assertFalse(self.pagina()["escolhido"])
        self.assertTrue(self.pagina()["pode_desfazer"])
        self.bastao(CHIPS[2])               # um brinco solto não entra no animal
        self.assertEqual(R.animal(self.db, a)["chip"], CHIPS[1])
        self.pedir("pagina.desfazer")
        self.assertEqual(R.animal(self.db, a)["chip"], CHIPS[0])

    def test_baixa_de_animal_ja_contado(self):
        a, b, _ = (self.animal(c) for c in CHIPS[:3])
        contagem = C.iniciar(self.db, self.fazenda)
        C.registrar_chip(self.db, contagem, CHIPS[0])
        C.registrar_chip(self.db, contagem, CHIPS[1])
        R.mudar_situacao(self.db, a, "vendido")
        C.rever(self.db, contagem)
        certo = {"esperados": 3, "contados": 2, "faltando": 1, "de_fora": 0, "sem_animal": 0}
        self.assertEqual(C.resumo(self.db, contagem), certo)
        R.mudar_situacao(self.db, a, "rebanho")
        self.assertEqual(C.resumo(self.db, contagem), certo, "voltar ao rebanho não conta duas vezes")
        R.mudar_situacao(self.db, b, "morto")
        self.assertEqual(C.finalizar(self.db, contagem), certo)

    def test_troca_avulsa_nao_se_continua(self):
        a = self.animal(CHIPS[0])
        M.trocar_avulso(self.db, R.animal(self.db, a), CHIPS[1], M.PERDIDO)
        troca = M.listar(self.db)[0]["id"]
        with self.assertRaises(M.ErroManejo):
            M.reabrir(self.db, troca)
        self.assertIsNone(M.aberto(self.db))
        self.pedir("app.abrir", pagina="manejo")
        self.pedir("pagina.iniciar", tipo="vacina", fazenda_id=self.fazenda, produto="Raiva")
        self.bastao(CHIPS[1])
        M.trocar_avulso(self.db, R.animal(self.db, a), CHIPS[2], M.PERDIDO)
        self.pedir("pagina.finalizar")
        self.assertEqual([m["id"] for m in M.listar(self.db) if not M.pode_continuar(self.db, m)], [troca])

    def test_registros_do_fertili(self):
        a = self.animal(CHIPS[0], numero_fertili="A1")
        for tipo, campos, valor, por_extenso in (
                (M.PARTO, {}, ["12", ""], "cria 12"), (M.PARTO, {}, "", "Sem número"),
                (M.MONTA, {"produto": "Touro 5"}, None, ""), (M.ESCORE, {}, "3,5", "3,5"), (M.TONUS, {}, "2", "2"),
                (M.OVARIOS, {}, ["", "CL"], "direito CL"), (M.GENETICA, {"produto": "Ultrassom"}, "Boa", "Boa"),
                (M.ORDENHA, {}, ["8", "6,50"], "8 kg, 6,5 kg"), (M.DIAGNOSTICO, {}, "p 60", "Prenha 60 dias")):
            with self.subTest(tipo=tipo, valor=valor):
                self.pedir("app.abrir", pagina="manejo")
                self.pedir("pagina.outro")
                self.pedir("pagina.iniciar", tipo=tipo, fazenda_id=self.fazenda, **campos)
                m = M.aberto(self.db)
                self.bastao(CHIPS[0])
                if valor is not None:
                    self.pedir("pagina.responder", valor=valor)
                self.assertEqual(M.valor_por_extenso(tipo, M.itens(self.db, m["id"])[0]["valor"]), por_extenso)
                self.pedir("pagina.finalizar")
        blocos = {b["tela"]: b["linhas"] for b in fertili.pendentes(self.db)}
        self.assertEqual(blocos[fertili.OVARIOS][0][2:], ("", "CL"))
        self.assertEqual(blocos[fertili.ORDENHAS][0][2:], ("8", "6,5", ""))
        self.assertEqual(blocos[fertili.GESTACAO][0][2:], ("Prenha", "", "60"))
        for tela, linhas in blocos.items():
            self.assertEqual({len(l) for l in linhas}, {len(fertili.COLUNAS_DA_TELA[tela])}, tela)
        self.assertEqual(R.animal(self.db, a)["numero_fertili"], "A1")

    def test_valores_errados_sao_recusados(self):
        for tipo, valor in ((M.ESCORE, "6"), (M.ESCORE, ""), (M.ORDENHA, ["", "5"]), (M.OVARIOS, ["", ""]),
                            (M.DIAGNOSTICO, "prenha 400"), (M.TONUS, ["1", "2"])):
            with self.subTest(tipo=tipo, valor=valor), self.assertRaises(M.ErroManejo):
                M.ler_valor(tipo, valor)

    def test_muco_vai_junto_com_a_inseminacao(self):
        self.animal(CHIPS[0], numero_fertili="A1")
        self.pedir("app.abrir", pagina="manejo")
        self.pedir("pagina.iniciar", tipo=M.IATF, fazenda_id=self.fazenda, data=f"{date.today() - timedelta(10):%d/%m/%Y}")
        self.bastao(CHIPS[0])
        self.pedir("pagina.finalizar")
        self.pedir("pagina.outro")
        self.pedir("pagina.iniciar", tipo=M.IATF, fazenda_id=self.fazenda, iatf_id=self.pagina()["iatfs"][0]["id"], dia=10)
        self.pedir("pagina.acrescentar", tipo=M.MUCO)
        self.bastao(CHIPS[0])
        self.pedir("pagina.responder", valor=["Limpo", "Sim"])
        self.pedir("pagina.finalizar")
        linhas = next(b["linhas"] for b in fertili.pendentes(self.db) if b["tela"] == fertili.INSEMINACAO)
        self.assertEqual(linhas[0][4:6], ("Limpo", "Sim"))
        # o muco não aparece de novo à parte, e segue a inseminação ao marcar e desmarcar
        telas = lambda blocos: [b["tela"] for b in blocos]
        self.assertNotIn(None, telas(fertili.pendentes(self.db)))
        inseminacao = next(b for b in fertili.pendentes(self.db) if b["tela"] == fertili.INSEMINACAO)
        fertili.marcar_lancados(self.db, inseminacao["itens"])
        self.assertEqual(telas(fertili.pendentes(self.db)), [fertili.IMPLANTE])
        self.assertEqual(telas(fertili.lancados(self.db)), [fertili.INSEMINACAO])
        fertili.marcar_lancados(self.db, inseminacao["itens"], lancado=False)
        self.assertEqual(telas(fertili.lancados(self.db)), [])
        self.assertNotIn(None, telas(fertili.pendentes(self.db)))

    def test_muco_sem_inseminacao_fica_para_lancar_a_mao(self):
        self.animal(CHIPS[0], numero_fertili="A1")
        self.pedir("app.abrir", pagina="manejo")
        self.pedir("pagina.outro")
        self.pedir("pagina.iniciar", tipo=M.MUCO, fazenda_id=self.fazenda)
        self.bastao(CHIPS[0])
        self.pedir("pagina.responder", valor=["Limpo", "Sim"])
        self.pedir("pagina.finalizar")
        self.assertEqual([b["tela"] for b in fertili.pendentes(self.db)], [None])

    def test_dar_baixa_e_voltar(self):
        a = self.animal(CHIPS[0], marca_fogo="77")
        self.pedir("app.abrir", pagina="animais")
        self.bastao(CHIPS[0])
        with self.assertRaises(M.ErroManejo):
            self.na_janela("dar_baixa", situacao="morto", data="01/01/2099")
        self.na_janela("dar_baixa", situacao="morto", data=f"{date.today() - timedelta(3):%d/%m/%Y}", motivo="Raio")
        self.assertEqual((R.animal(self.db, a)["situacao"], R.contar(self.db)[0]), ("morto", 0))
        self.animal(CHIPS[1], marca_fogo="77")
        with self.assertRaises(R.ErroRebanho):  # a marca já é de outro animal do rebanho
            self.na_janela("dar_baixa", situacao="rebanho")
        self.assertEqual(R.animal(self.db, a)["situacao"], "morto")

    def test_dados_do_registro_ficam_na_ficha_e_na_planilha(self):
        a = self.animal(CHIPS[0])
        self.pedir("app.abrir", pagina="animais")
        self.bastao(CHIPS[0])
        campos = self.janela()["dados"]["campos"]
        self.na_janela("salvar", **{**campos, "pai": "Trovão", "rgd": "123", "peso_nascer": "32"})
        animal = R.animal(self.db, a)
        self.assertEqual((animal["pai"], animal["rgd"], animal["peso_nascer"]), ("Trovão", "123", "32"))
        self.assertIn("Trovão", str(exportacao.tabelas(self.db)))


if __name__ == "__main__":
    unittest.main()
