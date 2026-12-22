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
        app.abrir("entrada")
        self.assertIn("ADICIONADO", self.ler("901025000000001"))
        self.assertIn("Já lido", self.ler("901025000000001"))
        self.assertEqual(app.painel.lbl_contador.cget("text"), "1")
        self.assertEqual(app.painel.lbl_contador_txt.cget("text"), "adicionados")

        app.abrir("saida")
        self.assertIn("REMOVIDO", self.ler("901025000000001"))
        self.assertIn("NÃO ESTÁ NO CADASTRO", self.ler("901025000000009"))

        app.abrir("conferencia")
        self.assertIn("fora do estoque", self.ler("901025000000001"))
        app.finalizar_sessao()
        self.assertEqual(app.pagina, "resultado", "a conferência termina mostrando o que falta")
        self.assertFalse([w for w in achar(self.root, tk.Toplevel)], "sem abrir outra janela por cima")
        self.assertIn("Resolver 1 fora do estoque", app.aba_conferencia.bt_resolver.cget("text"))
        self.assertIn("Íntegro", app.ultima_verificacao)

    def test_digitar_na_propria_tela_cada_enter_vale_como_leitura(self):
        app = self.app
        app.abrir("entrada")
        t = app.tela_estoque
        self.assertEqual(t.cab.lbl_titulo.cget("text"), "Entrada")
        for tecla in ("<Return>", "<KP_Enter>", "<F4>", "<Command-z>", "<Down>", "<Right>", "<Up>", "<Left>"):
            self.assertTrue(t.ent.bind(tecla), tecla)
        self.assertEqual(t.cores.passo(1), "break", "a seta não pode mexer no cursor do campo")
        self.assertEqual(t.cor, "Azul")
        t.var_numero.set("0077")
        t.inserir()                                 # Enter
        self.assertEqual(t.var_numero.get(), "", "o campo fica pronto para o próximo")
        self.assertEqual(app.painel.lbl_tag.cget("text"), "Azul nº 0077")
        self.assertEqual(app.db.brinco("V-AZUL-0077")["cor"], "Azul")
        self.assertIn("ADICIONADO", app.painel.lbl_info.cget("text"))
        self.assertEqual(len(app.db.leituras_sessao(app.sessao_id)), 1, "vale como leitura da sessão")
        self.assertFalse([w for w in achar(self.root, tk.Toplevel)], "não abre janela nenhuma")

        t.var_numero.set("0077")                    # o mesmo número logo em seguida: responde, não ignora
        t.inserir()
        self.assertIn("Já", app.painel.lbl_info.cget("text"))
        t.var_numero.set("901 025000000123")        # 15 dígitos: é um chip, sem precisar trocar de tipo
        t.inserir()
        self.assertEqual(app.db.brinco("901025000000123")["tipo"], "eletronico")
        t.var_numero.set("12-34!")
        t.inserir()
        self.assertIn("inválido", app.painel.lbl_info.cget("text"))
        self.assertEqual(app.db.contagens()[0], 2)
        t.cores.passo(-2)                           # dá a volta na lista
        self.assertEqual(t.cor, "Roxo")
        self.assertEqual(app.config["rapido_cor"], "Roxo", "a cor fica guardada")

    def test_olhar_outro_modo_nao_encerra_a_sessao(self):
        app = self.app
        app.abrir("entrada")
        self.ler("901025000000001")
        entrada = app.sessao_id
        app.abrir("saida")
        self.assertIsNone(app.db.sessao(entrada)["fim"], "só olhar não muda nada")
        self.assertIn("em andamento", app.painel.lbl_info.cget("text"))
        self.assertEqual(app.tela_estoque.tv.get_children(), ())
        app.tela_estoque.apagar(ultimo=True)        # Cmd+Z na Saída não pode apagar leitura da Entrada
        self.assertIsNotNone(app.db.brinco("901025000000001"))
        app.abrir("entrada")
        self.ler("901025000000002")
        self.assertEqual(app.sessao_id, entrada, "continua a mesma sessão")
        app.abrir("saida")
        self.ler("901025000000001")
        self.assertIsNotNone(app.db.sessao(entrada)["fim"], "a primeira leitura no outro modo finaliza")
        self.assertEqual(app.db.sessao(app.sessao_id)["modo"], "saida")
        abertas = [x for x in app.db.listar_sessoes() if not x["fim"]]
        self.assertEqual(len(abertas), 1)

    def test_bastao_na_pagina_brincos_so_consulta(self):
        app = self.app
        app.db.salvar_brinco("901025000000001", status="ativo")
        app.db.salvar_brinco("901025000000002", status="ativo")
        app.abrir("brincos")
        app.leitura_do_bastao("901025000000002", "FDXB", "x")
        self.assertEqual(app.aba_cadastro.tv.get_children(), ("901025000000002",))
        self.assertEqual(app.db.contagens()[1], 0, "não vira leitura")
        app.leitura_do_bastao("901025000000099", "FDXB", "x")
        self.assertIn("não está cadastrado", app.aba_cadastro.lbl_total.cget("text"))
        self.assertIsNone(app.db.brinco("901025000000099"))
        self.assertIsNone(app.sessao_id)

    def test_todas_as_paginas_abrem_e_a_ultima_fica_guardada(self):
        app = self.app
        for pagina in app.paginas:
            app.abrir(pagina)
            self.root.update()
            visiveis = {id(p) for p in app.paginas.values() if p.winfo_manager()}
            self.assertEqual(visiveis, {id(app.paginas[pagina])}, pagina)
        app.abrir("animais")
        self.assertEqual(app.config["pagina"], "animais")
        self.assertEqual(app._pagina_inicial(), "animais")
        app.config.pop("pagina")                    # configuração vinda da versão 2.1.0
        app.config["modulo"] = "rebanho"
        self.assertEqual(app._pagina_inicial(), "identificar")

    def test_apagar_desfaz_a_leitura(self):
        app = self.app
        app.db.salvar_brinco("901025000000050", descricao="Mimosa", lote="A", status="ativo")
        app.abrir("entrada")
        t = app.tela_estoque

        def digitar(n):
            t.var_numero.set(n)
            t.inserir()
        for n in ("201", "202", "203", "202"):      # o último é repetido: "já lido"
            digitar(n)
        sid = app.sessao_id
        total = lambda: app.db.con.execute("SELECT COUNT(*) FROM leituras WHERE sessao_id=?", (sid,)).fetchone()[0]
        self.assertEqual((total(), app.db.em_estoque()), (4, 4))
        self.assertEqual(t.bt_apagar.cget("text"), "Apagar último")

        t.apagar(ultimo=True)                       # Cmd+Z: sai só a leitura repetida; o brinco fica
        self.assertEqual(total(), 3)
        self.assertIsNotNone(app.db.brinco("V-AMARELO-202"))

        t.tv.selection_set("V-AMARELO-201")         # clicar numa linha e Apagar
        self.root.update()
        self.assertEqual(t.bt_apagar.cget("text"), "Apagar selecionado")
        t.apagar()
        self.assertIsNone(app.db.brinco("V-AMARELO-201"), "criado pela leitura: sai do cadastro")
        self.assertEqual((total(), app.db.em_estoque()), (2, 3))
        self.assertEqual(sorted(t.tv.get_children()), ["V-AMARELO-202", "V-AMARELO-203"])

        digitar("202")                              # apagar o selecionado leva todas as leituras dele
        t.tv.selection_set("V-AMARELO-202")
        t.apagar()
        self.assertIsNone(app.db.brinco("V-AMARELO-202"))
        self.assertEqual(total(), 1)

        app.abrir("saida")                          # saída de um brinco que já existia: apagar devolve ao estoque
        digitar("901025000000050")
        self.assertNotEqual(app.db.brinco("901025000000050")["status"], "ativo")
        t.apagar(ultimo=True)
        b = app.db.brinco("901025000000050")
        self.assertEqual((b["status"], b["descricao"], b["lote"]), ("ativo", "Mimosa", "A"))
        self.assertTrue(app.db.verificar_integridade()["ok"])

    def test_leitura_corrompida_avisa_e_nao_grava(self):
        app = self.app
        app.abrir("entrada")
        app.fila.put(("recusada", "UFDXB    901 025000195697*BBC5", "o código de verificação não confere"))
        app.cancelar_tarefas()
        app._processar_fila()
        self.assertIn("Leitura com erro", app.painel.lbl_tag.cget("text"))
        self.assertIn("Leitura com erro", app.lateral.lbl_conexao.cget("text"))
        self.assertEqual(app.db.listar_brincos(), [])
        self.assertIsNone(app.sessao_id, "leitura recusada não abre sessão")
        app.lateral._fim_do_aviso()
        self.assertIn("desconectado", app.lateral.lbl_conexao.cget("text"))
        for pagina in ("brincos", "identificar", "transferir", "contagem", "animais"):
            app.abrir(pagina)
            app.leitura_recusada("teste")
            self.assertEqual(app.pagina, pagina)

    def test_barra_lateral_diz_que_e_pelo_cabo(self):
        self.app._tratar_evento(("status", "conectado", "Conectado pelo cabo USB"))
        self.assertEqual(self.app.lateral.lbl_conexao.cget("text"), "●  Bastão conectado pelo cabo")
        self.app._tratar_evento(("status", "conectado", "Conectado: RFID_UART"))
        self.assertEqual(self.app.lateral.lbl_conexao.cget("text"), "●  Bastão conectado")

    def test_leitura_do_bastao_aparece_na_tela(self):
        app = self.app
        app.abrir("entrada")
        app.fila.put(("tag", "901025000000061", "FDXB", "bruto"))
        app.root.after_cancel(app._id_fila)
        app._processar_fila()
        self.root.update()
        tv = app.tela_estoque.tv
        self.assertEqual(tv.get_children(), ("901025000000061",))
        app.leitura_do_bastao("901025000000062", "FDXB", "bruto")
        app.leitura_do_bastao("901025000000062", "FDXB", "bruto")       # repetição imediata do bastão
        self.assertEqual(len(tv.get_children()), 2)
        self.assertEqual(app.db.contagens()[1], 2, "a repetição imediata é ignorada")
        app.editar_brinco("901025000000061")        # com uma ficha aberta, a leitura não se perde
        self.root.update()
        app.leitura_do_bastao("901025000000063", "FDXB", "bruto")
        self.assertIsNotNone(app.db.brinco("901025000000063"))
        self.assertEqual(app.painel.lbl_tag.cget("text"), "901 025000000063")

    def test_janelas_abrem_sem_erro(self):
        from inventario.interface.dialogos import banco_dados
        banco_dados.abrir(self.app)
        self.app.editar_brinco(None)
        self.app.dialogo_aberto = False
        self.app.abrir_debug()
        self.root.update()
        titulos = {w.title() for w in achar(self.root, tk.Toplevel)}
        self.assertTrue({"Backup e banco de dados", "Cadastrar brinco"} <= titulos, titulos)

    def test_relatorios_gerados(self):
        app = self.app
        app.config["pasta_relatorios"] = tempfile.mkdtemp()
        app.abrir("entrada")
        self.ler("901025000000001")
        app.finalizar_sessao()
        self.assertIn("Entrada finalizada: 1 adicionados", app.painel.lbl_tag.cget("text"))
        app.bt_relatorio = app.tela_estoque.bt_relatorio
        self.assertTrue(app.bt_relatorio.winfo_manager(), "o relatório fica a um clique, sem pergunta")
        app.bt_relatorio.invoke()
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

    def test_relatorio_so_quando_pedido_ou_sozinho_se_configurado(self):
        self.resposta_auto.stop()                              # aqui valem as perguntas de verdade
        app = self.app
        app.config["pasta_relatorios"] = tempfile.mkdtemp()
        app.config["abrir_relatorio"] = False
        app.abrir("entrada")
        self.ler("901025000000001")
        with mock.patch("inventario.interface.janela_principal.messagebox") as caixas:
            app.finalizar_sessao()
        self.assertEqual(caixas.mock_calls, [], "finalizar não faz pergunta")
        self.assertEqual(os.listdir(app.config["pasta_relatorios"]), [], "nada emitido sem pedir")
        app.config["confirmar_relatorio"] = False
        app.abrir("saida")
        self.ler("901025000000001")
        app.finalizar_sessao()
        self.assertEqual(len(os.listdir(app.config["pasta_relatorios"])), 1, "configurado para emitir sozinho")

    def test_cadastro_seleciona_varios_e_a_leitura_nao_desmarca(self):
        app = self.app
        tags = [f"90102500000000{i}" for i in range(1, 6)]
        for t in tags:
            app.db.salvar_brinco(t, descricao=t[-1])
        app.abrir("brincos")
        aba = app.aba_cadastro
        self.assertEqual(str(aba.tv.cget("selectmode")), "extended")
        aba.tv.selection_set(tags[1:4])
        self.root.update()
        self.assertIn("3 selecionado(s)", aba.lbl_total.cget("text"))
        self.assertIn("Excluir 3", aba.bt_excluir.cget("text"))
        self.assertFalse(aba.bt_editar.winfo_manager(), "editar só aparece com um brinco selecionado")
        app.atualizar_tudo()                 # refazer a tabela não desmarca
        self.assertEqual(sorted(aba.tv.selection()), tags[1:4])

    def test_cadastro_exclui_os_selecionados_de_uma_vez(self):
        app = self.app
        tags = [f"90102500000000{i}" for i in range(1, 6)]
        for t in tags:
            app.db.salvar_brinco(t)
        app.abrir("brincos")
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
        aba.situacao.set("fora")
        aba.atualizar()
        self.assertEqual(aba.tv.get_children(), ())

    def test_tabela_ordena_pelo_titulo_e_mantem_a_ordem(self):
        from inventario.interface import tema
        app = self.app
        for t, nome in (("901025000000001", "Zebu"), ("901025000000002", "Amora"), ("901025000000003", "Mimosa")):
            app.db.salvar_brinco(t, descricao=nome)
        app.abrir("brincos")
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

    def test_so_fica_na_tela_o_que_serve_agora(self):
        app = self.app
        app.abrir("entrada")
        t = app.tela_estoque
        self.assertFalse(t.tv.master.winfo_manager(), "sem leituras, nem a lista aparece")
        self.assertEqual(app.painel.lbl_contador.cget("text"), "")
        self.assertFalse(t.campos_entrada.winfo_manager(), "lote e local ficam recolhidos")
        t.bt_opcoes.invoke()
        self.assertTrue(t.campos_entrada.winfo_manager())
        t.cb_ent_lote.set("Dez/26")
        t.bt_opcoes.invoke()
        self.assertEqual(t.bt_opcoes.cget("text"), "Lote Dez/26", "recolhido, diz o lote que está valendo")
        self.assertEqual(app.config["entrada_lote"], "Dez/26")
        self.assertEqual(sum(bool(w.winfo_manager()) for w in t.cores.amostras.values()), 1, "só a cor escolhida")
        t.cores.clicar("Amarelo")
        self.assertEqual(sum(bool(w.winfo_manager()) for w in t.cores.amostras.values()), 9)
        t.cores.clicar("Verde")
        self.assertEqual((t.cor, sum(bool(w.winfo_manager()) for w in t.cores.amostras.values())), ("Verde", 1))
        self.ler("901025000000071")
        self.assertTrue(t.tv.master.winfo_manager())
        self.assertEqual(t.tv["displaycolumns"], ("Brinco",), "deu certo: não precisa de texto ao lado")
        self.ler("901025000000071")
        app.abrir("brincos")
        colunas = app.aba_cadastro.tv["displaycolumns"]
        self.assertIn("Lote", colunas)
        self.assertNotIn("Local", colunas, "coluna sem nenhum valor não aparece")

    def test_continuar_a_sessao_anterior(self):
        app = self.app
        bt = app.tela_estoque.bt_retomar
        app.abrir("entrada")
        self.assertFalse(bt.visivel, "sem nenhuma sessão ainda, não há o que continuar")
        self.ler("901025000000071")
        self.ler("901025000000072")
        sid = app.sessao_id
        self.assertFalse(bt.visivel, "com sessão aberta o botão não aparece")
        app.finalizar_sessao()
        self.assertIsNone(app.sessao_id)
        self.assertTrue(bt.visivel)
        self.assertIn("2 brincos", bt.texto)
        app.abrir("conferencia")
        self.assertFalse(bt.visivel, "a anterior é de outro modo")
        app.abrir("entrada")
        bt.invoke()
        self.assertEqual(app.sessao_id, sid)
        self.assertIsNone(app.db.sessao(sid)["fim"], "a sessão volta a ficar aberta")
        self.assertIn("retomada", app.painel.lbl_tag.cget("text"))
        self.assertIn("ADICIONADO", self.ler("901025000000073"))
        self.assertEqual(len(app.db.leituras_sessao(sid)), 3, "as leituras novas entram na mesma sessão")
        self.assertEqual(len(app.db.listar_sessoes()), 1, "não cria sessão nova")

    def test_sessoes_anteriores_duplo_clique_so_mostra(self):
        app = self.app
        app.abrir("conferencia")
        self.ler("901025000000001")
        conferencia = app.sessao_id
        app.finalizar_sessao()
        app.abrir("entrada")
        self.ler("901025000000002")
        entrada = app.sessao_id
        app.abrir("historico")
        app.aba_historico.tv.selection_set(str(conferencia))
        app.aba_historico.ver()
        self.assertEqual((app.pagina, app.aba_conferencia.sessao_id), ("resultado", conferencia))
        self.assertEqual(app.sessao_id, entrada, "a entrada em andamento continua aberta")
        app.abrir("historico")
        with mock.patch("inventario.interface.abas.historico.messagebox.askyesno", return_value=False):
            app.aba_historico.continuar()
        self.assertEqual(app.sessao_id, entrada)

    def test_brinco_num_animal_nao_fica_pendente_na_conferencia(self):
        from inventario import rebanho as R
        from inventario.interface.dialogos import lidos_fora
        app = self.app
        R.identificar_animal(app.db, R.salvar_fazenda(app.db, "Boa Vista"), chip="901025000000001")
        app.abrir("conferencia")
        self.ler("901025000000001")
        self.assertEqual(lidos_fora.pendentes(app, app.sessao_id), [])

    def test_restaurar_backup_esquece_o_que_dava_para_apagar(self):
        from inventario.interface.dialogos import banco_dados
        app = self.app
        app.abrir("entrada")
        self.ler("901025000000001")
        copia, _ = app.db.backup(tempfile.mkdtemp())
        self.ler("901025000000002")
        with mock.patch.object(banco_dados.filedialog, "askopenfilename", return_value=copia), \
                mock.patch.object(banco_dados, "messagebox"):
            self.assertTrue(banco_dados.restaurar_backup(app, self.root))
        app.tela_estoque.apagar(ultimo=True)
        self.assertEqual([b["tag"] for b in app.db.listar_brincos()], ["901025000000001"])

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
        app.abrir("entrada")
        j = app.tela_estoque
        j.var_numero.set("0099")                    # um já lido antes do lote
        j.inserir()
        self.assertNotIn("<Key-F4>", self.root.event_info("<<Paste>>"), "F4 não pode colar no campo")
        j.abrir_lote()
        self.root.update()
        lote = j.janela_lote
        self.assertIn("disabled", lote.bt_inserir.state(), "sem números não insere")
        lote.var_inicial.set("0098")
        lote.var_final.set("0102")
        lote.cores.passo(1)                              # seta: Azul
        lote.cores.passo(-1)                              # volta: Amarelo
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
        self.assertIn("4 adicionados", app.painel.lbl_info.cget("text"))
        self.assertIn("1 sem efeito", app.painel.lbl_info.cget("text"))
        self.assertEqual(len(app.registros), 6)
        self.assertEqual(len(app.db.leituras_sessao(app.sessao_id)), 5, "cada brinco do lote é uma leitura")
        self.assertEqual(len(j.tv.get_children()), 5)

        j.apagar(ultimo=True)                               # cada brinco do lote pode ser apagado
        self.assertIsNone(app.db.brinco("V-AMARELO-0102"))
        self.assertEqual(app.db.em_estoque(), 4)

        with self.assertRaises(ValueError):         # faixa inválida não grava nada
            j.inserir_lote("1", "9999999", "Azul")
        self.assertEqual(app.db.contagens()[0], 4)
        j.inserir_lote("7", "12", "azul")           # sem zeros à esquerda: 7, 8, …, 12
        self.assertIsNotNone(app.db.brinco("V-AZUL-12"))
        self.assertIsNone(app.db.brinco("V-AZUL-07"))
        self.assertEqual(j.cor, "Azul", "a tela fica na cor do lote")

    def test_brincos_com_letra_digitados_e_em_lote(self):
        app = self.app
        app.abrir("entrada")
        j = app.tela_estoque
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
        self.assertEqual((app.painel.lbl_tag.cget("text"), app.painel.lbl_info.cget("text")),
                         ("Amarelo nº R08 a R50", "43 adicionados"))
        app.abrir("brincos")
        app.aba_cadastro.var_busca.set("r5")        # a busca acha pelo número com letra
        self.root.update()
        self.assertEqual(len(app.aba_cadastro.tv.get_children()), 1)

    def test_menu_mais_opcoes(self):
        app = self.app
        menu = app.menu_opcoes
        antes = app.var_som.get()
        menu.invoke("Som a cada leitura")
        self.assertEqual(app.var_som.get(), not antes)
        self.assertEqual(app.config["som"], not antes)
        menu.invoke("Conectar ao bastão ao abrir")
        self.assertFalse(app.config["conectar_auto"])
        menu.invoke("Sessões anteriores")
        self.assertEqual(app.pagina, "historico")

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
                if recebido:
                    break
                root.after(50)
            self.assertEqual(len(recebido), 1, "sem nada a decidir, abre direto, sem clique")
            self.assertTrue(recebido[0].verificacao["ok"])
            self.assertFalse(tela.winfo_exists())
            recebido[0].db.fechar()
            root.destroy()

    def test_banco_ilegivel_oferece_restaurar(self):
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
            self.assertEqual(recebido, [])
            tela._restaurar_e_recomecar()
            self.assertTrue(esperar(lambda: recebido), "depois de restaurar, o início continua")
            self.assertIsNotNone(recebido[0].db.brinco("901025000000001"))
            self.assertTrue(recebido[0].verificacao["ok"])
            recebido[0].db.fechar()
            root.destroy()


if __name__ == "__main__":
    unittest.main()
