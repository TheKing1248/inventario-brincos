"""Pedidos ao bastão (hora, bateria, versão) e temperatura, com um bastão de mentira."""

import os
import queue
import sys
import time
import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest import mock

import testes  # noqa: F401
from inventario.bastao import conexao_ble
from inventario.bastao import protocolo as P
from testes.test_interface import ComPrograma

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ferramentas"))
from simulador_bastao import BastaoSimulado    # noqa: E402

TAG = "900000000000001"


def linha(temperatura=""):
    texto = f"UFDXB    900 000000000001{temperatura}*"
    return texto + P.calcular_codigo(texto)


class ClienteFalso:
    """Faz o papel do BleakClient, com o bastão simulado do outro lado."""
    nome, mudo, atual = "RFID_UART", False, None

    def __init__(self, disp, timeout, disconnected_callback):
        self.caract = SimpleNamespace(uuid=P.UUID_DADOS, properties=["notify", "write-without-response"])
        self.services = [SimpleNamespace(uuid=P.UUID_SERVICO, description="", characteristics=[self.caract])]
        self.bastao, self.enviados = BastaoSimulado(), []
        ClienteFalso.atual = self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False

    async def start_notify(self, caract, receber):
        self.receber = receber

    async def write_gatt_char(self, caract, dados, response):
        self.enviados.append(bytes(dados))
        if not self.mudo:
            # um brinco lido no meio do pedido não pode ser tomado pela resposta, nem se perder
            self.receber(caract, bytearray((linha(" 35.0") + "\r").encode()))
            self.receber(caract, bytearray(self.bastao.receber(bytes(dados))[1]))


class TestConversa(unittest.TestCase):
    def conectar(self, nome="RFID_UART", mudo=False, ate=None):
        async def achar(endereco, timeout):
            return SimpleNamespace(name=nome)
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(ClienteFalso, "mudo", mudo).start()
        mock.patch.object(conexao_ble, "BleakClient", ClienteFalso).start()
        mock.patch.object(conexao_ble.BleakScanner, "find_device_by_address", achar).start()
        mock.patch.object(conexao_ble, "ESPERA_RESPOSTA_S", 0.1).start()
        fila, eventos = queue.Queue(), []
        leitor = conexao_ble.LeitorBLE(fila)
        self.addCleanup(leitor.encerrar)
        leitor.conectar("endereco")
        limite = time.monotonic() + (3 if ate else 0.4)
        while time.monotonic() < limite and not (ate and any(ate(e) for e in eventos)):
            try:
                eventos.append(fila.get(timeout=0.05))
            except queue.Empty:
                pass
        return eventos

    def test_ao_conectar_acerta_a_hora_e_le_a_bateria(self):
        eventos = self.conectar(ate=lambda e: e[0] == "aparelho" and "bateria" in e[1])
        self.assertEqual([e[1] for e in eventos if e[0] == "aparelho"],
                         [{"versao": "4.55"}, {"hora": True}, {"bateria": 80}])
        self.assertLess(abs((datetime.now() - ClienteFalso.atual.bastao.hora).total_seconds()), 5)
        self.assertEqual([p[3] for p in ClienteFalso.atual.enviados], [0x22, 0x20, 0x25])
        self.assertEqual({e[1] for e in eventos if e[0] == "tag"}, {TAG})
        self.assertFalse([e for e in eventos if e[0] == "recusada"])

    def test_sem_resposta_para_de_pedir_e_segue_conectado(self):
        eventos = self.conectar(mudo=True)
        self.assertEqual(len(ClienteFalso.atual.enviados), 1)
        self.assertEqual([e[1] for e in eventos if e[0] == "status"][-1], "conectado")
        ClienteFalso.atual.receber(None, bytearray((linha() + "\r").encode()))      # e ainda recebe leituras

    def test_outro_aparelho_nao_recebe_nada(self):
        self.conectar(nome="Outro leitor")
        self.assertEqual(ClienteFalso.atual.enviados, [])


class TestPedidos(unittest.TestCase):
    def test_pedidos_e_respostas_da_gravacao(self):
        self.assertEqual(P.pedido_da_hora(datetime(2026, 12, 22, 15, 22, 37)),
                         bytes.fromhex("0AFF08201A0C160F162549"))
        self.assertEqual(P.montar_pedido(P.PEDIR_BATERIA), bytes.fromhex("0AFF0225D0"))
        self.assertEqual(P.dados_da_resposta(bytes.fromhex("0B000300648E")), b"\x00\x64")
        for ruim in ("0B000300648F", "0B0003006", "80", "8E0264", ""):
            self.assertIsNone(P.dados_da_resposta(bytes.fromhex(ruim if len(ruim) % 2 == 0 else ruim + "0")))
        self.assertIsNone(P.dados_da_resposta(linha().encode()))

    def test_temperatura(self):
        self.assertEqual(P.extrair_temperatura(linha(" 35.0")), 35.0)
        self.assertEqual(P.extrair_tag(linha(" 35.0")), TAG)
        self.assertIsNone(P.problema_da_linha(linha(" 35.0")))
        for sem in (linha(), TAG, f"manual: {TAG}", "900 000000000001"):
            self.assertIsNone(P.extrair_temperatura(sem))


class TestNaTela(ComPrograma):
    def ler(self, texto):
        self.app.fila.put(("tag", TAG, "FDXB", texto))
        self.app.processar_fila()

    def test_temperatura_aparece_e_fica_guardada_uma_vez(self):
        self.pedir("app.abrir", pagina="entrada")
        self.ler(linha(" 35.0"))
        self.assertIn("35,0 °C", self.app.painel["detalhe"])
        self.ler(linha(" 35.0"))                # o bastão repetiu a mesma leitura
        self.assertEqual(self.app.painel["detalhe"].count("°C"), 1)
        self.assertEqual(self.db.con.execute("SELECT COUNT(*) FROM temperaturas").fetchone()[0], 1)
        self.assertEqual(self.db.ultima_temperatura(TAG)["temperatura"], 35.0)

    def test_leitura_sem_temperatura_continua_igual(self):
        self.pedir("app.abrir", pagina="entrada")
        self.ler(linha())
        self.assertNotIn("°C", self.app.painel["detalhe"])
        self.assertIsNone(self.db.ultima_temperatura(TAG))

    def test_consulta_em_brincos_mostra_a_temperatura(self):
        self.pedir("app.abrir", pagina="brincos")
        self.ler(linha(" 38.5"))
        self.assertIn("38,5 °C", self.tela()["aviso"]["texto"])

    def test_bateria_vale_enquanto_conectado(self):
        for evento in (("status", "conectado", "Conectado: RFID_UART"), ("aparelho", {"bateria": 64})):
            self.app.fila.put(evento)
        self.app.processar_fila()
        self.assertEqual(self.tela()["conexao"]["bateria"], 64)
        self.app.fila.put(("status", "desconectado", "Bastão desconectado"))
        self.app.processar_fila()
        self.assertIsNone(self.tela()["conexao"]["bateria"])


if __name__ == "__main__":
    unittest.main()
