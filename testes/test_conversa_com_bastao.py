"""Pedidos ao bastão (hora, bateria, versão, apagar as leituras guardadas) e temperatura, com um bastão de mentira."""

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
from inventario.interface.acoes import Recado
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
    surdo_para = ()             # comandos que ficam sem resposta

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
        if not self.mudo and dados[3] not in self.surdo_para:
            # um brinco lido no meio do pedido não pode ser tomado pela resposta, nem se perder
            self.receber(caract, bytearray((linha(" 35.0") + "\r").encode()))
            self.receber(caract, bytearray(self.bastao.receber(bytes(dados))[1]))


class ComBastaoFalso(unittest.TestCase):
    def conectar(self, nome="RFID_UART", mudo=False, ate=None):
        async def achar(endereco, timeout):
            return SimpleNamespace(name=nome)
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(ClienteFalso, "mudo", mudo).start()
        mock.patch.object(conexao_ble, "BleakClient", ClienteFalso).start()
        mock.patch.object(conexao_ble.BleakScanner, "find_device_by_address", achar).start()
        mock.patch.object(conexao_ble, "ESPERA_RESPOSTA_S", 0.1).start()
        mock.patch.object(conexao_ble, "ESPERA_APAGAR_S", 0.1).start()
        self.fila = queue.Queue()
        self.leitor = conexao_ble.LeitorBLE(self.fila)
        self.addCleanup(self.leitor.encerrar)
        self.leitor.conectar("endereco")
        return self.esperar(ate)

    def esperar(self, ate):
        fila, eventos = self.fila, []
        limite = time.monotonic() + (3 if ate else 0.4)
        while time.monotonic() < limite and not (ate and any(ate(e) for e in eventos)):
            try:
                eventos.append(fila.get(timeout=0.05))
            except queue.Empty:
                pass
        return eventos


class TestConversa(ComBastaoFalso):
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


class TestApagarGuardadas(ComBastaoFalso):
    def setUp(self):
        self.conectar(ate=lambda e: e[0] == "aparelho" and "bateria" in e[1])
        self.cliente = ClienteFalso.atual
        self.cliente.enviados.clear()

    def resultado(self):
        return self.esperar(lambda e: e[0] == "guardadas")[-1]

    def comandos(self):
        return [p[3] for p in self.cliente.enviados]

    def test_contar_nao_apaga(self):
        self.leitor.contar_guardadas()
        self.assertEqual(self.resultado(), ("guardadas", "contadas", 3))
        self.assertEqual(self.comandos(), [0x40])

    def test_apaga_uma_vez_e_confere(self):
        self.leitor.apagar_guardadas(3)
        self.assertEqual(self.resultado(), ("guardadas", "apagadas", 0))
        self.assertEqual(self.comandos(), [0x40, 0x42, 0x40])

    def test_numero_diferente_do_confirmado_nao_apaga(self):
        self.leitor.apagar_guardadas(2)
        self.assertEqual(self.resultado(), ("guardadas", "mudou", 3))
        self.assertEqual(self.comandos(), [0x40])

    def test_sem_contagem_nao_apaga(self):
        self.cliente.surdo_para = (0x40,)
        self.leitor.apagar_guardadas(3)
        self.assertEqual(self.resultado(), ("guardadas", "sem_resposta", None))
        self.assertNotIn(0x42, self.comandos())

    def test_sem_confirmacao_nao_repete(self):
        self.cliente.surdo_para = (0x42,)
        self.leitor.apagar_guardadas(3)
        self.assertEqual(self.resultado(), ("guardadas", "sem_confirmacao", None))
        self.leitor.apagar_guardadas(3)         # a conexão não serve mais para pedidos
        self.assertEqual(self.resultado(), ("guardadas", "sem_resposta", None))
        self.assertEqual(self.comandos(), [0x40, 0x42])

    def test_desconectado_nao_envia(self):
        self.leitor.desconectar()
        self.esperar(lambda e: e[:2] == ("status", "desconectado"))
        self.leitor.apagar_guardadas(3)
        self.assertEqual(self.resultado(), ("guardadas", "sem_resposta", None))
        self.assertEqual(self.comandos(), [])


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


class TestJanelaDeApagar(ComPrograma):
    def setUp(self):
        super().setUp()
        self.app.bastao = mock.Mock()
        self.chegou(("status", "conectado", "Conectado: RFID_UART"), ("aparelho", {"versao": "4.55"}))

    def chegou(self, *eventos):
        for evento in eventos:
            self.app.fila.put(evento)
        self.app.processar_fila()

    def apagou(self):
        return [c.args[0] for c in self.app.bastao.apagar_guardadas.call_args_list]

    def test_so_apaga_depois_de_confirmar(self):
        self.pedir("app.apagar_guardadas")
        self.assertEqual(self.janela()["dados"]["passo"], "contando")
        self.na_janela("confirmar", quantas=737)        # ainda não há pergunta na tela
        self.chegou(("guardadas", "contadas", 737))
        self.assertEqual(self.janela()["dados"]["passo"], "pergunta")
        self.na_janela("confirmar", quantas=736)        # clique num botão que já não vale
        self.assertEqual(self.apagou(), [])
        self.na_janela("confirmar", quantas=737)
        self.na_janela("confirmar", quantas=737)        # clique duplo
        self.assertEqual(self.apagou(), [737])
        self.chegou(("guardadas", "apagadas", 0))
        self.assertEqual(self.janela()["dados"]["texto"], "As leituras do bastão foram apagadas.")

    def test_cancelar_nao_apaga(self):
        self.pedir("app.apagar_guardadas")
        self.chegou(("guardadas", "contadas", 737))
        self.na_janela("fechar")
        self.assertIsNone(self.janela())
        self.assertEqual(self.apagou(), [])

    def test_numero_mudou_pergunta_de_novo(self):
        self.pedir("app.apagar_guardadas")
        self.chegou(("guardadas", "contadas", 737))
        self.na_janela("confirmar", quantas=737)
        self.chegou(("guardadas", "mudou", 738))
        dados = self.janela()["dados"]
        self.assertEqual((dados["passo"], dados["quantas"], dados["mudou"]), ("pergunta", 738, True))

    def test_memoria_vazia_nao_oferece_apagar(self):
        self.pedir("app.apagar_guardadas")
        self.chegou(("guardadas", "contadas", 0))
        self.assertEqual(self.janela()["dados"]["texto"], "Não há leituras guardadas no bastão.")

    def test_resultado_aparece_mesmo_com_a_janela_fechada(self):
        self.pedir("app.apagar_guardadas")
        self.chegou(("guardadas", "contadas", 737))
        self.na_janela("confirmar", quantas=737)
        self.na_janela("fechar")
        self.chegou(("guardadas", "sem_confirmacao", None))
        self.assertIn("não confirmou", self.tela()["aviso"]["texto"])

    def test_sem_bluetooth_nao_abre(self):
        self.chegou(("status", "desconectado", "Bastão desconectado"))
        with self.assertRaises(Recado):
            self.pedir("app.apagar_guardadas")
        self.assertIsNone(self.janela())


if __name__ == "__main__":
    unittest.main()
