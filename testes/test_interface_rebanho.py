"""Rebanho na interface: identificar, transferir, contar, a lista e a ficha, como a tela pede."""

import os
import tempfile
import unittest

import testes  # noqa: F401
from inventario import contagem as C
from inventario import estoque as E
from inventario import rebanho as R
from inventario.interface import textos
from testes.test_interface import ComPrograma

CHIP = "901025000000001"
CHIP2 = "901025000000002"


class TestInterfaceRebanho(ComPrograma):
    def setUp(self):
        super().setUp()
        self.boa_vista = R.salvar_fazenda(self.db, "Boa Vista")
        self.santa_rita = R.salvar_fazenda(self.db, "Santa Rita")
        for tag in (CHIP, CHIP2, "V-AMARELO-R08"):
            self.db.salvar_brinco(tag, status="ativo")
        self.pedir("app.abrir", pagina="identificar")

    @property
    def painel(self):
        return self.app.painel

    def test_a_pagina_aberta_decide_o_destino_do_bastao(self):
        self.assertEqual(self.app.config["pagina_gado"], "identificar")
        self.bastao(CHIP)
        self.assertEqual(self.db.contagens()[1], 0, "no Rebanho, a leitura não vira leitura de estoque")
        self.assertEqual(self.pagina()["chip"], "901 025000000001")
        self.pedir("app.abrir", pagina="entrada")
        self.bastao(CHIP2)
        self.assertEqual(self.db.contagens()[1], 1, "no Estoque, a leitura é registrada na sessão")
        self.pedir("app.abrir", pagina="identificar")
        self.assertEqual(self.pagina()["chip"], "901 025000000001", "o chip continua à espera do número")

    def test_dados_que_se_repetem_ficam_guardados(self):
        self.assertEqual((self.painel["titulo"], self.pagina()["resumo"]), ("Escolha a fazenda", ""))
        self.pedir("pagina.mudar_fixos", fazenda_id=self.boa_vista, raca=" Nelore ", sexo="F", pedir_marca=False)
        self.assertEqual(self.painel["titulo"], "Leia o chip")
        self.assertEqual(self.pagina()["resumo"], "Boa Vista  ·  Fêmea  ·  Nelore")
        self.assertFalse(self.pagina()["pedir_marca"])
        self.assertEqual(self.app.config["rebanho_raca"], "Nelore")

    def test_contagem_nao_perde_animal_com_a_ficha_aberta(self):
        aid = R.identificar_animal(self.db, self.boa_vista, chip=CHIP)["animal_id"]
        self.pedir("app.abrir", pagina="contagem")
        cid = self.pedir("pagina.iniciar", fazenda_id=self.boa_vista)
        self.pedir("pagina.ficha", animal_id=aid)
        self.bastao(CHIP)
        self.assertEqual(C.resumo(self.db, cid)["contados"], 1)

    def test_identificar_animal_com_bastao_e_teclado(self):
        self.pedir("pagina.mudar_fixos", fazenda_id=self.boa_vista, raca="Nelore", sexo="F")
        self.bastao(CHIP)
        self.assertEqual(self.painel["cor"], textos.NOVO)
        self.assertFalse(self.pagina()["chip_novo"])
        self.assertTrue(self.pedir("pagina.gravar", chip="901 025000000001", numero="r08", marca="47"))
        self.assertEqual(R.contar(self.db), (1, 1))
        a = R.animal(self.db, 1)
        self.assertEqual((a["chip"], a["visual"], a["marca_fogo"], a["sexo"], a["raca"], a["fazenda"]),
                         (CHIP, "V-AMARELO-R08", "47", "F", "Nelore", "Boa Vista"))
        self.assertEqual(self.db.brinco(CHIP)["status"], E.APLICADO_NO_ANIMAL)
        self.assertEqual((self.painel["cor"], self.painel["frase"], self.painel["numero"]),
                         (textos.OK, "Animal nº 1 gravado", "R08"))
        d = self.pagina()
        self.assertEqual((d["chip"], d["gravados"], len(d["ultimos"])), ("", 1, 1), "pronto para o próximo")

        self.pedir("pagina.escolher_cor", cor="Azul")           # brinco que não estava no estoque é cadastrado
        self.pedir("pagina.gravar", numero="15")
        self.assertEqual(R.animal(self.db, 2)["visual"], "V-AZUL-15")
        self.assertIn("não estava no estoque", self.painel["detalhe"])

        self.pedir("pagina.apagar")                             # Cmd+Z
        self.assertEqual(R.contar(self.db), (1, 1))
        self.assertIsNone(self.db.brinco("V-AZUL-15"))
        self.pedir("pagina.apagar", animal_id=1)
        self.assertEqual(R.contar(self.db), (0, 0))
        self.assertEqual(self.db.brinco(CHIP)["status"], "ativo")
        self.assertTrue(self.db.verificar_integridade()["ok"])

    def test_identificar_recusa_e_explica(self):
        self.assertFalse(self.pedir("pagina.gravar", numero="R08"))
        self.assertIn("fazenda", self.painel["frase"])
        self.pedir("pagina.mudar_fixos", fazenda_id=self.boa_vista)
        self.assertFalse(self.pedir("pagina.gravar"))           # nada informado
        self.assertIn("pelo menos uma identificação", self.painel["frase"])
        self.assertFalse(self.pedir("pagina.gravar", chip="123"))
        self.assertIn("15 dígitos", self.painel["frase"])
        self.assertFalse(self.pedir("pagina.gravar", numero="1-2!"))
        self.assertIn("inválido", self.painel["frase"])
        self.pedir("pagina.gravar", chip=CHIP, marca="9")
        self.bastao(CHIP)                                       # o mesmo chip de novo
        self.assertEqual((self.painel["cor"], self.painel["frase"]), (textos.REPETIDO, "Já está no animal nº 1"))
        self.assertEqual(self.pagina()["chip"], "")
        self.db.salvar_brinco(CHIP2, status="perdido")
        self.bastao(CHIP2)
        self.assertIn("consta como perdido", self.painel["detalhe"])
        self.assertEqual(R.contar(self.db), (1, 1))

    def test_nova_fazenda_pela_tela(self):
        self.pedir("pagina.nova_fazenda")
        with self.assertRaises(R.ErroRebanho):                  # sem nome
            self.na_janela("salvar", nome="")
        self.na_janela("salvar", nome="Fazenda Nova", municipio="Rio Verde")
        self.assertIsNone(self.janela())
        self.assertIn("Fazenda Nova", self.pagina()["resumo"], "a nova já fica escolhida")
        self.pedir("app.abrir", pagina="fazendas")
        self.assertEqual(len(self.ids()), 3)

    def test_transferir_lendo_em_sequencia_e_desfazer(self):
        R.identificar_animal(self.db, self.boa_vista, chip=CHIP, visual="V-AMARELO-R08")
        R.identificar_animal(self.db, self.boa_vista, chip=CHIP2, marca_fogo="47")
        self.pedir("app.abrir", pagina="transferir")
        self.bastao(CHIP)                           # sem destino escolhido
        self.assertEqual(self.painel["cor"], textos.ERRO)
        self.assertIn("destino", self.painel["frase"])
        self.pedir("pagina.escolher", fazenda_id=self.santa_rita, pasto="Mangueiro")
        self.assertEqual(self.bastao(CHIP), "Foi para Santa Rita")
        self.assertTrue(self.pedir("pagina.digitar", texto="47"))       # pela marca de fogo
        self.assertEqual([R.animal(self.db, i)["fazenda"] for i in (1, 2)], ["Santa Rita", "Santa Rita"])
        self.assertEqual(R.animal(self.db, 1)["pasto"], "Mangueiro")
        self.assertEqual(self.bastao(CHIP), "Já está em Santa Rita")
        self.assertFalse(self.pedir("pagina.digitar", texto="999"))
        self.assertIn("Nenhum animal", self.painel["frase"])
        self.assertIn("não está em nenhum animal", self.bastao("901025000000077"))
        self.assertEqual(len(self.pagina()["ultimos"]), 2)
        self.pedir("pagina.apagar")
        self.assertEqual(R.animal(self.db, 2)["fazenda"], "Boa Vista")
        self.assertEqual(self.pagina()["feitos"], 1)
        self.assertTrue(self.db.verificar_integridade()["ok"])

    def test_lista_de_animais_busca_e_transferencia_dos_marcados(self):
        R.identificar_animal(self.db, self.boa_vista, chip=CHIP, raca="Nelore")
        R.identificar_animal(self.db, self.santa_rita, marca_fogo="47", raca="Angus")
        self.pedir("app.abrir", pagina="animais")
        self.assertEqual(len(self.ids()), 2)
        self.pedir("pagina.buscar", texto="angus")
        self.assertEqual(self.ids(), [2])
        self.pedir("pagina.buscar", fazenda_id=self.boa_vista)
        self.assertEqual(self.ids(), [1])
        arquivo = os.path.join(tempfile.mkdtemp(), "a.csv")
        self.pedir("pagina.exportar", caminho=arquivo)
        with open(arquivo, encoding="utf-8-sig") as f:
            self.assertIn("Nelore", f.read())
        self.pedir("pagina.transferir", ids=[1])
        with self.assertRaises(R.ErroRebanho):      # sem fazenda: fica aberta
            self.na_janela("confirmar")
        self.na_janela("confirmar", fazenda_id=self.santa_rita)
        self.assertIsNone(self.janela())
        self.assertEqual(R.animal(self.db, 1)["fazenda"], "Santa Rita")
        self.assertEqual(self.ids(), [], "saiu do filtro da Boa Vista")

    def test_contagem_passando_o_bastao(self):
        for n, fazenda, lote in ((1, self.boa_vista, "L1"), (2, self.boa_vista, "L1"), (3, self.boa_vista, "L2"),
                                 (4, self.santa_rita, "L1")):
            R.identificar_animal(self.db, fazenda, chip=f"90102500000001{n}", lote=lote, marca_fogo=f"M{n}")
        self.pedir("app.abrir", pagina="contagem")
        self.assertEqual(self.bastao("901025000000011"), "Nenhuma contagem em andamento")
        self.assertIsNone(self.pedir("pagina.iniciar")) # sem fazenda
        boa = next(f for f in self.pagina()["fazendas"] if f["id"] == self.boa_vista)
        self.assertEqual(boa["lotes"], ["L1", "L2"])
        cid = self.pedir("pagina.iniciar", fazenda_id=self.boa_vista, lote="L1", responsavel="Zé",
                         observacao="curral novo")
        d = self.pagina()
        self.assertEqual((d["andando"], d["contados"], d["esperados"]), (True, 0, 2))

        self.assertEqual(self.bastao("901025000000011"), "Contado")
        self.assertEqual(self.painel["detalhe"], "lote L1  ·  Falta 1")
        self.bastao("901025000000011")
        self.assertEqual(self.painel["cor"], textos.REPETIDO)
        self.assertEqual(self.bastao("901025000000013"), "De outro lote")
        self.assertEqual(self.bastao("901025000000014"), "De outra fazenda")
        self.assertIn("sem animal", self.bastao("901025000000099").lower())
        self.assertEqual([n for _k, _nome, n in self.pagina()["listas"]], [1, 1, 3])
        self.pedir("pagina.ver_lista", lista="faltando")
        self.assertEqual(len(self.janela()["dados"]["tabela"]["linhas"]), 1)

        self.pedir("pagina.apagar")                 # Cmd+Z tira o chip sem animal
        self.na_janela("ver", lista="fora")
        self.assertEqual(len(self.janela()["dados"]["tabela"]["linhas"]), 2)
        self.assertTrue(self.pedir("pagina.digitar", texto="m2"))       # o que faltava, pela marca de fogo
        self.assertEqual(self.painel["frase"], "Contado. Não falta nenhum!")

        # o programa fecha e abre no meio da contagem: ela continua de onde parou
        self.app.paginas["contagem"].contagem_id = None
        self.pedir("app.abrir", pagina="contagem")
        self.assertEqual(self.app.paginas["contagem"].contagem_id, cid)
        self.assertEqual(self.painel["detalhe"], "Continue de onde parou.")

        self.assertEqual(self.pedir("pagina.trazer_de_fora"), 2)
        self.assertEqual(R.animal(self.db, 4)["fazenda"], "Boa Vista")
        self.assertEqual((self.pagina()["contados"], self.pagina()["esperados"]), (4, 4))
        self.pedir("pagina.anotar", observacao="tudo certo")
        pasta = self.app.config["pasta_relatorios"] = tempfile.mkdtemp()
        totais = self.pedir("pagina.finalizar")
        self.assertEqual((totais["contados"], totais["faltando"]), (4, 0))
        self.assertEqual(self.painel["numero"], "4 de 4")
        self.assertEqual(os.listdir(pasta), [], "finalizar não emite nada sem pedir...")
        self.pedir("pagina.relatorio")
        self.assertEqual(len(os.listdir(pasta)), 1, "...e o relatório fica a um clique")
        c = C.contagem(self.db, cid)
        self.assertTrue(c["fim"])
        self.assertEqual((c["observacao"], c["responsavel"]), ("tudo certo", "Zé"))
        self.pedir("pagina.anteriores")
        self.assertIn("4 de 4", self.janela()["dados"]["tabela"]["linhas"][0]["valores"])
        self.assertTrue(self.db.verificar_integridade()["ok"])

    def test_finalizar_com_faltantes(self):
        R.identificar_animal(self.db, self.boa_vista, chip=CHIP)
        self.pedir("app.abrir", pagina="contagem")
        cid = self.pedir("pagina.iniciar", fazenda_id=self.boa_vista)
        self.assertEqual(self.pagina()["faltando"], 1, "é o que a tela usa para pedir a confirmação")
        self.assertEqual(self.pedir("pagina.finalizar")["faltando"], 1)
        self.assertEqual(self.painel["detalhe"], "1 ficou faltando")
        self.assertEqual([a["id"] for a in C.faltando(self.db, cid)], [1])

    def test_ficha_mostra_o_historico_e_anota_correcoes(self):
        aid = R.identificar_animal(self.db, self.boa_vista, chip=CHIP, marca_fogo="47", raca="Nelore")["animal_id"]
        R.transferir(self.db, aid, self.santa_rita, "Mangueiro")
        self.pedir("app.abrir", pagina="animais")
        self.bastao(CHIP)                           # em Animais, ler o chip abre a ficha
        d = self.janela()["dados"]
        self.assertEqual((d["id"], d["fazenda"], d["pasto"]), (aid, "Santa Rita", "Mangueiro"))
        eventos = [e["nome"] for e in d["eventos"]]
        self.assertEqual(eventos[0], "Transferência")
        self.assertEqual(sorted(eventos[1:]), ["Entrada", "Identificação"])
        self.assertEqual([(f["nome"], bool(f["ate"])) for f in d["fazendas"]], [("Santa Rita", False), ("Boa Vista", True)])
        self.assertEqual(d["brincos"][0]["ate"], "", "em uso")
        self.assertEqual(sorted(self.na_janela("salvar", raca="Angus", sexo="F")), ["raca", "sexo"])
        self.assertEqual(self.janela()["dados"]["eventos"][0]["nome"], "Correção da ficha")
        self.assertEqual(R.animal(self.db, aid)["sexo"], "F")
        self.na_janela("fechar")
        self.bastao(CHIP2)                          # chip sem animal: vai para Identificar, já preenchido
        self.assertEqual((self.app.pagina, self.pagina()["chip"]), ("identificar", "901 025000000002"))


del ComPrograma     # senão o unittest o carregaria outra vez por este módulo

if __name__ == "__main__":
    unittest.main()
