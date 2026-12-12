"""Teste da interface completa, sem bastão: simula leituras e confere o que aparece na tela."""

import os
import tempfile
import tkinter as tk
import unittest
from unittest import mock

import testes  # noqa: F401
from inventario import caminhos
from inventario.interface import janela_principal as J


def achar(widget, classe):
    for filho in widget.winfo_children():
        if isinstance(filho, classe):
            yield filho
        yield from achar(filho, classe)


class TestInterface(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.mkdtemp()      # banco novo para cada teste
        mock.patch.object(caminhos, "ARQ_BANCO", os.path.join(pasta, "inventario.db")).start()
        mock.patch.object(caminhos, "ARQ_CONFIG", os.path.join(pasta, "config.json")).start()
        self.root = tk.Tk()
        self.root.withdraw()
        mock.patch("inventario.interface.janela_principal.tocar_som").start()
        # a pergunta "emitir relatório?" responde sim sozinha nos testes
        self.resposta_auto = mock.patch.object(J.App, "_perguntar_relatorio", return_value=True)
        self.resposta_auto.start()
        mock.patch("inventario.interface.util.subprocess.Popen").start()
        self.app = J.App(self.root, iniciar_bastao=False)

    def tearDown(self):
        mock.patch.stopall()
        self.app.cancelar_tarefas()
        self.root.destroy()

    def ler(self, tag):
        self.app._ultimo_evento = ("", 0)
        self.app.registrar_tag(tag, "FDXB", tag)
        self.root.update()
        return self.app.painel.lbl_info.cget("text")

    def test_fluxo_entrada_saida_conferencia(self):
        app = self.app
        app.var_modo.set("entrada")
        app.trocar_modo()
        self.assertIn("ADICIONADO", self.ler("901025000000001"))
        self.assertIn("Já lido", self.ler("901025000000001"))
        self.assertEqual(app.painel.lbl_estoque.cget("text"), "Em estoque: 1")

        app.var_modo.set("saida")
        app.trocar_modo()
        self.assertIn("REMOVIDO", self.ler("901025000000001"))
        self.assertIn("NÃO ESTÁ NO CADASTRO", self.ler("901025000000009"))

        app.var_modo.set("conferencia")
        app.trocar_modo()
        self.assertIn("fora do estoque", self.ler("901025000000001"))
        with mock.patch("inventario.interface.janela_principal.lidos_fora.abrir") as janela:
            app.finalizar_sessao()
            janela.assert_called_once()
        self.assertIn("Íntegro", app.ultima_verificacao)

    def test_digitar_brincos_abre_janela_e_cada_enter_vale_como_leitura(self):
        app = self.app
        app.var_modo.set("entrada")
        app.trocar_modo()
        self.assertTrue(self.root.bind("<F3>"), "F3 abre a janela pela tela principal")
        self.assertEqual(app.bt_digitar.cget("text"), "⌨️  Digitar brincos (F3)")
        app.bt_digitar.invoke()
        j = app._janela_digitar
        self.root.update()
        self.assertTrue(j.sessao)
        self.assertIn("ENTRA no estoque", j.lbl_modo.cget("text"))
        j.mudar_cor(1)                              # seta: Azul
        j.var_numero.set("0077")
        j.inserir()                                 # Enter
        self.assertEqual(j.var_numero.get(), "", "o campo fica pronto para o próximo")
        self.assertEqual(app.painel.lbl_tag.cget("text"), "Azul nº 0077")
        self.assertEqual(app.db.brinco("V-AZUL-0077")["cor"], "Azul")
        self.assertIn("V-AZUL-0077", app.aba_cadastro.tv.get_children())
        self.assertIn("ADICIONADO", j.lbl_resultado.cget("text"))
        self.assertEqual(len(app.db.leituras_sessao(app.sessao_id)), 1, "vale como leitura da sessão")
        self.assertFalse(any(isinstance(w, tk.Toplevel) and w is not j.win for w in self.root.winfo_children()),
                         "não abre outra janela pedindo o cadastro")

        j.var_numero.set("0077")                    # o mesmo número logo em seguida: responde, não ignora
        j.inserir()
        self.assertIn("Já", j.lbl_resultado.cget("text"))
        j.var_numero.set("0078")
        j.inserir()
        self.assertEqual(len(j.tv.get_children()), 3)

        app.var_modo.set("saida")                   # trocar o modo com a janela aberta
        app.trocar_modo()
        j.var_numero.set("0078")
        j.inserir()
        self.assertIn("REMOVIDO", j.lbl_resultado.cget("text"))
        self.assertIn("SAI do estoque", j.lbl_modo.cget("text"))
        self.assertNotEqual(app.db.brinco("V-AZUL-0078")["status"], "ativo")
        j.fechar()
        self.assertFalse(app.dialogo_aberto)

    def test_apagar_brinco_inserido_desfaz_a_leitura(self):
        app = self.app
        app.db.salvar_brinco("901025000000050", descricao="Mimosa", lote="A", status="ativo")
        app.var_modo.set("entrada")
        app.trocar_modo()
        j = app.digitar_brincos()
        for n in ("201", "202", "203"):
            j.var_numero.set(n)
            j.inserir()
        j.var_numero.set("202")                     # o mesmo de novo: "já lido"
        j.inserir()
        sid = app.sessao_id
        total = lambda: app.db.con.execute("SELECT COUNT(*) FROM leituras WHERE sessao_id=?", (sid,)).fetchone()[0]
        self.assertEqual((total(), app.db.em_estoque()), (4, 4))
        self.assertEqual(j.bt_apagar.cget("text"), "Apagar último")

        j.desfazer()                                # Cmd+Z: sai só a leitura repetida; o brinco fica
        self.assertEqual((total(), len(j.registros)), (3, 3))
        self.assertIsNotNone(app.db.brinco("V-AMARELO-202"))

        linha_201 = next(r["iid"] for r in j.registros if r["tag"] == "V-AMARELO-201")
        j.tv.selection_set(linha_201)               # clicar numa linha e Apagar
        self.root.update()
        self.assertEqual(j.bt_apagar.cget("text"), "Apagar selecionado")
        j.apagar()
        self.assertIsNone(app.db.brinco("V-AMARELO-201"), "criado pela leitura: sai do cadastro")
        self.assertEqual((total(), app.db.em_estoque()), (2, 3))
        self.assertEqual(j.inseridos, ["V-AMARELO-202", "V-AMARELO-203"])
        self.assertIn("Apagado", j.lbl_resultado.cget("text"))
        self.assertNotIn("V-AMARELO-201", app.aba_cadastro.tv.get_children())
        self.assertEqual(len(app.aba_leituras.tv.get_children()), 2, "a aba Leituras acompanha")

        j.var_numero.set("202")                     # apagar a primeira leitura leva junto a repetida de depois
        j.inserir()
        j.tv.selection_set(next(r["iid"] for r in j.registros if r["tag"] == "V-AMARELO-202"))
        j.apagar()
        self.assertIsNone(app.db.brinco("V-AMARELO-202"))
        self.assertEqual((total(), j.inseridos), (1, ["V-AMARELO-203"]))

        app.var_modo.set("saida")                   # saída de um brinco que já existia: apagar devolve ao estoque
        app.trocar_modo()
        j.alternar_tipo()
        j.var_numero.set("901025000000050")
        j.inserir()
        self.assertNotEqual(app.db.brinco("901025000000050")["status"], "ativo")
        j.desfazer()
        b = app.db.brinco("901025000000050")
        self.assertEqual((b["status"], b["descricao"], b["lote"]), ("ativo", "Mimosa", "A"))
        j.fechar()

    def test_leitura_do_bastao_abre_a_janela_e_aparece_nela(self):
        app = self.app
        app.var_modo.set("entrada")
        app.trocar_modo()
        self.assertIsNone(app._janela_digitar)
        app.fila.put(("tag", "901025000000061", "FDXB", "bruto"))
        app._processar_fila()
        self.root.update()
        j = app._janela_digitar
        self.assertTrue(j and j.aberta and j.sessao, "a primeira leitura abre a janela")
        self.assertEqual(j.inseridos, ["901025000000061"])
        self.assertIn("ADICIONADO", j.lbl_resultado.cget("text"))
        app._ultimo_evento = ("", 0)
        app.leitura_do_bastao("901025000000062", "FDXB", "bruto")
        self.assertEqual(len(j.registros), 2, "as leituras seguintes entram na mesma janela")
        self.assertIs(app._janela_digitar, j)
        app.leitura_do_bastao("901025000000062", "FDXB", "bruto")       # repetição imediata do bastão
        self.assertEqual(len(j.registros), 2, "a repetição ignorada não entra na lista")
        j.desfazer()                                # leitura do bastão também pode ser apagada
        self.assertIsNone(app.db.brinco("901025000000062"))
        j.fechar()

        app.editar_brinco("901025000000061")        # com outra janela aberta, a leitura é gravada sem abrir nada
        self.root.update()
        app._ultimo_evento = ("", 0)
        app.leitura_do_bastao("901025000000063", "FDXB", "bruto")
        self.assertIsNotNone(app.db.brinco("901025000000063"))
        self.assertFalse(app._janela_digitar.aberta)
        self.assertEqual(app.painel.lbl_tag.cget("text"), "901 025000000063", "aparece na faixa de resumo")

    def test_janelas_abrem_sem_erro(self):
        from inventario.interface.dialogos import banco_dados
        banco_dados.abrir(self.app)
        self.app.editar_brinco(None)
        self.app.dialogo_aberto = False
        self.app.abrir_debug()
        self.root.update()
        titulos = {w.title() for w in achar(self.root, tk.Toplevel)}
        self.assertTrue({"Banco de dados", "Cadastrar brinco"} <= titulos, titulos)

    def test_relatorios_gerados(self):
        app = self.app
        app.config["pasta_relatorios"] = tempfile.mkdtemp()
        app.var_modo.set("entrada")
        app.trocar_modo()
        self.ler("901025000000001")
        app.finalizar_sessao()
        from inventario.interface.dialogos import relatorios
        relatorios.gerar_geral(app, app.db.verificar_integridade(), "abc123")
        arquivos = sorted(os.listdir(app.config["pasta_relatorios"]))
        self.assertEqual(len(arquivos), 2, arquivos)
        with open(os.path.join(app.config["pasta_relatorios"], arquivos[-1]), encoding="utf-8") as f:
            geral = f.read()
        self.assertIn("901 025000000001", geral)
        self.assertIn("abc123", geral)

    def test_erro_num_evento_nao_para_a_leitura(self):
        app = self.app
        app.root.after_cancel(app._id_fila)
        with mock.patch.object(app, "registrar_tag", side_effect=[RuntimeError("disk I/O error"), None]) as reg:
            app.fila.put(("tag", "901025000000001", "FDXB", "bruto"))
            app.fila.put(("tag", "901025000000002", "FDXB", "bruto"))
            app._processar_fila()
            self.assertEqual(reg.call_count, 2, "o segundo brinco tem de ser processado")
        self.assertIn("Erro", app.painel.lbl_tag.cget("text"))
        app.root.after_cancel(app._id_fila)

    def test_relatorio_so_com_confirmacao(self):
        self.resposta_auto.stop()                              # aqui vale a pergunta de verdade
        app = self.app
        app.config["pasta_relatorios"] = tempfile.mkdtemp()
        app.config["abrir_relatorio"] = False
        app.var_modo.set("entrada")
        app.trocar_modo()
        self.ler("901025000000001")
        with mock.patch("inventario.interface.janela_principal.messagebox.askyesno", return_value=False) as p:
            app._encerrar_sessao(verificar=False)
        p.assert_called_once()
        self.assertEqual(os.listdir(app.config["pasta_relatorios"]), [], "usuário disse não: nada emitido")
        app.var_modo.set("saida")
        app.trocar_modo()
        self.ler("901025000000001")
        with mock.patch("inventario.interface.janela_principal.messagebox.askyesno", return_value=True):
            app._encerrar_sessao(verificar=False)
        self.assertEqual(len(os.listdir(app.config["pasta_relatorios"])), 1, "usuário disse sim: emitido")

    def test_cadastro_seleciona_varios_e_a_leitura_nao_desmarca(self):
        app = self.app
        tags = [f"90102500000000{i}" for i in range(1, 6)]
        for t in tags:
            app.db.salvar_brinco(t, descricao=t[-1])
        app.atualizar_tudo()
        aba = app.aba_cadastro
        self.assertEqual(str(aba.tv.cget("selectmode")), "extended")
        aba.tv.selection_set(tags[1:4])
        self.root.update()
        self.assertIn("3 selecionado(s)", aba.lbl_total.cget("text"))
        self.assertIn("Excluir 3", aba.bt_excluir.cget("text"))
        self.assertTrue(aba.bt_editar.instate(["disabled"]), "editar só com um brinco selecionado")
        self.ler(tags[0])                    # uma leitura refaz as tabelas: a seleção tem de ficar
        self.assertEqual(sorted(aba.tv.selection()), tags[1:4])

    def test_cadastro_exclui_os_selecionados_de_uma_vez(self):
        app = self.app
        tags = [f"90102500000000{i}" for i in range(1, 6)]
        for t in tags:
            app.db.salvar_brinco(t)
        app.atualizar_tudo()
        aba = app.aba_cadastro
        aba.tv.selection_set(tags[1:4])
        with mock.patch("inventario.interface.abas.cadastro.messagebox.askyesno", return_value=False) as pergunta:
            aba.excluir()
        self.assertIn("Excluir 3 brincos", pergunta.call_args[0][1])
        self.assertEqual(app.db.contagens()[0], 5, "sem confirmar, nada é excluído")
        with mock.patch("inventario.interface.abas.cadastro.messagebox.askyesno", return_value=True):
            aba.excluir()
        self.assertEqual([b["tag"] for b in app.db.listar_brincos()], [tags[0], tags[4]])
        self.assertEqual(aba.tv.selection(), ())
        aba.selecionar_todos()
        self.assertEqual(len(aba.tv.selection()), 2)

    def test_cadastro_rapido_insere_em_sequencia_so_com_o_teclado(self):
        from inventario import identificacao as ID
        app = self.app
        j = app.cadastro_rapido()
        self.root.update()
        self.assertEqual((j.tipo, j.cor), (ID.VISUAL, "Amarelo"))
        j.var_numero.set("101")
        j.inserir()                                 # Enter grava...
        self.assertEqual(j.var_numero.get(), "", "...e o campo fica pronto para o próximo")
        j.mudar_cor(1)                              # seta: próxima cor
        j.var_numero.set("102")
        j.inserir()
        j.mudar_cor(-2)                             # dá a volta na lista
        self.assertEqual(j.cor, "Roxo")
        j.var_numero.set("103")
        j.inserir()
        self.assertEqual(j.inseridos, ["V-AMARELO-101", "V-AZUL-102", "V-ROXO-103"])
        self.assertEqual([b["status"] for b in app.db.listar_brincos()], ["ativo"] * 3)
        self.assertEqual(len(app.aba_cadastro.tv.get_children()), 3, "a aba Cadastro acompanha")

        j.var_numero.set("101")                     # repetido na mesma cor: recusa sem janela de aviso
        j.mudar_cor(1)
        self.assertEqual(j.cor, "Amarelo")
        j.inserir()
        self.assertIn("já está cadastrado", j.lbl_resultado.cget("text"))
        self.assertEqual(app.db.contagens()[0], 3)
        self.assertEqual(j.var_numero.get(), "101", "o número recusado fica para corrigir")

        j.desfazer()
        self.assertIsNone(app.db.brinco("V-ROXO-103"))
        self.assertEqual(len(j.inseridos), 2)
        j.tv.selection_set(j.registros[0]["iid"])   # apagar o selecionado, não o último
        j.apagar()
        self.assertIsNone(app.db.brinco("V-AMARELO-101"))
        self.assertEqual(j.inseridos, ["V-AZUL-102"])
        j.var_numero.set("101")
        j.inserir()

        j.alternar_tipo()                           # F2: brinco com chip
        j.var_numero.set("12345")
        j.inserir()
        self.assertIn("15 dígitos", j.lbl_resultado.cget("text"))
        j.var_numero.set("901025000000777")
        j.cb_lote.set("L9")
        j.inserir()
        self.assertEqual(app.db.brinco("901025000000777")["lote"], "L9")
        self.assertEqual(app.db.brinco("901025000000777")["tipo"], ID.ELETRONICO)

        j.fechar()
        self.assertFalse(app.dialogo_aberto)
        j2 = app.cadastro_rapido()                  # lembra as últimas escolhas
        self.assertEqual((j2.tipo, j2.cor, j2.cb_lote.get()), (ID.ELETRONICO, "Amarelo", "L9"))
        j2.fechar()

    def test_cadastro_rapido_teclas_ligadas_e_setas_trocam_a_cor(self):
        j = self.app.cadastro_rapido()
        self.root.update()
        # a janela de teste fica escondida e não recebe teclas: confere as ligações e chama o que elas chamam
        for tecla in ("<Return>", "<KP_Enter>", "<F2>", "<Escape>", "<Command-z>"):
            self.assertTrue(j.win.bind(tecla), tecla)
        for tecla in ("<Down>", "<Right>", "<Up>", "<Left>"):
            self.assertTrue(j.ent.bind(tecla), tecla)
        self.assertEqual(j._seta(1), "break", "a seta não pode mexer no cursor do campo")
        self.assertEqual(j.cor, "Azul")
        j._seta(-1)
        self.assertEqual(j.cor, "Amarelo")
        j.fechar()

    def test_tabela_ordena_pelo_titulo_e_mantem_a_ordem(self):
        from inventario.interface import tema
        app = self.app
        for t, nome in (("901025000000001", "Zebu"), ("901025000000002", "Amora"), ("901025000000003", "Mimosa")):
            app.db.salvar_brinco(t, descricao=nome)
        app.atualizar_tudo()
        tv = app.aba_cadastro.tv
        tema.ordenar(tv, "Descrição")
        self.assertEqual([tv.set(i, "Descrição") for i in tv.get_children()], ["Amora", "Mimosa", "Zebu"])
        tema.ordenar(tv, "Descrição")
        self.assertEqual([tv.set(i, "Descrição") for i in tv.get_children()], ["Zebu", "Mimosa", "Amora"])
        app.atualizar_tudo()                 # a ordem escolhida continua depois de atualizar
        self.assertEqual([tv.set(i, "Descrição") for i in tv.get_children()], ["Zebu", "Mimosa", "Amora"])
        self.assertEqual(tema.cabecalhos(tv)[4], "Descrição", "a seta da ordenação não vai para a planilha")
        self.assertLess(tema._chave_de_ordem("9"), tema._chave_de_ordem("10"))
        self.assertLess(tema._chave_de_ordem("31/01/2026 10:00"), tema._chave_de_ordem("01/02/2026 09:00"))

    def test_botao_retomar_ultima_sessao(self):
        app = self.app
        self.assertIn("disabled", app.bt_retomar.state(), "sem nenhuma sessão ainda, não há o que retomar")
        app.var_modo.set("entrada")
        app.trocar_modo()
        self.ler("901025000000071")
        self.ler("901025000000072")
        sid = app.sessao_id
        self.assertIn("disabled", app.bt_retomar.state(), "com sessão aberta o botão fica desligado")
        app.finalizar_sessao()
        self.assertIsNone(app.sessao_id)
        self.assertNotIn("disabled", app.bt_retomar.state())
        self.assertIn(f"nº {sid}", app.bt_retomar.cget("text"))

        app.var_modo.set("conferencia")             # o modo volta a ser o da sessão retomada
        app.trocar_modo()
        app.bt_retomar.invoke()
        self.assertEqual(app.sessao_id, sid)
        self.assertEqual(app.var_modo.get(), "entrada")
        self.assertIsNone(app.db.sessao(sid)["fim"], "a sessão volta a ficar aberta")
        self.assertIn("retomada", app.painel.lbl_info.cget("text"))
        self.assertIn("ADICIONADO", self.ler("901025000000073"))
        self.assertEqual(len(app.db.leituras_sessao(sid)), 3, "as leituras novas entram na mesma sessão")
        self.assertEqual(len(app.db.listar_sessoes()), 1, "não cria sessão nova")
        self.assertIn("disabled", app.bt_retomar.state())

    def test_cmd_q_passa_pelo_fechamento_normal(self):
        if self.root.tk.call("tk", "windowingsystem") != "aqua":
            self.skipTest("só no macOS")
        with mock.patch.object(J.App, "sair") as sair:
            app2 = J.App(self.root, iniciar_bastao=False)      # registra o comando com o sair vigiado
            self.root.tk.eval("::tk::mac::Quit")               # o que o Cmd+Q e o Dock chamam
            sair.assert_called_once()
            app2.cancelar_tarefas()

    def test_inserir_em_lote_na_sessao(self):
        app = self.app
        app.var_modo.set("entrada")
        app.trocar_modo()
        j = app.digitar_brincos()
        j.var_numero.set("0099")                    # um já lido antes do lote
        j.inserir()
        self.assertTrue(j.win.bind("<F4>"), "F4 abre o lote")
        j.abrir_lote()
        self.root.update()
        lote = j.janela_lote
        self.assertIn("disabled", lote.bt_inserir.state(), "sem números não insere")
        lote.var_inicial.set("0098")
        lote.var_final.set("0102")
        lote._seta(1)                               # seta: Azul
        lote._seta(-1)                              # volta: Amarelo
        self.assertIn("5 brinco(s): Amarelo nº 0098 a 0102", lote.lbl_previa.cget("text"))
        lote.var_final.set("0090")
        self.assertIn("menor", lote.lbl_previa.cget("text"))
        self.assertIn("disabled", lote.bt_inserir.state())
        lote.var_final.set("0102")
        lote.confirmar()                            # Enter
        self.assertFalse(lote.aberta)
        self.assertEqual(app.db.em_estoque(), 5)
        self.assertEqual([b["numero_visual"] for b in app.db.listar_brincos()],
                         ["0098", "0099", "0100", "0101", "0102"], "zeros à esquerda mantidos")
        self.assertIn("4 adicionados", j.lbl_resultado.cget("text"))
        self.assertIn("1 sem efeito", j.lbl_resultado.cget("text"))
        self.assertEqual(len(j.registros), 6)
        self.assertEqual(len(app.db.leituras_sessao(app.sessao_id)), 5, "cada brinco do lote é uma leitura")
        self.assertEqual(len(app.aba_leituras.tv.get_children()), 5)

        j.desfazer()                                # cada brinco do lote pode ser apagado
        self.assertIsNone(app.db.brinco("V-AMARELO-0102"))
        self.assertEqual(app.db.em_estoque(), 4)

        with self.assertRaises(ValueError):         # faixa inválida não grava nada
            j.inserir_lote("1", "9999999", "Azul")
        self.assertEqual(app.db.contagens()[0], 4)
        j.inserir_lote("7", "12", "azul")           # sem zeros à esquerda: 7, 8, …, 12
        self.assertIsNotNone(app.db.brinco("V-AZUL-12"))
        self.assertIsNone(app.db.brinco("V-AZUL-07"))
        self.assertEqual(j.cor, "Azul", "a janela fica na cor do lote")
        j.fechar()

    def test_brincos_com_letra_digitados_e_em_lote(self):
        app = self.app
        app.var_modo.set("entrada")
        app.trocar_modo()
        j = app.digitar_brincos()
        j.var_numero.set("r07")                     # digitado em minúsculas
        self.assertEqual(j.var_numero.get(), "R07", "o campo mostra em maiúsculas")
        j.inserir()
        self.assertEqual(app.db.brinco("V-AMARELO-R07")["numero_visual"], "R07")
        j.abrir_lote()
        lote = j.janela_lote
        lote.var_inicial.set("r08")
        lote.var_final.set("R50")
        self.assertEqual(lote.var_inicial.get(), "R08")
        self.assertIn("43 brinco(s): Amarelo nº R08 a R50", lote.lbl_previa.cget("text"))
        lote.var_final.set("S50")
        self.assertIn("as letras têm de ser as mesmas", lote.lbl_previa.cget("text"))
        lote.var_final.set("50")                    # sem repetir a letra
        lote.confirmar()
        self.assertEqual(app.db.em_estoque(), 44)
        self.assertEqual(app.painel.lbl_info.cget("text"), "Amarelo nº R08 a Amarelo nº R50")
        self.assertIn("Lote Amarelo nº R08 a R50: 43 adicionados", j.lbl_resultado.cget("text"))
        numeros = [app.aba_cadastro.tv.set(i, "Nº visual") for i in app.aba_cadastro.tv.get_children()]
        self.assertEqual(sorted(numeros)[:3], ["R07", "R08", "R09"])
        app.aba_cadastro.var_busca.set("r5")        # a busca acha pelo número com letra
        self.root.update()
        self.assertEqual(len(app.aba_cadastro.tv.get_children()), 1)
        j.fechar()

    def test_inserir_em_lote_no_cadastro_pula_os_que_existem(self):
        app = self.app
        app.db.salvar_brinco("V-VERDE-11", descricao="já existia", lote="X")
        j = app.cadastro_rapido()
        j.cb_lote.set("L1")
        self.assertEqual(j.inserir_lote("10", "13", "Verde"), (3, 1))
        self.assertEqual(app.db.brinco("V-VERDE-11")["descricao"], "já existia", "o existente não é mexido")
        self.assertEqual(app.db.brinco("V-VERDE-12")["lote"], "L1")
        self.assertIn("1 já cadastrados", j.lbl_resultado.cget("text"))
        self.assertIsNone(app.sessao_id, "pelo cadastro não abre sessão")
        j.fechar()

    def test_menu_opcoes_liga_e_desliga(self):
        app = self.app
        antes = app.var_som.get()
        app.menu_opcoes.invoke(0)                       # "Som a cada leitura"
        self.assertEqual(app.var_som.get(), not antes)
        self.assertEqual(app.config["som"], not antes)
        rotulos = [app.menu_opcoes.entrycget(i, "label") for i in range(app.menu_opcoes.index("end") + 1)
                   if app.menu_opcoes.type(i) != "separator"]
        self.assertEqual(len(rotulos), 2, "a ficha a cada brinco novo saiu: as leituras vão para a janela")

    def test_novo_com_numero_existente_nao_apaga_o_cadastro(self):
        app = self.app
        app.db.salvar_brinco("901025000000005", descricao="Mimosa", lote="A")
        app.editar_brinco(None)
        self.root.update()
        win = next(w for w in achar(self.root, tk.Toplevel) if w.title() == "Cadastrar brinco")
        campo_chip = next(e for e in achar(win, tk.Entry.__mro__[0]) if "Menlo" in str(e.cget("font")))
        campo_chip.insert(0, "901 025000000005")
        salvar = next(b for b in achar(win, tk.Widget) if b.winfo_class() == "TButton"
                      and str(b.cget("text")).startswith("Salvar"))
        with mock.patch("inventario.interface.dialogos.editar_brinco.messagebox.showwarning") as aviso:
            salvar.invoke()
        aviso.assert_called_once()
        self.assertEqual(app.db.brinco("901025000000005")["descricao"], "Mimosa")

    def test_fechamento_silencioso_e_unico(self):
        from inventario import recuperacao
        app = self.app
        app.config["pasta_relatorios"] = tempfile.mkdtemp()
        self.ler("901025000000001")
        with mock.patch("inventario.interface.janela_principal.messagebox") as caixas:
            app.sair(silencioso=True)
            app.sair(silencioso=True)                 # segundo pedido não faz nada (nem dá erro)
        self.assertEqual(caixas.mock_calls, [], "fechamento a pedido do sistema não pode abrir perguntas")
        self.assertTrue(recuperacao.ler()["fechado_normalmente"])
        self.assertEqual(os.listdir(app.config["pasta_relatorios"]), [],
                         "com a confirmação ligada, o relatório não sai sem alguém para confirmar")
        self.root = tk.Tk()                           # para o tearDown ter o que destruir
        self.root.withdraw()

    def test_sinal_do_sistema_fecha_direito(self):
        import signal
        import time
        from inventario import recuperacao
        anteriores = {s: signal.getsignal(s) for s in (signal.SIGHUP, signal.SIGTERM)}
        try:
            J.atender_sinais_de_encerramento(self.root, {"app": self.app}, intervalo_ms=20)
            self.ler("901025000000001")
            os.kill(os.getpid(), signal.SIGHUP)       # como fechar a janela do Terminal
            fim = time.time() + 3
            while time.time() < fim and not (recuperacao.ler() or {}).get("fechado_normalmente"):
                try:
                    self.root.update()
                except tk.TclError:
                    break
                time.sleep(0.02)
            self.assertTrue(recuperacao.ler()["fechado_normalmente"])
            self.assertTrue(self.app._saindo)
        finally:
            for s, h in anteriores.items():
                signal.signal(s, h)
            self.root = tk.Tk()
            self.root.withdraw()


class TestTelaInicial(unittest.TestCase):
    def test_carrega_e_entrega_preparacao(self):
        from inventario.interface.inicio import TelaInicial
        pasta = tempfile.mkdtemp()
        with mock.patch.object(caminhos, "ARQ_BANCO", os.path.join(pasta, "inventario.db")), \
                mock.patch.object(caminhos, "ARQ_CONFIG", os.path.join(pasta, "config.json")):
            root = tk.Tk()
            root.withdraw()
            recebido = []
            tela = TelaInicial(root, recebido.append)
            for _ in range(60):
                root.update()
                if hasattr(tela, "var_modo"):
                    break
                root.after(50)
            tela.var_modo.set("saida")
            tela._comecar()
            self.assertEqual(len(recebido), 1)
            self.assertTrue(recebido[0].verificacao["ok"])
            self.assertEqual(recebido[0].config["modo"], "saida")
            recebido[0].db.fechar()
            root.destroy()

    def test_banco_ilegivel_oferece_restaurar(self):
        import sqlite3
        from inventario.armazenamento.banco import Banco
        from inventario.interface.inicio import TelaInicial
        pasta = tempfile.mkdtemp()
        bom = Banco(os.path.join(pasta, "bom.db"))
        bom.salvar_brinco("901025000000001")
        copia, _ = bom.backup(os.path.join(pasta, "bk"))
        bom.fechar()
        banco = os.path.join(pasta, "inventario.db")
        with open(banco, "wb") as f:
            f.write(b"lixo" * 500)
        with mock.patch.object(caminhos, "ARQ_BANCO", banco), \
                mock.patch.object(caminhos, "ARQ_CONFIG", os.path.join(pasta, "config.json")), \
                mock.patch("tkinter.filedialog.askopenfilename", return_value=copia), \
                mock.patch("tkinter.messagebox.showinfo"):
            root = tk.Tk()
            root.withdraw()
            recebido = []
            tela = TelaInicial(root, recebido.append)

            def esperar(condicao):
                for _ in range(100):
                    root.update()
                    if condicao():
                        return True
                    root.after(30)
                return False
            self.assertTrue(esperar(lambda: hasattr(tela, "_caixa_falha")), "a falha tem de aparecer, sem travar")
            self.assertFalse(hasattr(tela, "var_modo"))
            tela._restaurar_e_recomecar()
            self.assertTrue(esperar(lambda: hasattr(tela, "var_modo")), "depois de restaurar, o início continua")
            tela._comecar()
            self.assertIsNotNone(recebido[0].db.brinco("901025000000001"))
            self.assertTrue(recebido[0].verificacao["ok"])
            recebido[0].db.fechar()
            root.destroy()


if __name__ == "__main__":
    unittest.main()
