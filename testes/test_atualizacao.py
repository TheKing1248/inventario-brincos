"""A atualização pelo GitHub: o que o programa aceita, o que recusa e como troca o aplicativo."""

import hashlib
import json
import os
import plistlib
import subprocess
import sys
import tempfile
import unittest

import testes  # noqa: F401
from inventario import VERSAO, atualizacao as A
from inventario.armazenamento.esquema import VERSAO_DO_ESQUEMA as ESQUEMA
from testes.test_interface import ComPrograma

PACOTE = A.PACOTES + "v9.0.0/Inventario-de-Brincos-9.0.0-arm64.zip"


def aviso(**muda):
    d = {"versao": "9.0.0", "arquivo": PACOTE, "sha256": "a" * 64, "tamanho": 10, "arquitetura": "arm64", "esquema": ESQUEMA,
         "novidades": ["Uma novidade"]}
    d.update(muda)
    return json.dumps(d)


class TestAviso(unittest.TestCase):
    def test_le_o_que_o_github_publica(self):
        info = A.ler(aviso())
        self.assertEqual((info["versao"], info["novidades"]), ("9.0.0", ["Uma novidade"]))
        self.assertTrue(A.e_nova(info, "3.0.0"))
        self.assertFalse(A.e_nova(info, "9.0.0"))
        self.assertTrue(A.e_nova(A.ler(aviso(versao="3.10.0")), "3.9.9"), "compara número, não texto")

    def test_recusa_o_que_nao_serve(self):
        for ruim in ("", "{}", "não é json", aviso(versao="9.0; rm -rf"), aviso(sha256="curto"), aviso(tamanho=0),
                     aviso(tamanho=A.TAMANHO_MAXIMO + 1), aviso(arquivo="https://outro.example/x.zip"),
                     aviso(arquivo="http://github.com/TheKing1248/inventario-brincos/releases/download/v9/x.zip"),
                     aviso(arquivo=A.PACOTES + "v9/x.dmg")):
            with self.assertRaises(A.ErroAtualizacao, msg=ruim):
                A.ler(ruim)

    def test_quando_nao_da_para_instalar_daqui(self):
        info = A.ler(aviso())
        self.assertEqual(A.impedimento(info, "arm64", ESQUEMA, sozinho=True), "")
        self.assertIn("x86_64", A.impedimento(info, "x86_64", ESQUEMA, sozinho=True))
        self.assertIn("mais antigo", A.impedimento(info, "arm64", ESQUEMA + 1, sozinho=True))
        self.assertIn("código", A.impedimento(info, "arm64", ESQUEMA, sozinho=False))

    def test_o_publicador_escreve_o_que_o_programa_le(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ferramentas"))
        import publicar
        with tempfile.TemporaryDirectory() as pasta:
            pacote = os.path.join(pasta, f"Inventario-de-Brincos-{VERSAO}-arm64.zip")
            with open(pacote, "wb") as f:
                f.write(b"pacote")
            info = A.ler(json.dumps(publicar.informacao(pacote, maquina="arm64")))
        self.assertEqual((info["versao"], info["sha256"]), (VERSAO, hashlib.sha256(b"pacote").hexdigest()))
        self.assertTrue(info["novidades"], "a versão do código tem entrada em VERSOES.md")
        self.assertEqual(publicar.novidades("1.0.0", "## 1.0.0 (x)\n\n- **Um** [elo](http://x)\n- dois\n\n## 0.9 (y)\n- não"),
                         ["Um elo", "dois"])


class ComPasta(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.mkdtemp()
        self._antes = A.pasta_de_trabalho
        A.pasta_de_trabalho = lambda: os.path.join(self.pasta, "atualizacao")
        self.addCleanup(lambda: setattr(A, "pasta_de_trabalho", self._antes))

    def app(self, onde, versao="9.0.0", identificador=A.IDENTIFICADOR, marca="novo"):
        app = os.path.join(onde, A.ARQUIVO_APP)
        os.makedirs(os.path.join(app, "Contents", "MacOS"))
        with open(os.path.join(app, "Contents", "Info.plist"), "wb") as f:
            plistlib.dump({"CFBundleIdentifier": identificador, "CFBundleShortVersionString": versao}, f)
        with open(os.path.join(app, "marca.txt"), "w") as f:
            f.write(marca)
        return app


class TestDownload(ComPasta):
    def info(self, conteudo=b"pacote de verdade"):
        return A.ler(aviso(sha256=hashlib.sha256(conteudo).hexdigest(), tamanho=len(conteudo)))

    def baixa(self, conteudo):
        def buscar(endereco, destino, limite_s):
            self.assertEqual(endereco, PACOTE)
            with open(destino, "wb") as f:
                f.write(conteudo)
        return buscar

    def test_confere_o_arquivo_baixado(self):
        pacote = A.baixar(self.info(), self.baixa(b"pacote de verdade"))
        self.assertTrue(os.path.exists(pacote))

    def test_um_byte_trocado_e_recusado_e_apagado(self):
        for ruim in (b"pacote de verdadE", b"pacote de verdade!", b""):
            with self.assertRaises(A.ErroAtualizacao):
                A.baixar(self.info(), self.baixa(ruim))
            self.assertFalse(os.path.exists(os.path.join(A.pasta_de_trabalho(), "pacote.zip")))

    def test_so_aceita_o_proprio_programa_na_versao_anunciada(self):
        info = self.info()
        certo = A.abrir_pacote("p.zip", info, lambda p, pasta: self.app(pasta), lambda app: "9.0.0")
        self.assertTrue(certo.endswith(A.ARQUIVO_APP))
        casos = [(lambda p, pasta: None, "9.0.0"), (lambda p, pasta: self.app(pasta, versao="8.0.0"), "9.0.0"),
                 (lambda p, pasta: self.app(pasta, identificador="outro.programa"), "9.0.0"),
                 (lambda p, pasta: self.app(pasta), ""), (lambda p, pasta: self.app(pasta), "8.0.0")]
        for extrair, responde in casos:
            with self.assertRaises(A.ErroAtualizacao):
                A.abrir_pacote("p.zip", info, extrair, lambda app: responde)


@unittest.skipIf(sys.platform == "win32", "a troca é do macOS; o roteiro é de shell")
class TestTroca(ComPasta):
    def trocar(self, novo, instalado):
        """Roda o roteiro de verdade, com um programa que já fechou e sem abrir nada."""
        morto = subprocess.Popen([sys.executable, "-c", ""])
        morto.wait()
        roteiro = A.roteiro_da_troca(novo, instalado, morto.pid).replace("/usr/bin/open", "true")
        os.makedirs(A.pasta_de_trabalho(), exist_ok=True)
        return subprocess.run(["/bin/sh", "-c", roteiro], capture_output=True, text=True)

    def marca(self, app):
        with open(os.path.join(app, "marca.txt")) as f:
            return f.read()

    def test_troca_e_guarda_o_anterior(self):
        instalado = self.app(os.path.join(self.pasta, "Applications"), versao="3.0.0", marca="antigo")
        novo = self.app(os.path.join(self.pasta, "novo"))
        self.trocar(novo, instalado)
        self.assertEqual(self.marca(instalado), "novo")
        self.assertEqual(self.marca(os.path.join(A.pasta_de_trabalho(), "anterior.app")), "antigo")
        self.assertFalse(os.path.exists(novo))
        A.limpar_depois_de_atualizar()
        self.assertFalse(os.path.exists(os.path.join(A.pasta_de_trabalho(), "anterior.app")))

    def test_se_a_troca_falha_o_anterior_volta(self):
        instalado = self.app(os.path.join(self.pasta, "Applications"), versao="3.0.0", marca="antigo")
        self.trocar(os.path.join(self.pasta, "não existe.app"), instalado)
        self.assertEqual(self.marca(instalado), "antigo")

    def test_nomes_com_espaco_e_aspas(self):
        instalado = self.app(os.path.join(self.pasta, "Meus 'Programas'"), versao="3.0.0", marca="antigo")
        novo = self.app(os.path.join(self.pasta, "novo $HOME"))
        self.trocar(novo, instalado)
        self.assertEqual(self.marca(instalado), "novo")

    def test_recusa_sem_permissao_e_acha_o_aplicativo(self):
        self.assertEqual(A.aplicativo_instalado("/Applications/Inventario de Brincos.app/Contents/MacOS/Inventario de Brincos"),
                         os.path.realpath("/Applications/Inventario de Brincos.app"))
        self.assertIsNone(A.aplicativo_instalado("/usr/bin/python3"))
        with self.assertRaises(A.ErroAtualizacao):
            A.preparar_troca(os.path.join(self.pasta, "nada.app"), os.path.join(self.pasta, "x.app"))


class TestNaTela(ComPrograma):
    def chega(self):
        self.app.processar_fila()

    def esperar(self):
        for t in __import__("threading").enumerate():
            if t.name == "atualizacao":
                t.join(5)
        self.chega()

    def test_aviso_no_inicio_e_janela(self):
        self.app.procurar_atualizacao(lambda: A.ler(aviso()))
        self.esperar()
        self.pedir("app.abrir", pagina="inicio")
        self.assertEqual(self.pagina()["avisos"][0]["texto"], "Atualizar para a versão 9.0.0")
        self.pedir("app.abrir_atualizacao")
        d = self.janela()["dados"]
        self.assertEqual((d["atual"], d["nova"], d["novidades"]), (VERSAO, "9.0.0", ["Uma novidade"]))

    def test_sem_versao_nova_e_sem_internet(self):
        self.app.procurar_atualizacao(lambda: A.ler(aviso(versao=VERSAO)))
        self.esperar()
        self.assertIsNone(self.app.atualizacao["nova"])
        self.assertTrue(self.app.atualizacao["procurada"])

        def sem_rede():
            raise A.ErroAtualizacao("Sem resposta do GitHub.")
        self.app.procurar_atualizacao(sem_rede)
        self.esperar()
        self.assertEqual(self.app.atualizacao["erro"], "Sem resposta do GitHub.")
        self.pedir("app.abrir", pagina="inicio")
        self.assertFalse(any("Atualizar" in a["texto"] for a in self.pagina()["avisos"]))

    def test_baixa_arma_a_troca_e_guarda_o_banco(self):
        self.app.atualizacao["nova"] = A.ler(aviso(arquitetura=""))
        antes = A.troca_sozinho
        A.troca_sozinho = lambda: True
        self.addCleanup(lambda: setattr(A, "troca_sozinho", antes))
        self.assertEqual(self.app.armar_troca(lambda app: None), "A versão nova ainda não foi baixada.")
        self.app.baixar_atualizacao(lambda info: "pacote.zip", lambda pacote, info: "/tmp/novo.app")
        self.esperar()
        self.assertEqual(self.app.atualizacao["estado"], "pronta")
        armado = []
        self.assertIsNone(self.app.armar_troca(armado.append))
        self.assertEqual(armado, ["/tmp/novo.app"])
        from inventario import caminhos
        self.assertTrue(os.listdir(os.path.join(caminhos.PASTA_DADOS, "antes_de_atualizar")), "cópia do banco antes de trocar")

    def test_download_ruim_nao_troca_nada(self):
        self.app.atualizacao["nova"] = A.ler(aviso(arquitetura=""))
        antes = A.troca_sozinho
        A.troca_sozinho = lambda: True
        self.addCleanup(lambda: setattr(A, "troca_sozinho", antes))

        def ruim(info):
            raise A.ErroAtualizacao("O arquivo baixado não é igual ao publicado.")
        self.app.baixar_atualizacao(ruim, lambda pacote, info: "x")
        self.esperar()
        self.assertEqual((self.app.atualizacao["estado"], self.app.atualizacao["app"]), ("", None))
        self.assertIn("não é igual", self.app.atualizacao["erro"])
        self.assertIsNotNone(self.app.armar_troca(lambda app: self.fail("não pode armar")))
