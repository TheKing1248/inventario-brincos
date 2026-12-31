"""A balança por Bluetooth: descobrir o formato pelos pesos digitados, conferir o primeiro peso e pesar no Manejo.

Os formatos daqui são inventados: o da S3 não é conhecido. As regras são as de ScaleLearnerTest.kt, no app."""

import queue
import random
import struct
import time
import unittest
from types import SimpleNamespace
from unittest import mock

from inventario import manejo as M
from inventario import rebanho as R
from inventario.balanca import conexao_ble
from inventario.balanca.aprendiz import Aprendiz, Firmeza, Regras
from inventario.balanca.protocolo import Peso
from testes.test_interface import ComPrograma

CHIPS = [f"9000000000003{n:02d}" for n in range(6)]


def mensagem(kg, n=7):
    """Um contador, dois bytes com o peso em décimos, um byte de situação."""
    return bytes([n % 256]) + int(kg * 10).to_bytes(2, "little") + b"\x01"


def ensinar(kgs, formato):
    a, regras = Aprendiz(), None
    for n, kg in enumerate(kgs):
        a.receber("x", formato(kg, n))
        regras = a.digitado(kg)
    return regras


class TestAprendiz(unittest.TestCase):
    def test_tres_pesos_diferentes(self):
        self.assertIsNone(ensinar((402.5, 351), mensagem))
        self.assertIsNone(ensinar((402.5, 402, 403.5, 402.5), mensagem), "pesos parecidos não provam nada")
        regras = ensinar((402.5, 351, 498), mensagem)
        self.assertEqual(regras.ler("x", mensagem(377.5, 99)), 377.5)
        self.assertIsNone(regras.ler("y", mensagem(377.5)))
        self.assertEqual(Regras.abrir(regras.guardar()).regras, regras.regras)
        self.assertIn("x|u2l|1|10", regras.guardar(), "o mesmo texto que o app guarda")
        self.assertIsNone(Regras.abrir("lixo;x|zz|1|1;x|u2l|1|0"))

    def test_texto_e_numero_real(self):
        self.assertEqual(ensinar((402.5, 351, 498), lambda kg, _n: f"S3 {kg} kg".encode()).ler("x", b"S3 377.5 kg"), 377.5)
        self.assertEqual(ensinar((402.5, 351, 498), lambda kg, _n: b"\x01" + struct.pack(">f", kg)).ler("x", b"\x01" + struct.pack(">f", 377.5)), 377.5)

    def test_digitado_errado_nao_atrapalha(self):
        a = Aprendiz()
        for veio, digitou in ((402.5, 402.5), (351, 351), (498, 120)):
            a.receber("x", mensagem(veio))
            self.assertIsNone(a.digitado(digitou))
        a.receber("x", mensagem(444))
        self.assertIsNotNone(a.digitado(444))
        self.assertEqual(a.provas, [402.5, 351, 444])

    def test_o_que_nao_e_peso_nao_ensina(self):
        self.assertIsNone(ensinar((402.5, 351, 498, 377, 420), lambda _kg, n: bytes([1, 2, n, 4, 5, 6])))
        sorte = random.Random(7)
        for _ in range(60):
            self.assertIsNone(ensinar((402.5, 351, 498, 377), lambda _kg, _n: sorte.randbytes(20)))

    def test_regras_que_discordam_nao_dao_peso(self):
        def gramas(kg, _n=0):
            return int(kg * 100).to_bytes(4, "little")
        regras = ensinar((402.5, 351, 498), gramas)
        self.assertEqual(regras.ler("x", gramas(600)), 600)
        self.assertIsNone(regras.ler("x", gramas(700)))

    def test_firme_e_o_que_nao_muda(self):
        agora = [0.0]
        f = Firmeza(lambda: agora[0])
        self.assertFalse(f.receber(400).estavel)
        agora[0] = 1
        self.assertFalse(f.receber(410).estavel)
        agora[0] = 3
        self.assertTrue(f.de_novo().estavel)
        self.assertFalse(f.receber(300).estavel)


class NaTela(ComPrograma):
    def setUp(self):
        super().setUp()
        self.fazenda = R.salvar_fazenda(self.db, "Modelo")
        self.animais = [R.identificar_animal(self.db, self.fazenda, chip=c, categoria="Boi")["animal_id"] for c in CHIPS]
        self.balanca = self.app.balanca

    def eventos(self, *eventos):
        for e in eventos:
            self.app.fila.put(e)
        self.app.processar_fila()

    def ligar(self):
        self.balanca.conectar("AA:BB", "S3 1234")
        self.eventos(("balanca_ble", "conectado", "Balança no Bluetooth: S3 1234"))

    def no_bluetooth(self, *dados):
        self.eventos(*(("dados_balanca", "ffe1", d) for d in dados))

    def cabo(self, *pesos):
        self.eventos(*(("peso", Peso(float(p), True)) for p in pesos))

    def pesagem(self, *mais):
        self.pedir("app.abrir", pagina="manejo")
        self.pedir("pagina.iniciar", tipo="pesagem", fazenda_id=self.fazenda)
        for m in mais:
            self.pedir("pagina.acrescentar", tipo=m)

    def pesos(self):
        return [i["valor"] for i in self.db.con.execute(
            "SELECT a.valor FROM manejo_animais a JOIN manejos m ON m.id=a.manejo_id WHERE m.tipo=? ORDER BY a.id", (M.PESAGEM,))]


class TestPrimeiroPeso(NaTela):
    def test_balanca_nova_so_grava_depois_de_conferida(self):
        self.pesagem()
        self.bastao(CHIPS[0])
        self.cabo(400, 400, 400)
        self.assertEqual(self.pesos(), [])
        self.assertTrue(self.tela()["balanca"]["conferir"])
        self.pedir("app.conferir_balanca")
        self.assertEqual(self.pesos(), ["400"])
        self.cabo(0, 380.5, 380.5)
        self.bastao(CHIPS[1])
        self.assertEqual(self.pesos(), ["400", "380,5"], "lido o brinco, o peso entra e segue direto")


class TestPesagemNoManejo(NaTela):
    def setUp(self):
        super().setUp()
        self.pesagem()
        self.cabo(0)
        self.balanca.confiar()

    def test_um_peso_por_animal(self):
        self.bastao(CHIPS[0])
        self.cabo(400, 400)
        self.bastao(CHIPS[1])
        self.cabo(400, 400)
        self.assertEqual(self.pesos(), ["400"], "o de cima já foi gravado")
        self.pedir("pagina.responder", valor=["390"])
        self.bastao(CHIPS[2])
        self.cabo(400)
        self.assertEqual(self.pesos(), ["400", "390"], "o digitado também ocupa a balança")
        self.cabo(3, 350, 350)
        self.assertEqual(self.pesos(), ["400", "390", "350"])

    def test_apagado_e_pesado_de_novo(self):
        self.bastao(CHIPS[0])
        self.cabo(400, 400)
        self.pedir("pagina.apagar")
        self.assertEqual(self.pesos(), [])
        self.bastao(CHIPS[0])
        self.cabo(405, 405)
        self.assertEqual(self.pesos(), ["405"])

    def test_com_outra_pergunta_a_balanca_so_responde_o_peso(self):
        self.pedir("pagina.acrescentar", tipo="escore")
        self.bastao(CHIPS[0])
        self.cabo(400, 400)
        self.assertEqual(self.pesos(), ["400"])
        self.assertEqual(self.pagina()["pede"]["tipo"], "escore")
        self.assertTrue(self.pedir("pagina.responder", valor=["3"]))
        self.assertIsNone(self.pagina()["pede"])

    def test_peso_posto_depois_num_animal_so_e_digitado(self):
        self.pedir("pagina.acrescentar", tipo="vacina", produto="Teste")
        pesagem = next(m["id"] for m in M.abertos(self.db) if m["tipo"] == M.PESAGEM)
        self.pedir("pagina.ligar", manejo_id=pesagem, ligado=False)
        self.bastao(CHIPS[0])
        self.cabo(0, 380, 380)
        self.pedir("pagina.mudar_animal", animal_id=self.animais[0], manejo_id=pesagem, feito=True)
        self.cabo(380, 380)
        self.assertEqual(self.pesos(), [], "quem está em cima pode ser outro")


class TestAprenderNoTrabalho(NaTela):
    def digitar_tres(self):
        for chip, kg in zip(CHIPS, (402.5, 351, 498)):
            self.no_bluetooth(mensagem(kg), mensagem(kg), mensagem(kg))
            self.bastao(chip)
            self.pedir("pagina.responder", valor=[str(kg)])

    def test_digita_tres_aceita_e_passa_a_entrar_sozinho(self):
        self.pesagem()
        self.ligar()
        self.no_bluetooth(*[mensagem(402.5)] * 3)
        self.assertTrue(self.tela()["balanca"]["aprendendo"])
        self.digitar_tres()
        self.assertEqual(self.app.janelas[-1].dados()["provas"], ["402,5 kg", "351 kg", "498 kg"])
        self.assertEqual(self.pesos(), ["402,5", "351", "498"])
        self.na_janela("aceitar")
        relogio = [100.0]
        self.balanca._firmeza = Firmeza(lambda: relogio[0])
        self.no_bluetooth(mensagem(0))
        self.bastao(CHIPS[3])
        self.no_bluetooth(mensagem(377.5))
        self.assertEqual(len(self.pesos()), 3, "acabou de subir")
        relogio[0] += 3                                     # a balança calou: o tique firma o peso
        for _ in range(2):
            self.balanca._tique = 0
            self.app.processar_fila()
        self.assertEqual(self.pesos()[-1], "377,5")
        self.assertIn("DIGITADO 351 kg", "\n".join(self.balanca.registro))
        self.pedir("app.voltar_a_digitar_o_peso")
        self.assertFalse(self.balanca.confiada or self.balanca.regras)

    def test_recusado_continua_digitando(self):
        self.pesagem()
        self.ligar()
        self.digitar_tres()
        self.na_janela("fechar")
        self.assertIsNone(self.balanca.regras)
        self.bastao(CHIPS[3])
        self.no_bluetooth(*[mensagem(377.5)] * 4)
        self.assertEqual(len(self.pesos()), 3)

    def test_registro_conta_as_repetidas(self):
        self.pesagem()
        self.ligar()
        self.no_bluetooth(*[b"\x01A"] * 3)
        self.assertTrue(self.balanca.registro[-1].endswith("ffe1 01 41 |.A|  ×3 vezes"))


class ClienteFalso:
    escritos = 0

    def __init__(self, disp, timeout, disconnected_callback):
        self.caiu = disconnected_callback
        c = SimpleNamespace(uuid="0000ffe1-0000-1000-8000-00805f9b34fb", properties=["notify", "write"])
        self.services = [SimpleNamespace(uuid="0000ffe0-0000-1000-8000-00805f9b34fb", characteristics=[c])]
        ClienteFalso.atual = self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False

    async def start_notify(self, _c, receber):
        receber(None, bytearray(b"[402.5]"))

    async def write_gatt_char(self, *_a, **_k):
        ClienteFalso.escritos += 1


class TestConexao(unittest.TestCase):
    def setUp(self):
        async def achar(_endereco, timeout):
            return SimpleNamespace(name="S3 1234")

        async def descobrir(timeout, return_adv):
            return {"1": (SimpleNamespace(name="Fone"), SimpleNamespace(local_name=None, rssi=-40)),
                    "2": (SimpleNamespace(name=None), SimpleNamespace(local_name="S3 1234", rssi=-70)),
                    "3": (SimpleNamespace(name=None), SimpleNamespace(local_name=None, rssi=-30))}
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(conexao_ble, "BleakClient", ClienteFalso).start()
        mock.patch.object(conexao_ble.BleakScanner, "find_device_by_address", achar).start()
        mock.patch.object(conexao_ble.BleakScanner, "discover", descobrir).start()
        mock.patch.object(conexao_ble, "TENTAR_DE_NOVO_S", 0.05).start()
        self.fila = queue.Queue()
        self.ble = conexao_ble.BalancaBLE(self.fila)
        self.addCleanup(self.ble.encerrar)

    def esperar(self, tipo, vezes=1):
        achados, limite = [], time.monotonic() + 3
        while len(achados) < vezes and time.monotonic() < limite:
            try:
                e = self.fila.get(timeout=0.1)
            except queue.Empty:
                continue
            if e[:len(tipo)] == tipo:
                achados.append(e)
        self.assertEqual(len(achados), vezes, tipo)
        return achados

    def test_so_escuta_e_reconecta(self):
        self.ble.ligar("2")
        self.assertEqual(self.esperar(("dados_balanca",))[0], ("dados_balanca", "ffe1", b"[402.5]"))
        self.esperar(("balanca_ble", "conectado"))
        cliente = ClienteFalso.atual
        self.ble._loop.call_soon_threadsafe(cliente.caiu, cliente)
        self.esperar(("balanca_ble", "conectado"))
        self.assertIsNot(ClienteFalso.atual, cliente)
        self.assertEqual(ClienteFalso.escritos, 0)
        self.ble.desligar()
        self.esperar(("balanca_ble", "desconectado"))

    def test_busca_poe_a_balanca_na_frente(self):
        self.ble.procurar()
        self.assertEqual(self.esperar(("balancas",))[0][1], [("2", "S3 1234", -70, True), ("3", "Sem nome, bem perto 3", -30, False), ("1", "Fone", -40, False)])


if __name__ == "__main__":
    unittest.main()
