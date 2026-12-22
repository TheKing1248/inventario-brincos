"""Módulo Rebanho na interface: barra de módulos, tela de campo, transferência, lista e ficha."""

import os
import tempfile
import tkinter as tk
import unittest
from unittest import mock

import testes  # noqa: F401
from inventario import caminhos
from inventario import contagem as C
from inventario import estoque as E
from inventario import rebanho as R
from inventario.interface import janela_principal as J
from inventario.interface.rebanho import ficha
from inventario.interface.rebanho.fazendas import editar_fazenda
from inventario.interface.rebanho.transferir import transferir_selecionados

CHIP = "901025000000001"
CHIP2 = "901025000000002"


class TestInterfaceRebanho(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.mkdtemp()
        mock.patch.object(caminhos, "ARQ_BANCO", os.path.join(pasta, "inventario.db")).start()
        mock.patch.object(caminhos, "ARQ_CONFIG", os.path.join(pasta, "config.json")).start()
        self.root = tk.Tk()
        self.root.withdraw()
        mock.patch("inventario.interface.janela_principal.tocar_som").start()
        mock.patch.object(J.App, "_perguntar_relatorio", return_value=True).start()
        mock.patch("inventario.interface.util.subprocess.Popen").start()
        self.app = J.App(self.root, iniciar_bastao=False)
        self.db = self.app.db
        self.boa_vista = R.salvar_fazenda(self.db, "Boa Vista")
        self.santa_rita = R.salvar_fazenda(self.db, "Santa Rita")
        for tag in (CHIP, CHIP2, "V-AMARELO-R08"):
            self.db.salvar_brinco(tag, status="ativo")
        self.app.abrir("identificar")
        self.mod = self.app.area_rebanho
        self.tela = self.mod.aba_identificar
        self.tela.cb_fazenda.set("Boa Vista")

    def tearDown(self):
        mock.patch.stopall()
        self.app.cancelar_tarefas()
        self.root.destroy()

    def bastao(self, tag):
        self.mod._ultima = ("", 0.0)
        self.app.leitura_do_bastao(tag, "FDXB", tag)
        self.root.update()

    def test_barra_lateral_troca_a_tela_e_o_destino_do_bastao(self):
        app = self.app
        self.assertEqual((app.modulo, self.tela.winfo_manager(), app.tela_estoque.winfo_manager()),
                         ("rebanho", "pack", ""))
        self.assertEqual(app.config["pagina"], "identificar")
        self.bastao(CHIP)
        self.assertEqual(self.db.contagens()[1], 0, "no Rebanho, a leitura não vira leitura de estoque")
        self.assertEqual(self.tela.var_chip.get(), "901 025000000001")
        app.abrir("entrada")
        self.assertEqual((self.tela.winfo_manager(), app.tela_estoque.winfo_manager()), ("", "pack"))
        self.assertTrue(self.root.bind("<Command-Key-8>"))
        app._ultimo_evento = ("", 0)
        app.leitura_do_bastao(CHIP2, "FDXB", CHIP2)
        self.assertEqual(self.db.contagens()[1], 1, "no Estoque, a leitura é registrada na sessão")

    def test_dados_que_se_repetem_ficam_recolhidos(self):
        tela = self.tela
        self.assertTrue(tela.quadro_fixos.winfo_manager(), "sem fazenda guardada, os campos já vêm abertos")
        tela.cb_raca.set("Nelore")
        self.bastao(CHIP)
        tela.gravar()
        self.assertFalse(tela.quadro_fixos.winfo_manager(), "depois de gravar, viram uma linha de resumo")
        self.assertIn("Boa Vista", tela.lbl_fixos.cget("text"))
        self.assertIn("Nelore", tela.lbl_fixos.cget("text"))
        tela.var_pedir_marca.set(False)
        tela._mostrar_marca()
        self.assertFalse(tela.ent_marca.winfo_manager())

    def test_contagem_nao_perde_animal_com_a_ficha_aberta(self):
        aid = R.identificar_animal(self.db, self.boa_vista, chip=CHIP)["animal_id"]
        self.app.abrir("contagem")
        aba = self.mod.aba_contagem
        aba.cb_fazenda.set("Boa Vista")
        cid = aba.iniciar()
        win = ficha.abrir(self.app, aid)
        self.bastao(CHIP)
        self.assertEqual(C.resumo(self.db, cid)["contados"], 1)
        win.fechar()

    def test_identificar_animal_com_bastao_e_teclado(self):
        tela = self.tela
        for tecla in ("<Return>", "<KP_Enter>", "<Down>", "<Up>", "<Command-z>", "<Escape>"):
            self.assertTrue(tela.ent_numero.bind(tecla), tecla)
        tela.cb_raca.set("Nelore")
        tela.var_sexo.set("F")
        self.bastao(CHIP)
        self.assertIn("está no estoque", tela.lbl_estado_chip.cget("text"))
        tela.var_numero.set("r08")
        self.assertEqual(tela.var_numero.get(), "R08")
        tela._enter("numero")                       # com marca de fogo ligada, o Enter passa para ela
        self.assertEqual(R.contar(self.db), (0, 0))
        tela.var_marca.set("47")
        tela._enter("marca")
        self.assertEqual(R.contar(self.db), (1, 1))
        a = R.animal(self.db, 1)
        self.assertEqual((a["chip"], a["visual"], a["marca_fogo"], a["sexo"], a["raca"], a["fazenda"]),
                         (CHIP, "V-AMARELO-R08", "47", "F", "Nelore", "Boa Vista"))
        self.assertEqual(self.db.brinco(CHIP)["status"], E.APLICADO_NO_ANIMAL)
        self.assertIn("GRAVADO", tela.lbl_resultado.cget("text"))
        self.assertEqual((tela.var_chip.get(), tela.var_numero.get(), tela.var_marca.get()), ("", "", ""))
        self.assertEqual(len(tela.tv.get_children()), 1)
        self.assertIn("Gravados agora: 1  ·  1 no rebanho", tela.lbl_contador.cget("text"))
        self.assertEqual(self.app.config["rebanho_raca"], "Nelore", "os campos fixos ficam guardados")

        # sem marca de fogo, o Enter no número já grava; a seta troca a cor; brinco novo é cadastrado
        tela.var_pedir_marca.set(False)
        tela.cores.passo(1)
        self.assertEqual(tela.cor, "Azul")
        tela.var_numero.set("15")
        tela._enter("numero")
        self.assertEqual(R.animal(self.db, 2)["visual"], "V-AZUL-15")
        self.assertIn("não estavam no estoque", tela.lbl_resultado.cget("text"))

        tela.apagar(ultimo=True)                    # Cmd+Z
        self.assertEqual(R.contar(self.db), (1, 1))
        self.assertIsNone(self.db.brinco("V-AZUL-15"))
        tela.tv.selection_set(tela.tv.get_children()[0])
        tela.apagar()
        self.assertEqual(R.contar(self.db), (0, 0))
        self.assertEqual(self.db.brinco(CHIP)["status"], "ativo")
        self.assertTrue(self.db.verificar_integridade()["ok"])

    def test_identificar_recusa_e_explica(self):
        tela = self.tela
        tela.cb_fazenda.set("")
        tela.var_numero.set("R08")
        self.assertIsNone(tela.gravar())
        self.assertIn("fazenda", tela.lbl_resultado.cget("text"))
        tela.cb_fazenda.set("Boa Vista")
        tela.var_numero.set("")
        self.assertIsNone(tela.gravar())            # nada informado
        self.assertIn("pelo menos uma identificação", tela.lbl_resultado.cget("text"))
        tela.var_chip.set("123")
        self.assertIsNone(tela.gravar())
        self.assertIn("15 dígitos", tela.lbl_resultado.cget("text"))
        tela.limpar_campos()
        self.bastao(CHIP)
        tela.gravar()
        self.bastao(CHIP)                           # o mesmo chip de novo
        self.assertIn("já está no animal nº 1", tela.lbl_resultado.cget("text"))
        self.assertEqual(tela.var_chip.get(), "")
        self.db.salvar_brinco(CHIP2, status="perdido")
        self.bastao(CHIP2)
        self.assertIn("consta como perdido", tela.lbl_resultado.cget("text"))
        self.assertEqual(R.contar(self.db), (1, 1))

    def test_nova_fazenda_pela_tela(self):
        win = editar_fazenda(self.app, ao_salvar=lambda i: None)
        win.salvar()                                # sem nome
        self.assertTrue(self.app.dialogo_aberto)
        win.campos["nome"].insert(0, "Fazenda Nova")
        win.campos["municipio"].insert(0, "Rio Verde")
        win.salvar()
        self.assertFalse(self.app.dialogo_aberto)
        self.assertIn("Fazenda Nova", [f["nome"] for f in R.listar_fazendas(self.db)])
        self.mod.aba_fazendas.atualizar()
        self.assertEqual(len(self.mod.aba_fazendas.tv.get_children()), 3)

    def test_transferir_lendo_em_sequencia_e_desfazer(self):
        R.identificar_animal(self.db, self.boa_vista, chip=CHIP, visual="V-AMARELO-R08")
        R.identificar_animal(self.db, self.boa_vista, chip=CHIP2, marca_fogo="47")
        self.app.abrir("transferir")
        self.root.update()
        aba = self.mod.aba_transferir
        self.bastao(CHIP)                           # sem destino escolhido
        self.assertIn("destino", aba.lbl_resultado.cget("text"))
        aba.cb_fazenda.set("Santa Rita")
        aba.cb_pasto.set("Mangueiro")
        self.bastao(CHIP)
        self.assertIn("TRANSFERIDO", aba.lbl_resultado.cget("text"))
        aba.var_texto.set("47")                     # pela marca de fogo, digitada
        aba.digitado()
        self.assertEqual([R.animal(self.db, i)["fazenda"] for i in (1, 2)], ["Santa Rita", "Santa Rita"])
        self.assertEqual(R.animal(self.db, 1)["pasto"], "Mangueiro")
        self.bastao(CHIP)
        self.assertIn("já está em Santa Rita", aba.lbl_resultado.cget("text"))
        aba.var_texto.set("999")
        aba.digitado()
        self.assertIn("Nenhum animal", aba.lbl_resultado.cget("text"))
        self.bastao("901025000000077")
        self.assertIn("não está em nenhum animal", aba.lbl_resultado.cget("text"))
        self.assertEqual(len(aba.tv.get_children()), 2)
        aba.desfazer(ultimo=True)
        self.assertEqual(R.animal(self.db, 2)["fazenda"], "Boa Vista")
        self.assertEqual(len(aba.tv.get_children()), 1)
        self.assertTrue(self.db.verificar_integridade()["ok"])

    def test_lista_de_animais_busca_e_transferencia_dos_selecionados(self):
        R.identificar_animal(self.db, self.boa_vista, chip=CHIP, raca="Nelore")
        R.identificar_animal(self.db, self.santa_rita, marca_fogo="47", raca="Angus")
        self.app.abrir("animais")
        self.root.update()
        aba = self.mod.aba_animais
        self.assertEqual(len(aba.tv.get_children()), 2)
        aba.var_busca.set("angus")
        self.assertEqual(aba.tv.get_children(), ("2",))
        aba.var_busca.set("")
        aba.cb_fazenda.set("Boa Vista")
        aba.atualizar()
        self.assertEqual(aba.tv.get_children(), ("1",))
        aba.tv.selection_set("1")
        win = transferir_selecionados(self.app, aba.selecionados(), ao_terminar=lambda n: self.app.atualizar_tudo())
        win.confirmar()                             # sem fazenda: fica aberta
        self.assertTrue(self.app.dialogo_aberto)
        win.cb_fazenda.set("Santa Rita")
        win.confirmar()
        self.assertFalse(self.app.dialogo_aberto)
        self.assertEqual(R.animal(self.db, 1)["fazenda"], "Santa Rita")
        self.assertEqual(aba.tv.get_children(), (), "saiu do filtro da Boa Vista")

    def test_contagem_passando_o_bastao(self):
        for n, fazenda, lote in ((1, self.boa_vista, "L1"), (2, self.boa_vista, "L1"), (3, self.boa_vista, "L2"),
                                 (4, self.santa_rita, "L1")):
            R.identificar_animal(self.db, fazenda, chip=f"90102500000001{n}", lote=lote, marca_fogo=f"M{n}")
        self.app.abrir("contagem")
        self.root.update()
        aba = self.mod.aba_contagem
        self.bastao("901025000000011")              # sem contagem aberta
        self.assertIn("Nenhuma contagem em andamento", aba.lbl_resultado.cget("text"))
        aba.cb_fazenda.set("")
        self.assertIsNone(aba.iniciar())            # sem fazenda
        aba.cb_fazenda.set("Boa Vista")
        aba._fazenda_mudou()
        self.assertEqual(list(aba.cb_lote["values"]), ["(fazenda inteira)", "L1", "L2"])
        aba.cb_lote.set("L1")
        aba.ent_responsavel.insert(0, "Zé")
        aba.ent_obs.insert(0, "curral novo")
        cid = aba.iniciar_ou_finalizar()
        self.assertEqual(aba.lbl_placar.cget("text"), "0 de 2   ·   faltam 2")
        self.assertFalse(aba.quadro_inicio.winfo_manager(), "com a contagem andando, a fazenda não muda")

        self.bastao("901025000000011")
        self.assertIn("CONTADO: nº 1", aba.lbl_resultado.cget("text"))
        self.bastao("901025000000011")
        self.assertIn("Já contado", aba.lbl_resultado.cget("text"))
        self.bastao("901025000000013")
        self.assertIn("DE OUTRO LOTE", aba.lbl_resultado.cget("text"))
        self.bastao("901025000000014")
        self.assertIn("DE OUTRA FAZENDA", aba.lbl_resultado.cget("text"))
        self.bastao("901025000000099")
        self.assertIn("CHIP SEM ANIMAL", aba.lbl_resultado.cget("text"))
        self.assertEqual(aba.lbl_placar.cget("text"), "1 de 2   ·   faltam 1   ·   2 de fora   ·   1 sem animal")
        self.assertEqual([aba.listas.rotulo(c) for c in ("contados", "faltando", "fora")],
                         ["Contados (1)", "Faltando (1)", "Fora do esperado (3)"])
        self.assertEqual(len(aba.tv_faltando.get_children()), 1)

        aba.apagar(ultimo=True)                     # Cmd+Z tira o chip sem animal
        self.assertEqual(len(aba.tv_fora.get_children()), 2)
        aba.var_texto.set("m2")                     # o que faltava, digitado pela marca de fogo
        aba.digitado()
        self.assertIn("TODOS OS 2 ESPERADOS FORAM CONTADOS", aba.lbl_resultado.cget("text"))

        # o programa fecha e abre no meio da contagem: ela continua de onde parou
        aba.contagem_id = None
        aba.atualizar()
        self.assertEqual(aba.contagem_id, cid)
        self.assertEqual(aba.ent_responsavel.get(), "Zé")
        self.assertIn("em andamento", aba.lbl_resultado.cget("text"))

        with mock.patch("inventario.interface.rebanho.contagem.messagebox.askyesno", return_value=True):
            self.assertEqual(aba.trazer_de_fora(), 2)
        self.assertEqual(R.animal(self.db, 4)["fazenda"], "Boa Vista")
        self.assertEqual(aba.lbl_placar.cget("text"), "4 de 4   ·   faltam 0")
        aba.ent_obs.delete(0, "end")
        aba.ent_obs.insert(0, "tudo certo")
        with mock.patch("inventario.interface.rebanho.contagem.relatorios.gerar_contagem") as gerar:
            totais = aba.iniciar_ou_finalizar()
            gerar.assert_not_called()               # finalizar não faz pergunta...
            aba.bt_relatorio.invoke()               # ...e o relatório fica a um clique
        gerar.assert_called_once_with(self.app, cid, abrir_depois=True)
        self.assertEqual((totais["contados"], totais["faltando"]), (4, 0))
        c = C.contagem(self.db, cid)
        self.assertTrue(c["fim"])
        self.assertEqual(c["observacao"], "tudo certo")
        self.assertIsNone(aba.contagem_id)
        self.assertEqual(str(aba.cb_fazenda.cget("state")), "readonly")
        win = aba.abrir_anteriores()
        self.assertEqual(win.tv.item(win.tv.get_children()[0], "values")[7], "4")
        win.fechar()
        self.assertTrue(self.db.verificar_integridade()["ok"])

    def test_finalizar_com_faltantes_pede_confirmacao(self):
        R.identificar_animal(self.db, self.boa_vista, chip=CHIP)
        aba = self.mod.aba_contagem
        aba.atualizar()
        aba.cb_fazenda.set("Boa Vista")
        cid = aba.iniciar()
        with mock.patch("inventario.interface.rebanho.contagem.messagebox.askyesno", return_value=False):
            self.assertIsNone(aba.finalizar())
        self.assertEqual(aba.contagem_id, cid, "sem confirmar, a contagem continua aberta")
        with mock.patch("inventario.interface.rebanho.contagem.messagebox.askyesno", return_value=True), \
                mock.patch("inventario.interface.rebanho.contagem.relatorios.gerar_contagem"):
            self.assertEqual(aba.finalizar()["faltando"], 1)
        self.assertEqual([a["id"] for a in C.faltando(self.db, cid)], [1])

    def test_ficha_mostra_o_historico_e_anota_correcoes(self):
        aid = R.identificar_animal(self.db, self.boa_vista, chip=CHIP, marca_fogo="47", raca="Nelore")["animal_id"]
        R.transferir(self.db, aid, self.santa_rita, "Mangueiro")
        self.app.abrir("animais")
        self.root.update()
        self.bastao(CHIP)                           # na aba Animais, ler o chip abre a ficha
        self.assertTrue(self.app.dialogo_aberto)
        self.app.dialogo_aberto = False
        win = ficha.abrir(self.app, aid)
        self.assertIn("Santa Rita · pasto Mangueiro", win.lbl_onde.cget("text"))
        eventos = [win.tv_tempo.item(i, "values")[1] for i in win.tv_tempo.get_children()]
        self.assertEqual(eventos[0], "Transferência")
        self.assertEqual(sorted(eventos[1:]), ["Entrada", "Identificação"])
        fazendas = [win.tv_fazendas.item(i, "values") for i in win.tv_fazendas.get_children()]
        self.assertEqual([f[0] for f in fazendas], ["Santa Rita", "Boa Vista"])
        self.assertEqual(fazendas[0][3], "(está aqui)")
        self.assertEqual(win.tv_brincos.item(win.tv_brincos.get_children()[0], "values")[2], "(em uso)")
        win.campos["raca"].set("Angus")
        win.campos["sexo"].set("Fêmea")
        self.assertEqual(sorted(win.salvar()), ["raca", "sexo"])
        self.assertEqual(win.tv_tempo.item(win.tv_tempo.get_children()[0], "values")[1], "Correção da ficha")
        self.assertEqual(R.animal(self.db, aid)["sexo"], "F")
        win.fechar()
        self.assertFalse(self.app.dialogo_aberto)


if __name__ == "__main__":
    unittest.main()
