"""A troca por Bluetooth com um celular simulado: o mesmo protocolo, sem rádio."""

import asyncio
import gzip
import json
import queue
import random
import time
import unittest
from types import SimpleNamespace
from unittest import mock

import testes  # noqa: F401  (pasta de dados temporária)
from inventario import celular_bluetooth as B
from inventario.armazenamento import celular
from inventario.bastao.protocolo import calcular_codigo
from testes.test_interface import ComPrograma


def arquivo(texto, sha="a" * 64):
    return json.dumps({"formato": "x", "versao": 3, "sha256": sha, "conteudo": texto}).encode()


class Celular:
    """Faz o papel do aplicativo. `defeito` diz o que dá errado."""

    def __init__(self, codigo="4821", defeito="", mtu=185):
        self.codigo, self.defeito, self.mtu_size = codigo, defeito, mtu
        self.envio = arquivo("ã" + random.Random(1).randbytes(3000).hex(), "c" * 64)
        self.confirmado = self.recusado = None
        self.rebanho, self.avisos = None, {}
        self.services = SimpleNamespace(get_characteristic=lambda _uuid: SimpleNamespace(max_write_without_response_size=mtu - 3))

    # ---- busca ----
    def buscador(self, detection_callback, service_uuids):
        celular = self

        class Busca:
            async def __aenter__(self):
                if celular.defeito != "sumido":
                    detection_callback(celular, SimpleNamespace(service_data={B.SERVICO: celular.codigo.encode()}))

            async def __aexit__(self, *_):
                pass
        return Busca()

    # ---- conexão ----
    def cliente(self, aparelho, timeout, disconnected_callback):
        self.caiu = disconnected_callback
        return self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        self.caiu(self)

    async def start_notify(self, caract, funcao):
        self.avisos[caract] = funcao

    def dizer(self, op, **campos):
        self.avisos[B.CONTROLE](None, bytearray(json.dumps({"op": op, **campos}).encode()))

    async def write_gatt_char(self, caract, dados, response):
        assert response and len(dados) <= self.mtu_size - 3
        await asyncio.sleep(0)
        if caract == B.DADOS:
            if self.defeito == "queda_na_escrita":
                self.caiu(self)
                raise OSError("desconectado")
            self.recepcao.receber(dados)
            if self.recepcao.completa:
                self.rebanho = B.abrir(bytes(self.recepcao.dados))
                if self.defeito == "rebanho_recusado":
                    return self.dizer("recusado", motivo="Corrompido")
                self.dizer("recebido", sha256="0" * 64 if self.defeito == "outro_selo" else B.selo(self.rebanho))
            return None
        m = json.loads(dados)
        if m["op"] == "ola":
            assert (m["codigo"], m["versao"]) == (self.codigo, celular.VERSAO)
            motivo = {"negado": "Não permitido", "ocupado": "O celular já está ligado a outro computador."}.get(self.defeito)
            self.dizer("recusado", motivo=motivo) if motivo else self.dizer("permitido")
        elif m["op"] == "trazer":
            self.mandar()
        elif m["op"] == "recebido":
            self.confirmado = m["sha256"]
        elif m["op"] == "recusado":
            self.recusado = m["motivo"]
        elif m["op"] == "inicio":
            self.recepcao = B.Recepcao(m["bytes"])
        return None

    def mandar(self):
        dados = gzip.compress(self.envio)
        pedacos = list(B.dividir(dados, self.mtu_size - 3))
        if self.defeito == "pedaco_perdido":
            del pedacos[0]
        elif self.defeito == "byte_trocado":
            p = bytearray(pedacos[0])
            p[-1] ^= 1
            pedacos[0] = bytes(p)
        self.dizer("inicio", bytes=B.LIMITE + 1 if self.defeito == "grande_demais" else len(dados))
        for p in pedacos:
            self.avisos[B.DADOS](None, bytearray(p))
            if self.defeito == "queda":
                return self.caiu(self)
        return None


class TestTroca(unittest.TestCase):
    def setUp(self):
        for nome, valor in (("REUNIR_S", 0), ("NEGOCIAR_S", 0.05), ("BUSCA_S", 0.05), ("SILENCIO_S", 0.3), ("PERMISSAO_S", 0.3), ("GRAVACAO_S", 0.3)):
            p = mock.patch.object(B, nome, valor)
            p.start()
            self.addCleanup(p.stop)
        self.fila = queue.Queue()

    def trocar(self, celular, resposta=arquivo("rebanho " * 3000, "b" * 64)):
        """Faz o papel do programa. Devolve (eventos, o que chegou)."""
        troca = B.TrocaBluetooth(self.fila, celular.cliente, celular.buscador)
        self.addCleanup(troca.encerrar)
        troca.procurar()
        eventos, chegou = [], None
        while not eventos or eventos[-1] not in ("pronto", "erro"):
            _c, tipo, valor = self.fila.get(timeout=5)
            eventos.append(tipo)
            if tipo == "achados":
                self.assertEqual(valor, [celular.codigo])
                troca.sincronizar(valor[0])
            elif tipo == "chegou":
                chegou = valor
                self.assertIsNone(celular.confirmado)       # nada é confirmado antes de gravar aqui
                troca.recusar(resposta) if isinstance(resposta, str) else troca.importado(resposta)
        self.mensagem = valor
        return eventos, chegou

    def test_ida_e_volta(self):
        for mtu in (185, 247, 517):
            with self.subTest(mtu=mtu):
                c, volta = Celular(mtu=mtu), arquivo("rebanho", "b" * 64)
                eventos, chegou = self.trocar(c, volta)
                self.assertEqual(eventos, ["achados", "permitir", "trazendo", "chegou", "levando", "pronto"])
                self.assertEqual((chegou, c.rebanho, c.confirmado), (c.envio, volta, "c" * 64))
                self.assertTrue(self.fila.empty())          # desconectar no fim não vira erro

    def test_defeito_no_caminho_nao_entrega_nada(self):
        for defeito, frase in (("sumido", "Nenhum celular"), ("negado", "Não permitido"), ("queda", "caiu"), ("ocupado", "outro computador"),
                               ("pedaco_perdido", "corrompidos"), ("byte_trocado", "corrompidos"),
                               ("grande_demais", "corrompidos")):
            with self.subTest(defeito):
                c = Celular(defeito=defeito)
                eventos, chegou = self.trocar(c)
                self.assertEqual((eventos[-1], chegou, c.confirmado, c.rebanho), ("erro", None, None, None))
                self.assertIn(frase, self.mensagem)

    def test_recusado_aqui_nao_e_confirmado_nem_leva_o_rebanho(self):
        c = Celular()
        self.assertEqual(self.trocar(c, "Corrompido")[0][-1], "erro")
        self.assertEqual((self.mensagem, c.confirmado, c.rebanho), ("Corrompido", None, None))
        self.assertEqual(c.recusado, "Corrompido")

    def test_motivo_comprido_e_cortado(self):
        for motivo in ("á" * 500, '"' * 500):
            texto = B.mensagem("recusado", motivo=motivo)
            self.assertLessEqual(len(texto), B.CONTROLE_MAXIMO)
            self.assertTrue(json.loads(texto)["motivo"])

    def test_celular_que_nao_guardou_o_rebanho_nao_fica_verde(self):
        for defeito in ("rebanho_recusado", "outro_selo"):
            with self.subTest(defeito):
                self.assertEqual(self.trocar(Celular(defeito=defeito))[0][-1], "erro")

    def test_conexao_em_que_a_mensagem_nao_cabe(self):
        self.assertEqual(self.trocar(Celular(mtu=23))[0], ["achados", "erro"])
        self.assertEqual(self.mensagem, B.PEQUENO)

    def test_queda_durante_a_escrita_diz_que_caiu(self):
        self.assertEqual(self.trocar(Celular(defeito="queda_na_escrita"))[0][-1], "erro")
        self.assertEqual(self.mensagem, B.CAIU)

    def test_gzip_que_incha_e_recusado(self):
        with mock.patch.object(B, "LIMITE", 1000), self.assertRaises(B.ErroTroca):
            B.abrir(gzip.compress(b"0" * 5000))


class TestTelaBluetooth(ComPrograma):
    """A tela Celular com a troca de verdade e o celular simulado: do botão à cor da resposta."""
    TAG = "901025000000001"

    def setUp(self):
        super().setUp()
        for nome in ("REUNIR_S", "NEGOCIAR_S"):
            mock.patch.object(B, nome, 0).start()
        self.celular = Celular()
        mock.patch("inventario.interface.paginas.celular.TrocaBluetooth",
                   lambda fila: B.TrocaBluetooth(fila, self.celular.cliente, self.celular.buscador)).start()
        self.addCleanup(self.app.paginas["celular"].encerrar)
        texto = f"UFDXB    {self.TAG[:3]} {self.TAG[3:]}*"
        leitura = {"tag": self.TAG, "linha_do_bastao": texto + calcular_codigo(texto), "lido_em": "2026-12-20 08:00:00",
                   "tipo_chip": "FDXB"}
        self.celular.envio = json.dumps(celular.embalar(celular.FORMATO_VOLTA, {
            "sessoes": [{"modo": "entrada", "nome": "Curral", "inicio": "2026-12-20 07:50:00", "fim": "2026-12-20 09:00:00",
                         "leituras": [leitura]}], "cadastros": [], "contagens": []})).encode()
        self.pedir("app.abrir", pagina="celular")

    def ate(self, condicao):
        for _ in range(500):
            self.app.processar_fila()
            if condicao(self.pagina()):
                return self.pagina()
            time.sleep(0.01)
        self.fail(f"não chegou: {self.pagina()}")

    def sincronizar(self):
        self.pedir("pagina.sincronizar")
        d = self.ate(lambda d: d["codigos"])
        self.assertEqual((d["codigos"], d["resposta"]["numero"], d["resposta"]["cor"]), (["4821"], "4821", "novo"))
        self.pedir("pagina.escolher", codigo="4821")
        return self.ate(lambda d: not d["trocando"])

    def test_sincronizar(self):
        d = self.sincronizar()
        self.assertEqual((d["resposta"]["cor"], d["resposta"]["titulo"], d["leituras"]), ("ok", "1 brinco", True))
        self.assertEqual(self.db.brinco(self.TAG)["status"], "ativo")
        levado = json.loads(json.loads(self.celular.rebanho)["conteudo"])
        self.assertEqual([b["tag"] for b in levado["brincos"]], [self.TAG])         # já com o que acabou de chegar
        self.assertEqual(self.celular.confirmado, json.loads(self.celular.envio)["sha256"])

    def test_conteudo_alterado_nao_entra(self):
        self.celular.envio = self.celular.envio.replace(b"Curral", b"Currbl")
        d = self.sincronizar()
        self.assertEqual((d["resposta"]["cor"], d["resposta"]["titulo"]), ("erro", "Corrompido"))
        self.assertIsNone(self.db.brinco(self.TAG))
        self.assertIsNone(self.celular.confirmado)

    def test_so_a_primeira_metade(self):
        """O celular não guardou o rebanho: amarelo, e sincronizar de novo não duplica."""
        self.celular.defeito = "rebanho_recusado"
        d = self.sincronizar()
        self.assertEqual((d["resposta"]["cor"], d["resposta"]["titulo"]), ("repetido", "1 brinco"))
        self.celular.defeito = ""
        self.assertEqual(self.sincronizar()["resposta"]["cor"], "ok")
        self.assertEqual(len(self.db.listar_sessoes()), 1)

    def test_diferenca_na_sincronizacao(self):
        """A troca termina sem esperar a escolha; o escolhido vai na sincronização seguinte."""
        self.db.salvar_brinco(self.TAG, status="vendido")
        d = self.sincronizar()
        self.assertEqual((d["resposta"]["cor"], d["diferencas"]), ("repetido", 1))
        ida = json.loads(json.loads(self.celular.rebanho)["conteudo"])
        self.assertEqual((ida["divergencias"], ida["brincos"][0]["status"]), (1, "vendido"))
        self.pedir("app.abrir", pagina="diferencas")
        self.pedir("pagina.manter", id=self.pagina()["pergunta"]["id"], lado="celular")
        self.sincronizar()
        ida = json.loads(json.loads(self.celular.rebanho)["conteudo"])
        self.assertEqual((ida["divergencias"], ida["brincos"][0]["status"]), (0, "ativo"))

    def test_cancelar(self):
        self.pedir("pagina.sincronizar")
        self.ate(lambda d: d["codigos"])
        with self.assertRaisesRegex(ValueError, "cancele"):
            self.pedir("app.trazer_do_celular", caminho="x")
        self.pedir("app.abrir", pagina="brincos")
        self.pedir("app.abrir", pagina="celular")
        self.assertTrue(self.pagina()["trocando"])          # olhar outra tela não interrompe
        self.pedir("pagina.cancelar")
        self.app.processar_fila()
        d = self.pagina()
        self.assertEqual((d["trocando"], d["codigos"], d["resposta"]["cor"]), (False, [], "espera"))


if __name__ == "__main__":
    unittest.main()
