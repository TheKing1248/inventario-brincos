"""Recuperação após travamento: o programa é morto de verdade (SIGKILL) no meio de uma sessão,
como numa queda de energia, e depois a sessão é retomada."""

import os
import subprocess
import sys
import tempfile
import textwrap
import tkinter as tk
import unittest
from unittest import mock

import testes  # noqa: F401
from inventario import caminhos, recuperacao
from inventario.interface import janela_principal as J
from inventario.interface.inicio import preparar_sem_tela

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Programa filho: faz o que a janela faz a cada leitura (grava a leitura no banco e o marcador de
# recuperação) e se mata com SIGKILL no meio da sessão, sem fechar nada. Não abre janela: no macOS,
# um processo em segundo plano pode ficar esperando para sempre ao criar uma janela Tk.
# Que a janela realmente grava o marcador a cada leitura é conferido em test_janela_grava_marcador.
FILHO = textwrap.dedent("""
    import os, signal, sys
    from inventario import caminhos, estoque, recuperacao
    caminhos.ARQ_BANCO = sys.argv[1]
    from inventario.armazenamento.banco import Banco
    db = Banco(caminhos.ARQ_BANCO)
    s1 = db.nova_sessao("Entrada", modo="entrada")
    for tag in ("901025000000001", "901025000000002", "901025000000003"):
        estoque.processar_leitura(db, s1, tag, "entrada")
    db.fechar_sessao(s1)
    sid = db.nova_sessao("Saída", modo="saida")
    for tag in ("901025000000001", "901025000000002"):
        estoque.processar_leitura(db, sid, tag, "saida", motivo_saida="vendido")
        recuperacao.registrar({"sessao_id": sid, "modo": "saida", "lote": "", "local": "",
                               "motivo_saida": "vendido", "ultima_tag": tag})
    print("SESSAO", sid, flush=True)
    os.kill(os.getpid(), signal.SIGKILL)        # queda de energia: nada de fechar direito
""")


def _todos(widget):
    for filho in widget.winfo_children():
        yield filho
        yield from _todos(filho)


class TestRecuperacao(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.mkdtemp()
        self.banco = os.path.join(self.pasta, "inventario.db")
        self.config = os.path.join(self.pasta, "config.json")
        mock.patch.object(caminhos, "ARQ_BANCO", self.banco).start()
        mock.patch.object(caminhos, "ARQ_CONFIG", self.config).start()
        mock.patch("inventario.interface.janela_principal.tocar_som").start()
        # a pergunta "emitir relatório?" responde sim sozinha nos testes
        mock.patch.object(J.App, "_perguntar_relatorio", return_value=True).start()
        self.addCleanup(mock.patch.stopall)

    def travar_no_meio_da_saida(self):
        r = subprocess.run([sys.executable, "-c", FILHO, self.banco, self.config], cwd=RAIZ,
                           capture_output=True, text=True, timeout=30,
                           env={**os.environ, "PYTHONPATH": RAIZ})
        self.assertEqual(r.returncode, -9, f"o filho deveria ter morrido com SIGKILL: {r.stderr}")
        return int(r.stdout.split("SESSAO")[1])

    def abrir(self, prep):
        # só aqui: abrir relatório no Finder/navegador fica desligado (não pode valer para o filho)
        mock.patch("inventario.interface.util.subprocess.Popen").start()
        root = tk.Tk()
        root.withdraw()
        app = J.App(root, prep, iniciar_bastao=False)
        root.update()
        return root, app

    def test_retomar_depois_de_sigkill(self):
        sid = self.travar_no_meio_da_saida()

        prep = preparar_sem_tela()
        r = prep.interrupcao
        self.assertIsNotNone(r, "o travamento tem de ser detectado")
        self.assertEqual(r["sessao"]["id"], sid)
        self.assertEqual(r["brincos_lidos"], 2, "as duas saídas lidas antes da queda continuam gravadas")
        self.assertEqual(r["motivo_saida"], "vendido")
        self.assertEqual(r["ultima_leitura"]["tag"], "901025000000002")
        self.assertTrue(prep.verificacao["ok"], "o banco tem de continuar íntegro depois do SIGKILL")

        prep.acao_interrupcao = "retomar"
        root, app = self.abrir(prep)
        try:
            self.assertEqual(app.sessao_id, sid)
            self.assertEqual(app.var_modo.get(), "saida")
            self.assertEqual(app.cb_motivo.get(), "vendido")
            self.assertIn("retomada", app.painel.lbl_info.cget("text"))
            self.assertEqual(app.db.sessao(sid)["interrupcoes"], 1)
            app._ultimo_evento = ("", 0)
            app.registrar_tag("901025000000003", "FDXB", "x")          # continua de onde parou
            self.assertEqual(app.db.brinco("901025000000003")["status"], "vendido")
            self.assertEqual(len(app.db.leituras_sessao(sid)), 3)
            self.assertEqual(app.db.em_estoque(), 0)
            app.config["relatorio_geral_auto"] = False
            app.sair()                                                 # agora fecha direito
        finally:
            try:
                root.destroy()
            except tk.TclError:
                pass
        self.assertTrue(recuperacao.ler()["fechado_normalmente"])
        prep2 = preparar_sem_tela()
        self.assertIsNone(prep2.interrupcao, "depois de um fechamento normal não há o que recuperar")
        prep2.db.fechar()

    def test_finalizar_depois_de_sigkill(self):
        sid = self.travar_no_meio_da_saida()
        prep = preparar_sem_tela()
        prep.acao_interrupcao = "finalizar"
        pasta_rel = tempfile.mkdtemp()
        prep.config["pasta_relatorios"] = pasta_rel
        prep.config["abrir_relatorio"] = False
        root, app = self.abrir(prep)
        try:
            root.after(0, lambda: None)
            for _ in range(20):                       # a finalização é agendada logo após abrir
                root.update()
                root.after(30)
            self.assertIsNotNone(app.db.sessao(sid)["fim"], "a sessão interrompida foi finalizada")
            self.assertIsNone(app.sessao_id)
            self.assertTrue(any("sessao_" in n for n in os.listdir(pasta_rel)), "relatório da sessão gerado")
        finally:
            app.cancelar_tarefas()
            root.destroy()

    def test_tela_inicial_oferece_retomar(self):
        from inventario.interface.inicio import TelaInicial
        sid = self.travar_no_meio_da_saida()
        root = tk.Tk()
        root.withdraw()
        recebido = []
        try:
            tela = TelaInicial(root, recebido.append)
            for _ in range(80):
                root.update()
                if hasattr(tela, "var_acao"):
                    break
                root.after(50)
            textos = " ".join(str(w.cget("text")) for w in _todos(tela) if "text" in w.keys())
            self.assertIn("fechado inesperadamente", textos)
            self.assertIn("2 brinco(s) lido(s)", textos)
            self.assertIn("Retomar a sessão", textos)
            self.assertEqual(tela.var_modo.get(), "saida")
            tela._comecar()
            self.assertEqual(recebido[0].interrupcao["sessao"]["id"], sid)
            self.assertEqual(recebido[0].acao_interrupcao, "retomar")
            recebido[0].db.fechar()
        finally:
            root.destroy()

    def test_janela_grava_marcador(self):
        root, app = self.abrir(preparar_sem_tela())
        try:
            app.var_modo.set("saida")
            app.trocar_modo()
            app.cb_motivo.set("morto")
            app.salvar_config()
            app._ultimo_evento = ("", 0)
            app.registrar_tag("901025000000007", "FDXB", "x")
            m = recuperacao.ler()
            self.assertFalse(m["fechado_normalmente"])
            self.assertEqual((m["sessao_id"], m["modo"], m["motivo_saida"], m["ultima_tag"]),
                             (app.sessao_id, "saida", "morto", "901025000000007"))
        finally:
            app.cancelar_tarefas()
            app.db.fechar()
            root.destroy()

    def test_falha_grave_fica_registrada(self):
        script = ("import faulthandler; from inventario import recuperacao; "
                  "recuperacao.ativar_registro_de_travamentos(); faulthandler._sigsegv()")
        dados = tempfile.mkdtemp()
        subprocess.run([sys.executable, "-c", script], cwd=RAIZ, capture_output=True, timeout=60,
                       env={**os.environ, "PYTHONPATH": RAIZ, "INVENTARIO_DADOS": dados})
        with open(os.path.join(dados, "travamentos.log"), encoding="utf-8") as f:
            self.assertIn("Segmentation fault", f.read())


if __name__ == "__main__":
    unittest.main()
