"""Teste da interface sem janela e sem bastão: faz o que a tela faria e confere o que ela mostraria."""

import json
import os
import queue
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import unittest
from unittest import mock

import testes  # noqa: F401
from inventario import caminhos, recuperacao
from inventario import rebanho as R
from inventario.armazenamento.banco import Banco
from inventario.interface import acoes, janela, janelas, ponte, programa, textos, util
from inventario.interface.inicio import Inicio

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class ComPrograma(unittest.TestCase):
    """Um programa novo, com banco vazio, para cada teste."""

    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        pasta = tempfile.mkdtemp()
        mock.patch.object(caminhos, "ARQ_BANCO", os.path.join(pasta, "inventario.db")).start()
        mock.patch.object(caminhos, "ARQ_CONFIG", os.path.join(pasta, "config.json")).start()
        self.som = mock.patch("inventario.interface.programa.tocar_som").start()
        self.abriu = mock.patch("inventario.interface.util.subprocess.Popen").start()
        self.app = programa.Programa(iniciar_bastao=False)
        self.addCleanup(self.app.db.fechar)
        self.db = self.app.db

    def pedir(self, nome, /, **dados):
        """O que um clique na tela faz."""
        return self.app.executar(nome, dados)

    def bastao(self, tag):
        """Uma leitura do bastão, pelo mesmo caminho das de verdade. Devolve a frase do painel."""
        self.app.esquecer_repeticao()
        self.app.fila.put(("tag", tag, "FDXB", tag))
        self.app.processar_fila()
        return self.app.painel["frase"]

    def tela(self):
        """O que a página recebe, do jeito que chega nela (JSON)."""
        return json.loads(json.dumps(self.app.estado()))

    def pagina(self):
        return self.tela()["conteudo"]["pagina"]

    def janela(self):
        """A janelinha de cima, ou None."""
        abertas = self.tela()["conteudo"]["janelas"]
        return abertas[-1] if abertas else None

    def na_janela(self, nome, /, **dados):
        return self.pedir(f"janela:{self.janela()['id']}.{nome}", **dados)

    def ids(self):
        return [l["id"] for l in self.pagina()["tabela"]["linhas"]]


class TestInterface(ComPrograma):
    def test_fluxo_entrada_saida_conferencia(self):
        self.pedir("app.abrir", pagina="entrada")
        self.assertEqual(self.bastao("901025000000001"), "Entrou no estoque")
        self.assertEqual(self.app.painel["cor"], textos.OK)
        self.assertEqual((self.app.painel["prefixo"], self.app.painel["numero"]), ("901 025000", "000001"))
        self.bastao("901025000000001")
        self.assertEqual(self.app.painel["cor"], textos.REPETIDO)
        self.assertEqual((self.pagina()["feitos"], self.pagina()["legenda"]), (1, "adicionados"))

        self.pedir("app.abrir", pagina="saida")
        self.assertEqual(self.bastao("901025000000001"), "Saiu do estoque")
        self.assertEqual(self.app.painel["cor"], textos.SAIDA)
        self.assertIn("Não está no cadastro", self.bastao("901025000000009"))
        self.assertEqual(self.app.painel["cor"], textos.ERRO)

        self.pedir("app.abrir", pagina="conferencia")
        self.assertIn("fora do estoque", self.bastao("901025000000001"))
        self.pedir("pagina.finalizar")
        self.assertEqual(self.app.pagina, "resultado", "a conferência termina mostrando o que falta")
        self.assertIsNone(self.janela(), "sem abrir outra janela por cima")
        self.assertEqual(self.pagina()["resolver"], 1)
        self.assertIn("Íntegro", self.app.ultima_verificacao)

    def test_digitar_cada_enter_vale_como_leitura(self):
        app = self.app
        self.pedir("app.abrir", pagina="entrada")
        self.pedir("pagina.escolher_cor", cor="Azul")
        self.assertTrue(self.pedir("pagina.inserir", texto="0077"), "aceito: o campo fica pronto para o próximo")
        self.assertEqual((app.painel["cor_brinco"], app.painel["numero"]), ("Azul", "0077"))
        self.assertEqual(self.db.brinco("V-AZUL-0077")["cor"], "Azul")
        self.assertEqual(len(self.db.leituras_sessao(app.sessao_id)), 1, "vale como leitura da sessão")
        self.pedir("pagina.inserir", texto="0077")  # o mesmo número logo em seguida: responde, não ignora
        self.assertEqual(app.painel["cor"], textos.REPETIDO)
        self.pedir("pagina.inserir", texto="901 025000000123")      # 15 dígitos: é um chip
        self.assertEqual(self.db.brinco("901025000000123")["tipo"], "eletronico")
        self.assertFalse(self.pedir("pagina.inserir", texto="12-34!"))
        self.assertEqual((app.painel["cor"], app.painel["frase"]), (textos.ERRO, "Número inválido"))
        self.assertEqual(self.db.contagens()[0], 2)
        self.assertEqual(app.config["rapido_cor"], "Azul", "a cor fica guardada")

    def test_olhar_outro_modo_nao_encerra_a_sessao(self):
        app = self.app
        self.pedir("app.abrir", pagina="entrada")
        self.bastao("901025000000001")
        entrada = app.sessao_id
        self.pedir("app.abrir", pagina="saida")
        self.assertIsNone(self.db.sessao(entrada)["fim"], "só olhar não muda nada")
        self.assertIn("em andamento", app.painel["detalhe"])
        self.assertEqual(self.pagina()["ultimas"], [])
        self.pedir("pagina.apagar")                 # Cmd+Z na Saída não pode apagar leitura da Entrada
        self.assertIsNotNone(self.db.brinco("901025000000001"))
        self.pedir("app.abrir", pagina="entrada")
        self.bastao("901025000000002")
        self.assertEqual(app.sessao_id, entrada, "continua a mesma sessão")
        self.pedir("app.abrir", pagina="saida")
        self.bastao("901025000000001")
        self.assertIsNotNone(self.db.sessao(entrada)["fim"], "a primeira leitura no outro modo finaliza")
        self.assertEqual(self.db.sessao(app.sessao_id)["modo"], "saida")
        self.assertEqual(len([x for x in self.db.listar_sessoes() if not x["fim"]]), 1)

    def test_bastao_na_pagina_brincos_so_consulta(self):
        self.db.salvar_brinco("901025000000001", status="ativo")
        self.db.salvar_brinco("901025000000002", status="ativo")
        self.pedir("app.abrir", pagina="brincos")
        self.bastao("901025000000002")
        self.assertEqual(self.ids(), ["901025000000002"])
        self.assertEqual(self.db.contagens()[1], 0, "não vira leitura")
        self.bastao("901025000000099")
        self.assertEqual(self.pagina()["nao_achado"]["numero"], "000099")
        self.assertIsNone(self.db.brinco("901025000000099"))
        self.assertIsNone(self.app.sessao_id)

    def test_todas_as_paginas_abrem_e_a_ultima_fica_guardada(self):
        app = self.app
        for pagina in app.paginas:
            self.pedir("app.abrir", pagina=pagina)
            self.assertEqual(self.tela()["pagina"], pagina)
        self.pedir("app.abrir", pagina="animais")
        self.assertEqual(app.config["pagina_gado"], "animais")
        self.pedir("app.abrir", pagina="inicio")
        self.assertEqual((self.tela()["modo"], self.tela()["paginas"]), (None, []))
        self.pedir("app.escolher_modo", modo="gado")
        self.assertEqual((self.tela()["modo"], self.tela()["pagina"]), ("gado", "animais"))

    def test_a_tela_so_chama_o_que_e_acao(self):
        for nome in ("app.sair", "app.banco_trocado", "pagina.db", "pagina.banco_trocado", "app.nada", "outro.x"):
            with self.assertRaises(LookupError, msg=nome):
                self.pedir(nome)
        self.assertIsNone(self.pedir("janela:999.fechar"), "janela já fechada: clique duplo não dá erro")

    def test_lista_so_vai_de_novo_quando_muda(self):
        self.pedir("app.abrir", pagina="brincos")
        n = self.app.estado()["conteudo_n"]
        self.assertIsNone(self.app.estado(n)["conteudo"], "a tela já tem: não precisa mandar outra vez")
        self.app.fila.put(("status", "conectado", "Conectado"))
        self.app.processar_fila()
        self.assertEqual(self.app.estado(n)["conexao"]["estado"], "conectado")
        self.assertIsNone(self.app.estado(n)["conteudo"])
        self.bastao("901025000000001")
        self.assertIsNotNone(self.app.estado(n)["conteudo"])

    def test_apagar_desfaz_a_leitura(self):
        app = self.app
        self.db.salvar_brinco("901025000000050", descricao="Mimosa", lote="A", status="ativo")
        self.pedir("app.abrir", pagina="entrada")

        def digitar(n):
            self.pedir("pagina.inserir", texto=n)
        for n in ("201", "202", "203", "202"):      # o último é repetido: "já lido"
            digitar(n)
        sid = app.sessao_id
        total = lambda: self.db.con.execute("SELECT COUNT(*) FROM leituras WHERE sessao_id=?", (sid,)).fetchone()[0]
        self.assertEqual((total(), self.db.em_estoque()), (4, 4))

        self.pedir("pagina.apagar")                 # Cmd+Z: sai só a leitura repetida; o brinco fica
        self.assertEqual(total(), 3)
        self.assertIsNotNone(self.db.brinco("V-AMARELO-202"))

        self.pedir("pagina.apagar", tag="V-AMARELO-201")        # clicar numa leitura e Apagar
        self.assertIsNone(self.db.brinco("V-AMARELO-201"), "criado pela leitura: sai do cadastro")
        self.assertEqual((total(), self.db.em_estoque()), (2, 3))
        self.assertEqual(sorted(l["tag"] for l in self.pagina()["ultimas"]), ["V-AMARELO-202", "V-AMARELO-203"])

        digitar("202")                              # apagar um brinco leva todas as leituras dele
        self.pedir("pagina.apagar", tag="V-AMARELO-202")
        self.assertIsNone(self.db.brinco("V-AMARELO-202"))
        self.assertEqual(total(), 1)

        self.pedir("app.abrir", pagina="saida")     # saída de um brinco que já existia: apagar devolve ao estoque
        digitar("901025000000050")
        self.assertNotEqual(self.db.brinco("901025000000050")["status"], "ativo")
        self.pedir("pagina.apagar")
        b = self.db.brinco("901025000000050")
        self.assertEqual((b["status"], b["descricao"], b["lote"]), ("ativo", "Mimosa", "A"))
        with self.assertRaises(acoes.Recado):       # leitura que não foi feita agora
            digitar("901025000000050")
            self.pedir("pagina.apagar", tag="V-AMARELO-203")
        self.assertTrue(self.db.verificar_integridade()["ok"])

    def test_leitura_corrompida_avisa_e_nao_grava(self):
        def recusada():
            self.app.fila.put(("recusada", "UFDXB    901 025000195697*BBC5", "o código de verificação não confere"))
            self.app.processar_fila()
        self.pedir("app.abrir", pagina="entrada")
        recusada()
        self.assertEqual((self.app.painel["cor"], self.app.painel["frase"]), (textos.ERRO, "Leitura com erro"))
        self.som.assert_called_with("erro")
        self.assertEqual(self.db.listar_brincos(), [])
        self.assertIsNone(self.app.sessao_id, "leitura recusada não abre sessão")
        for pagina in self.app.paginas:
            with self.subTest(pagina=pagina):
                self.pedir("app.abrir", pagina=pagina)
                self.app.aviso = None
                recusada()
                tela = self.tela()
                self.assertEqual(tela["pagina"], pagina)
                self.assertIn("Leitura com erro", (tela["painel"] or {}).get("frase") or tela["aviso"]["texto"])
        self.pedir("app.abrir", pagina="entrada")
        self.pedir("app.editar_brinco")
        recusada()
        self.assertIn("Leitura com erro", self.app.aviso["texto"], "com uma ficha por cima, o painel não se vê")

    def test_a_tela_diz_quando_o_bastao_esta_no_cabo(self):
        self.app._tratar_evento(("status", "conectado", "Conectado pelo cabo USB"))
        self.assertTrue(self.tela()["conexao"]["cabo"])
        self.app._tratar_evento(("status", "conectado", "Conectado: RFID_UART"))
        self.assertFalse(self.tela()["conexao"]["cabo"])

    def test_programa_liga_o_cabo_e_o_bluetooth(self):
        with mock.patch.object(programa, "LeitorBastao") as leitor:
            app = programa.Programa()
            self.addCleanup(app.db.fechar)
            leitor().ligar_cabo.assert_called_once()
            leitor().procurar.assert_called_once()
            app.desconectar_bastao()
            leitor().desconectar_tudo.assert_called_once()
            app.config["conectar_auto"] = False
            app.config.salvar()
            leitor().ligar_cabo.reset_mock()
            outro = programa.Programa()
            self.addCleanup(outro.db.fechar)
            leitor().ligar_cabo.assert_not_called()

    def test_leitura_do_bastao(self):
        app = self.app
        self.pedir("app.abrir", pagina="entrada")
        self.bastao("901025000000061")
        app.leitura_do_bastao("901025000000062", "FDXB", "bruto")
        app.leitura_do_bastao("901025000000062", "FDXB", "bruto")       # repetição imediata do bastão
        self.assertEqual(self.pagina()["lidos"], 2)
        self.assertEqual(self.db.contagens()[1], 2, "a repetição imediata é ignorada")
        self.pedir("app.editar_brinco", tag="901025000000061")  # com uma ficha aberta, a leitura não se perde
        self.bastao("901025000000063")
        self.assertIsNotNone(self.db.brinco("901025000000063"))
        self.assertEqual(app.painel["numero"], "000063")
        self.assertEqual(self.janela()["tipo"], "brinco", "a ficha continua aberta")

    def test_erro_num_evento_nao_para_a_leitura(self):
        app = self.app
        self.pedir("app.abrir", pagina="entrada")
        with mock.patch.object(app, "registrar_tag", side_effect=[RuntimeError("disk I/O error"), None]) as reg:
            app.fila.put(("tag", "901025000000001", "FDXB", "bruto"))
            app.fila.put(("tag", "901025000000002", "FDXB", "bruto"))
            app.processar_fila()
            self.assertEqual(reg.call_count, 2, "o segundo brinco tem de ser processado")
        self.assertEqual((app.painel["cor"], app.painel["frase"]), (textos.ERRO, "Erro ao gravar a leitura"))
        self.assertIn("disk I/O error", app.painel["detalhe"])

    def test_janelas_abrem(self):
        for nome, tipo in (("abrir_backup", "backup"), ("abrir_relatorios", "relatorios"), ("editar_brinco", "brinco"),
                           ("alternar_debug", "debug")):
            self.pedir(f"app.{nome}")
            self.assertEqual(self.janela()["tipo"], tipo)
        self.assertTrue(self.na_janela("linhas")["registros"])
        self.na_janela("fechar")
        self.assertFalse(self.app.config["debug"], "fechar a janela desliga o modo debug")
        self.assertEqual(self.janela()["tipo"], "brinco", "a de baixo continua")
        self.pedir("app.abrir", pagina="entrada")
        self.assertIsNone(self.janela(), "trocar de página fecha as janelas")

    def test_relatorios_gerados(self):
        app = self.app
        pasta = app.config["pasta_relatorios"] = tempfile.mkdtemp()
        self.pedir("app.abrir", pagina="entrada")
        self.bastao("901025000000001")
        self.pedir("pagina.finalizar")
        self.assertEqual((app.painel["frase"], app.painel["numero"]), ("Entrada finalizada", "1"))
        self.assertEqual(os.listdir(pasta), [], "finalizar não faz pergunta nem emite nada sem pedir")
        self.assertTrue(self.pagina()["pode_relatorio"], "o relatório fica a um clique")
        self.pedir("pagina.relatorio")
        self.assertTrue(self.abriu.called)
        self.pedir("app.abrir_relatorios")
        self.na_janela("geral")
        arquivos = sorted(os.listdir(pasta))
        self.assertEqual(len(arquivos), 2, arquivos)
        with open(os.path.join(pasta, arquivos[-1]), encoding="utf-8") as f:
            self.assertIn("901 025000000001", f.read())

        app.config["confirmar_relatorio"] = False
        self.pedir("app.abrir", pagina="saida")
        self.bastao("901025000000001")
        self.pedir("pagina.finalizar")
        self.assertEqual(len(os.listdir(pasta)), 3, "configurado para emitir sozinho")

    def test_excluir_varios_brincos(self):
        tags = [f"90102500000000{i}" for i in range(1, 6)]
        for t in tags:
            self.db.salvar_brinco(t)
        R.identificar_animal(self.db, R.salvar_fazenda(self.db, "Boa Vista"), chip=tags[0])
        self.pedir("app.abrir", pagina="brincos")
        self.assertEqual(self.pedir("pagina.excluir", tags=tags[1:4]), 3)
        self.assertEqual(self.ids(), [tags[0], tags[4]])
        self.assertEqual(self.pedir("pagina.excluir", tags=[tags[0]]), 0, "brinco num animal não sai")
        self.assertIn("estão em animais", self.app.aviso["texto"])
        self.pedir("pagina.buscar", filtro="fora")
        self.assertEqual(self.ids(), [])

    def test_planilhas(self):
        self.db.salvar_brinco("901025000000001", descricao="Mimosa")
        self.pedir("app.abrir", pagina="brincos")
        arquivo = os.path.join(tempfile.mkdtemp(), "b.csv")
        self.pedir("pagina.exportar", caminho=arquivo)
        self.pedir("pagina.excluir", tags=["901025000000001"])
        self.pedir("pagina.importar", caminho=arquivo)
        self.assertEqual(self.db.brinco("901025000000001")["descricao"], "Mimosa")
        with self.assertRaises(acoes.Recado):
            self.pedir("pagina.importar", caminho=arquivo + ".nao_existe")

    def test_so_vai_para_a_tela_o_que_serve_agora(self):
        self.pedir("app.abrir", pagina="entrada")
        d = self.pagina()
        self.assertEqual((d["ultimas"], d["feitos"], d["em_andamento"]), ([], None, False))
        self.pedir("pagina.opcoes", lote=" Dez/26 ", local="")
        self.assertEqual((self.pagina()["lote"], self.app.config["entrada_lote"]), ("Dez/26", "Dez/26"))
        self.bastao("901025000000071")
        self.assertEqual(self.pagina()["ultimas"][0]["texto"], "", "deu certo: não precisa de texto")
        self.db.salvar_brinco("901025000000072", status="ativo")
        self.bastao("901025000000072")
        self.assertEqual(self.pagina()["ultimas"][0]["texto"], "Já estava no estoque")
        self.pedir("app.abrir", pagina="brincos")
        colunas = self.pagina()["tabela"]["colunas"]
        self.assertIn("Lote", colunas)
        self.assertNotIn("Local", colunas, "coluna sem nenhum valor não aparece")

    def test_continuar_a_sessao_anterior(self):
        app = self.app
        self.pedir("app.abrir", pagina="entrada")
        self.assertIsNone(self.pagina()["continuar"], "sem nenhuma sessão ainda, não há o que continuar")
        self.bastao("901025000000071")
        self.bastao("901025000000072")
        sid = app.sessao_id
        self.assertIsNone(self.pagina()["continuar"], "com sessão aberta não aparece")
        self.pedir("pagina.finalizar")
        self.assertIsNone(app.sessao_id)
        self.assertEqual(self.pagina()["continuar"], 2)
        self.pedir("app.abrir", pagina="conferencia")
        self.assertIsNone(self.pagina()["continuar"], "a anterior é de outro modo")
        self.pedir("app.abrir", pagina="entrada")
        self.pedir("pagina.continuar_anterior")
        self.assertEqual(app.sessao_id, sid)
        self.assertIsNone(self.db.sessao(sid)["fim"], "a sessão volta a ficar aberta")
        self.assertEqual(app.painel["titulo"], "Sessão retomada")
        self.bastao("901025000000073")
        self.assertEqual(len(self.db.leituras_sessao(sid)), 3, "as leituras novas entram na mesma sessão")
        self.assertEqual(len(self.db.listar_sessoes()), 1, "não cria sessão nova")

    def test_ver_uma_sessao_anterior_nao_mexe_na_atual(self):
        app = self.app
        self.pedir("app.abrir", pagina="conferencia")
        self.bastao("901025000000001")
        conferencia = app.sessao_id
        self.pedir("pagina.finalizar")
        self.pedir("app.abrir", pagina="entrada")
        self.bastao("901025000000002")
        entrada = app.sessao_id
        self.pedir("app.abrir", pagina="sessoes")
        self.assertEqual(self.pagina()["aberta"]["id"], entrada, "a tela avisa antes de continuar outra")
        self.pedir("pagina.ver", sessao_id=conferencia)
        self.assertEqual((app.pagina, app.paginas["resultado"].sessao_id), ("resultado", conferencia))
        self.assertEqual(app.sessao_id, entrada, "a entrada em andamento continua aberta")

    def test_resolver_os_lidos_fora_do_estoque(self):
        R.identificar_animal(self.db, R.salvar_fazenda(self.db, "Boa Vista"), chip="901025000000001")
        self.pedir("app.abrir", pagina="conferencia")
        for i in (1, 2, 3):
            self.bastao(f"90102500000000{i}")
        self.pedir("pagina.finalizar")
        self.assertEqual(self.pagina()["resolver"], 2, "brinco que está num animal não fica pendente")
        self.pedir("pagina.resolver")
        self.na_janela("aplicar", tags=["901025000000002"], status="ativo", lote="L1")
        self.assertEqual(self.db.brinco("901025000000002")["lote"], "L1")
        self.na_janela("aplicar", tags=["901025000000003"], status="perdido")
        self.assertEqual(self.db.brinco("901025000000003")["status"], "perdido")
        self.assertIsNone(self.janela(), "sem nada a resolver, fecha sozinha")

    def test_restaurar_backup_esquece_o_que_dava_para_apagar(self):
        self.pedir("app.abrir", pagina="entrada")
        self.bastao("901025000000001")
        copia, _ = self.db.backup(tempfile.mkdtemp())
        self.bastao("901025000000002")
        self.pedir("app.abrir_backup")
        with self.assertRaises(acoes.Recado):
            self.na_janela("conferir", caminho=self.db.caminho)
        self.na_janela("restaurar", caminho=copia)
        self.pedir("pagina.apagar")
        self.assertEqual([b["tag"] for b in self.db.listar_brincos()], ["901025000000001"])

    def test_inserir_em_lote_na_sessao(self):
        app = self.app
        self.pedir("app.abrir", pagina="entrada")
        self.pedir("pagina.inserir", texto="0099")  # um já lido antes do lote
        self.pedir("pagina.abrir_lote")
        self.assertEqual(self.na_janela("previa", inicial="0098", final=""), {"texto": "", "erro": ""})
        self.assertEqual(self.na_janela("previa", inicial="0098", final="0102")["texto"], "5 brincos: 0098 a 0102")
        self.assertIn("menor", self.na_janela("previa", inicial="0098", final="0090")["erro"])
        self.na_janela("inserir", inicial="0098", final="0102", cor="Amarelo")
        self.assertIsNone(self.janela())
        self.assertEqual([b["numero_visual"] for b in self.db.listar_brincos()],
                         ["0098", "0099", "0100", "0101", "0102"], "zeros à esquerda mantidos")
        self.assertEqual((app.painel["frase"], app.painel["numero"]), ("4 adicionados", "0098 a 0102"))
        self.assertIn("1 sem efeito", app.painel["detalhe"])
        self.assertEqual(len(app.registros), 6)
        self.assertEqual(self.pagina()["lidos"], 5, "cada brinco do lote é uma leitura")

        self.pedir("pagina.apagar")                 # cada brinco do lote pode ser apagado
        self.assertIsNone(self.db.brinco("V-AMARELO-0102"))
        self.assertEqual(self.db.em_estoque(), 4)

        self.pedir("pagina.abrir_lote")
        with self.assertRaises(acoes.Recado):       # faixa inválida não grava nada, e a janela fica
            self.na_janela("inserir", inicial="1", final="9999999", cor="Azul")
        self.assertEqual(self.db.contagens()[0], 4)
        self.na_janela("inserir", inicial="7", final="12", cor="Azul")      # sem zeros à esquerda: 7, 8, …, 12
        self.assertIsNotNone(self.db.brinco("V-AZUL-12"))
        self.assertIsNone(self.db.brinco("V-AZUL-07"))
        self.assertEqual(self.pagina()["cor"], "Azul", "a tela fica na cor do lote")

    def test_brincos_com_letra_digitados_e_em_lote(self):
        self.pedir("app.abrir", pagina="entrada")
        self.pedir("pagina.inserir", texto="r07")   # digitado em minúsculas
        self.assertEqual(self.db.brinco("V-AMARELO-R07")["numero_visual"], "R07")
        self.pedir("pagina.abrir_lote")
        self.assertEqual(self.na_janela("previa", inicial="r08", final="R50")["texto"], "43 brincos: R08 a R50")
        self.assertIn("as letras têm de ser as mesmas", self.na_janela("previa", inicial="r08", final="S50")["erro"])
        self.na_janela("inserir", inicial="r08", final="50", cor="Amarelo")     # sem repetir a letra
        self.assertEqual(self.db.em_estoque(), 44)
        self.assertEqual(self.app.painel["numero"], "R08 a R50")
        self.pedir("app.abrir", pagina="brincos")
        self.pedir("pagina.buscar", texto="r5")     # a busca acha pelo número com letra
        self.assertEqual(len(self.ids()), 1)

    def test_preferencias(self):
        self.pedir("app.alternar_som")
        self.assertFalse(self.app.config["som"])
        self.pedir("app.abrir", pagina="entrada")
        self.som.reset_mock()
        self.bastao("901025000000001")
        self.som.assert_not_called()
        self.pedir("app.alternar_conectar_auto")
        self.assertFalse(self.tela()["conectar_auto"])

    def test_novo_com_numero_existente_nao_apaga_o_cadastro(self):
        self.db.salvar_brinco("901025000000005", descricao="Mimosa", lote="A")
        self.pedir("app.editar_brinco")
        with self.assertRaises(acoes.Recado):
            self.na_janela("salvar", tipo="eletronico", chip="901 025000000005", descricao="")
        self.assertEqual(self.db.brinco("901025000000005")["descricao"], "Mimosa")
        self.na_janela("salvar", tipo="eletronico", chip="901 025000000006", descricao="Estrela", status="ativo")
        self.assertEqual(self.db.brinco("901025000000006")["descricao"], "Estrela")

    def test_escolha_do_bastao(self):
        dois = [("A", "RFID_UART", -50, True), ("B", "RFID_UART", -70, True)]
        self.app.fila.put(("dispositivos", dois))
        self.app.processar_fila()
        self.assertEqual(self.janela()["tipo"], "bastao")
        self.assertEqual(self.tela()["conexao"]["estado"], "desconectado", "a busca acabou: não pode seguir em Procurando")
        self.na_janela("conectar", posicao=1)
        self.assertEqual(self.app.config["endereco"], "B")
        self.app.fila.put(("dispositivos", [dois[0], ("C", "Fone", -40, False)]))
        self.app.processar_fila()
        self.assertEqual(self.app.config["endereco"], "A", "com um bastão só, conecta sem perguntar")
        self.assertIsNone(self.janela())

    def test_fechamento_silencioso_e_unico(self):
        pasta = self.app.config["pasta_relatorios"] = tempfile.mkdtemp()
        self.bastao("901025000000001")
        self.assertIsNone(self.app.sair(silencioso=True))
        self.assertIsNone(self.app.sair(silencioso=True), "segundo pedido não faz nada (nem dá erro)")
        self.assertTrue(recuperacao.ler()["fechado_normalmente"])
        self.assertEqual(os.listdir(pasta), [], "sem ninguém para pedir, o relatório não sai")

    def test_backup_que_falha_ao_fechar(self):
        pasta = tempfile.mkdtemp()
        self.app.config.update(backup_auto=True, pasta_backup=pasta)
        with mock.patch("inventario.interface.backup.fazer", side_effect=OSError("pen drive fora")):
            self.assertIn("pen drive fora", self.app.sair())
            self.assertFalse(self.app._saindo, "o programa continua aberto e pode tentar de novo")
            self.assertEqual(self.db.contagens()[0], 0, "o banco continua aberto")
        self.assertIsNone(self.app.sair())
        self.assertEqual(len([n for n in os.listdir(pasta) if n.endswith(".db")]), 1)


class TestInicio(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        self.pasta = tempfile.mkdtemp()
        self.banco = os.path.join(self.pasta, "inventario.db")
        mock.patch.object(caminhos, "ARQ_BANCO", self.banco).start()
        mock.patch.object(caminhos, "ARQ_CONFIG", os.path.join(self.pasta, "config.json")).start()
        self.prontas = []

    def carregar(self):
        inicio = Inicio(self.prontas.append)
        while inicio.carregando:
            inicio.avancar()
        return inicio

    def test_sem_nada_a_decidir_abre_direto(self):
        self.carregar()
        self.assertEqual(len(self.prontas), 1, "sem clique")
        self.assertTrue(self.prontas[0].verificacao["ok"])
        self.prontas[0].db.fechar()

    def test_banco_ilegivel_oferece_restaurar(self):
        bom = Banco(os.path.join(self.pasta, "bom.db"))
        bom.salvar_brinco("901025000000001")
        copia, _ = bom.backup(os.path.join(self.pasta, "bk"))
        bom.fechar()
        with open(self.banco, "wb") as f:
            f.write(b"lixo" * 500)
        inicio = self.carregar()
        self.assertEqual(self.prontas, [])
        self.assertTrue(inicio.estado()["falha"])
        self.assertTrue(inicio.estado()["restaurar"])
        with self.assertRaises(acoes.Recado):
            inicio.restaurar(self.banco + ".nao_existe")
        self.assertTrue(inicio.estado()["restaurar"], "dá para escolher outro arquivo")
        inicio.restaurar(copia)
        while inicio.carregando:
            inicio.avancar()
        self.assertEqual(self.prontas[0].db.contagens()[0], 1)
        self.prontas[0].db.fechar()


class TestPonte(unittest.TestCase):
    """A ligação com a página, com a thread do programa de verdade."""

    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        self.pasta = tempfile.mkdtemp()
        mock.patch.object(caminhos, "ARQ_BANCO", os.path.join(self.pasta, "inventario.db")).start()
        mock.patch.object(caminhos, "ARQ_CONFIG", os.path.join(self.pasta, "config.json")).start()
        mock.patch("inventario.interface.programa.tocar_som").start()
        self.ponte = ponte.Ponte(iniciar_bastao=False)
        self.addCleanup(self.ponte._encerrar, silencioso=True)
        self.ponte._comecar(mock.Mock())
        fim = time.time() + 10
        while self.chamar("estado")["estado"]["fase"] != "pronto":
            self.assertLess(time.time(), fim, "a abertura não terminou")
            time.sleep(0.01)

    def chamar(self, nome, dados=None):
        return json.loads(self.ponte.chamar(nome, dados))

    def test_leitura_do_bastao_acorda_a_tela(self):
        self.chamar("app.abrir", {"pagina": "entrada"})
        versao = self.chamar("estado")["versao"]
        recebido = queue.Queue()
        threading.Thread(target=lambda: recebido.put(self.ponte.esperar(versao)), daemon=True).start()
        self.ponte._programa.fila.put(("tag", "901025000000001", "FDXB", "x"))
        self.assertGreater(recebido.get(timeout=3), versao)
        self.assertEqual(self.chamar("estado")["estado"]["painel"]["numero"], "000001")

    def test_pedidos_de_varias_threads_ao_mesmo_tempo(self):
        self.chamar("app.abrir", {"pagina": "entrada"})
        erros = []

        def digitar(inicio):
            for n in range(inicio, inicio + 10):
                erros.append(self.chamar("pagina.inserir", {"texto": str(n)})["erro"])
        threads = [threading.Thread(target=digitar, args=(i,)) for i in (100, 200, 300)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(20)
        self.assertEqual(erros, [None] * 30)
        self.assertEqual(self.chamar("estado")["estado"]["conteudo"]["pagina"]["lidos"], 30)

    def test_erros_voltam_como_recado(self):
        self.chamar("app.editar_brinco")
        janela_id = self.chamar("estado")["estado"]["conteudo"]["janelas"][0]["id"]
        r = self.chamar(f"janela:{janela_id}.salvar", {"tipo": "eletronico", "chip": "1"})
        self.assertIn("15 dígitos", r["erro"])
        self.assertIn("Ocorreu um erro", self.chamar("app.sair")["erro"], "não é ação da tela")
        self.assertEqual(self.chamar("estado")["estado"]["fase"], "pronto", "continua funcionando")

    def test_backup_falhou_mantem_aberto_e_da_para_fechar_sem_ele(self):
        self.ponte._programa.config.update(backup_auto=True, pasta_backup=self.pasta)
        with mock.patch("inventario.interface.backup.fazer", side_effect=OSError("pen drive fora")):
            self.assertFalse(self.ponte._encerrar())
            self.assertEqual(self.chamar("estado")["estado"]["conteudo"]["janelas"][-1]["tipo"], "backup_falhou")
            self.ponte.fechar_mesmo_assim()
        self.ponte._janela.destroy.assert_called_once()
        self.assertTrue(recuperacao.ler()["fechado_normalmente"])
        self.assertEqual(self.ponte.chamar("estado"), "null")
        self.assertEqual(self.ponte.esperar(10 ** 9), -1, "quem esperava é solto")


class TestJanela(unittest.TestCase):
    def test_pagina_vai_inteira_num_texto(self):
        html = janela.pagina()
        for marca in ("/*ESTILO*/", "/*PROGRAMA*/", "archivo.woff2", "http://", "https://"):
            self.assertNotIn(marca, html.replace("http://www.w3.org/2000/svg", ""), marca)
        self.assertIn("data:font/woff2;base64,", html)

    def test_a_tela_sabe_desenhar_tudo(self):
        """Toda janelinha e toda página do programa têm um desenho, e toda ação pedida pela tela existe."""
        html = janela.pagina()
        tipos = {c.tipo for c in vars(janelas).values() if isinstance(c, type) and issubclass(c, janelas.Janela) and c.tipo}
        self.assertGreater(len(tipos), 10)
        for tipo in tipos:
            self.assertIn(f"JANELAS.{tipo} =", html)

    def test_sinal_do_sistema_fecha_direito(self):
        """Fechar o Terminal (SIGHUP) ou desligar o Mac (SIGTERM), com a thread principal ocupada."""
        filho = textwrap.dedent("""
            import os, signal, sys, threading
            from inventario import recuperacao
            from inventario.interface import janela, ponte
            fechou = threading.Event()
            janela.atender_sinais_de_encerramento(lambda: (p._encerrar(silencioso=True), fechou.set()))
            p = ponte.Ponte(iniciar_bastao=False)
            p._comecar()
            p.chamar("estado")
            while p._programa is None: pass
            if sys.platform == "win32":
                import ctypes                       # o mesmo aviso que chega ao fechar a janela preta
                ctypes.windll.kernel32.GenerateConsoleCtrlEvent(1, 0)
            else:
                os.kill(os.getpid(), getattr(signal, sys.argv[1]))
            assert fechou.wait(5), "não fechou"
            print("FECHADO", recuperacao.ler()["fechado_normalmente"], flush=True)
            os._exit(0)
        """)
        windows = sys.platform == "win32"
        opcoes = {"creationflags": subprocess.CREATE_NEW_CONSOLE} if windows else {}
        for sinal in ("CTRL_BREAK",) if windows else ("SIGHUP", "SIGTERM"):
            r = subprocess.run([sys.executable, "-c", filho, sinal], cwd=RAIZ, capture_output=True, text=True, timeout=30, **opcoes,
                               env={**os.environ, "PYTHONPATH": RAIZ, "INVENTARIO_DADOS": tempfile.mkdtemp()})
            self.assertIn("FECHADO True", r.stdout, r.stderr)

    @unittest.skipUnless(sys.platform == "win32", "só no Windows")
    def test_os_sons_do_windows_existem(self):
        for nome in util.SONS_WINDOWS.values():
            self.assertTrue(os.path.exists(rf"{os.environ['SystemRoot']}\Media\{nome}.wav"), nome)

    def test_dois_programas_nao_abrem_juntos(self):
        with mock.patch.object(caminhos, "PASTA_DADOS", tempfile.mkdtemp()):
            trava = janela._travar_instancia()
            self.assertIsNotNone(trava)
            self.assertIsNone(janela._travar_instancia())
            trava.close()


if __name__ == "__main__":
    unittest.main()
