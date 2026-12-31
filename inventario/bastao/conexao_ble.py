"""Conexão Bluetooth LE com o bastão, numa thread própria.

Reconecta sozinho se o bastão desligar ou sair de alcance e entrega os eventos numa fila
para a interface:

    ("dispositivos", [(endereco, nome, rssi, provavel_bastao), ...])
    ("status", estado, mensagem)     estado: procurando|conectando|conectado|desconectado|erro
    ("bruto", texto)
    ("tag", tag15, tipo_chip, texto_bruto)
    ("recusada", texto_bruto, motivo)
    ("aparelho", {"versao": "4.55", "hora": True, "bateria": 100})     só o que o bastão respondeu
    ("aparelho", {"sinal": "forte"})          medido pelo computador; ver inventario/sinal.py
    ("guardadas", situacao, quantas)     resposta a contar_guardadas e apagar_guardadas:
        contadas         há `quantas` leituras na memória do bastão
        mudou            nada foi apagado: agora há `quantas`, e não o número que o usuário confirmou
        apagadas         o pedido foi aceito e restam `quantas`
        sem_resposta     não deu para contar; nada foi apagado
        sem_confirmacao  o pedido de apagar saiu, mas não se sabe o resultado

Ao conectar, acerta a hora do bastão pela do computador e pergunta a bateria. Isso só é feito com o
aparelho conhecido (RFID_UART), e para no primeiro pedido sem resposta: a leitura não depende disso.
"""

import asyncio
import logging
import threading
from datetime import datetime

from bleak import BleakClient, BleakScanner

from inventario import sinal
from inventario.bastao.protocolo import (
    APAGAR_GUARDADAS, CONTAR_GUARDADAS, NOME_CONHECIDO, PEDIR_BATERIA, PEDIR_VERSAO, UUID_DADOS, MontadorDeLinhas,
    dados_da_resposta, eventos_da_linha, montar_pedido, parece_bastao, pedido_da_hora)

log = logging.getLogger("inventario.bastao")

ESPERA_RESPOSTA_S = 2.0             # o bastão responde em cerca de 0,1 s
ESPERA_APAGAR_S = 10.0              # não se sabe quanto o bastão demora para apagar
INTERVALO_BATERIA_S = 300


class _Canal:
    """Por onde os pedidos saem numa conexão. Fica mudo depois do primeiro pedido sem resposta."""

    def __init__(self, cli, caract):
        self.cli, self.caract, self.mudo = cli, caract, False


class LeitorBLE:
    def __init__(self, fila):
        self.fila = fila
        self.loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self.loop.run_forever, daemon=True)
        self._thread.start()
        self._tarefa = None
        self.endereco = None
        self._montador = MontadorDeLinhas()
        self._flush = None
        self._resposta = None           # pedido à espera da resposta do bastão (Future)
        self._vez = asyncio.Lock()      # um pedido por vez: a resposta não diz a qual pertence
        self._canal = None              # só existe com o bastão conhecido conectado e respondendo

    # ---------- chamadas feitas pela interface (thread principal) ----------
    def procurar(self, segundos=8):
        asyncio.run_coroutine_threadsafe(self._procurar(segundos), self.loop)

    # Os métodos públicos só agendam o trabalho na thread do Bluetooth e voltam na hora:
    # a interface nunca fica esperando. Toda troca de estado (_tarefa, _montador) acontece lá.
    def conectar(self, endereco):
        log.info("Conectar ao bastão %s", endereco)
        self.endereco = endereco
        asyncio.run_coroutine_threadsafe(self._trocar(endereco), self.loop)

    def desconectar(self):
        self.endereco = None
        asyncio.run_coroutine_threadsafe(self._trocar(None), self.loop)

    def contar_guardadas(self):
        asyncio.run_coroutine_threadsafe(self._contar_guardadas(), self.loop)

    def apagar_guardadas(self, confirmadas):
        """Apaga a memória do bastão, se ela ainda tiver exatamente as leituras que o usuário confirmou."""
        asyncio.run_coroutine_threadsafe(self._apagar_guardadas(confirmadas), self.loop)

    def encerrar(self):
        self.endereco = None
        fut = asyncio.run_coroutine_threadsafe(self._trocar(None), self.loop)
        fut.add_done_callback(lambda _: self.loop.call_soon_threadsafe(self.loop.stop))

    # ---------- dentro da thread do Bluetooth ----------
    async def _trocar(self, endereco):
        """Encerra a conexão atual (esperando ela terminar de fato) e, se pedido, abre outra."""
        anterior, self._tarefa = self._tarefa, None
        if anterior and not anterior.done():
            anterior.cancel()
            try:
                await anterior          # assim o "desconectado" da antiga sai antes do "conectado" da nova
            except (asyncio.CancelledError, Exception):
                pass
        self._montador = MontadorDeLinhas()
        if anterior and not endereco:           # o aviso não pode depender de onde a tarefa parou
            self.fila.put(("status", "desconectado", "Desconectado"))
        if endereco:
            self._tarefa = asyncio.ensure_future(self._manter_conexao(endereco))

    async def _procurar(self, segundos):
        self.fila.put(("status", "procurando", "Procurando aparelhos Bluetooth…"))
        log.info("Busca BLE iniciada (%s s)", segundos)
        try:
            achados = await BleakScanner.discover(timeout=segundos, return_adv=True)
        except Exception as e:
            log.exception("Falha na busca BLE")
            self.fila.put(("status", "erro", f"Bluetooth indisponível: {e}"))
            return
        lista = []
        for end, (disp, adv) in achados.items():
            nome = disp.name or adv.local_name
            log.debug("Aparelho: %s nome=%r rssi=%s serviços=%s bastão?=%s", end, nome, adv.rssi,
                      adv.service_uuids, parece_bastao(nome, adv.service_uuids))
            if not nome:
                continue
            lista.append((end, nome, adv.rssi, parece_bastao(nome, adv.service_uuids)))
        lista.sort(key=lambda x: (not x[3], -x[2]))
        log.info("Busca BLE terminada: %d aparelho(s), %d com nome, %d parecem bastão",
                 len(achados), len(lista), sum(1 for d in lista if d[3]))
        self.fila.put(("dispositivos", lista))

    async def _manter_conexao(self, endereco):
        falha = None
        while self.endereco == endereco:
            caiu = asyncio.Event()
            try:
                self.fila.put(("status", "procurando", "Procurando o bastão… (ligue-o e aproxime do computador)"))
                log.debug("Procurando %s…", endereco)
                disp = await BleakScanner.find_device_by_address(endereco, timeout=10)
                if disp is None:
                    log.debug("%s não encontrado nesta tentativa", endereco)
                    await asyncio.sleep(1)
                    continue
                self.fila.put(("status", "conectando", f"Conectando a {disp.name or endereco}…"))
                async with BleakClient(disp, timeout=20,
                                       disconnected_callback=lambda _c: caiu.set()) as cli:
                    log.info("Conectado a %s (%s)", disp.name, endereco)
                    for s in cli.services:
                        log.debug("Serviço %s (%s)", s.uuid, s.description)
                        for c in s.characteristics:
                            log.debug("   característica %s %s", c.uuid, c.properties)
                    caracts = self._caracteristicas_de_dados(cli)
                    log.info("Recebendo dados por: %s", [c.uuid for c in caracts])
                    if not caracts:
                        self.fila.put(("status", "erro", "Este aparelho não envia dados de leitura."))
                        await asyncio.sleep(5)
                        continue
                    for c in caracts:
                        await cli.start_notify(c, self._recebeu)
                    self.fila.put(("status", "conectado", f"Conectado: {disp.name or endereco}"))
                    conversa = asyncio.ensure_future(self._conversar(cli, disp.name, caracts[0]))
                    medida = asyncio.ensure_future(sinal.acompanhar(cli, lambda s: self.fila.put(("aparelho", {"sinal": s}))))
                    try:
                        await caiu.wait()
                    finally:
                        conversa.cancel()
                        medida.cancel()
                        self._canal = None
                log.warning("Bastão desconectou; vou tentar reconectar")
                self.fila.put(("status", "desconectado", "Bastão desconectado. Reconectando…"))
            except asyncio.CancelledError:
                log.info("Conexão encerrada pelo usuário")
                return
            except Exception as e:
                # com o Bluetooth desligado, isto se repete a cada tentativa: o rastro completo só na primeira
                log.warning("Falha na conexão BLE: %s", e, exc_info=str(e) != falha)
                falha = str(e)
                self.fila.put(("status", "erro", f"Falha na conexão: {e}. Tentando de novo…"))
            await asyncio.sleep(2)

    async def _conversar(self, cli, nome, caract):
        """Acerta a hora e acompanha a bateria. Qualquer falha encerra só a conversa, não a conexão."""
        if (nome or "").strip() != NOME_CONHECIDO or caract.uuid.lower() != UUID_DADOS:
            return
        canal = _Canal(cli, caract)
        try:
            versao = await self._pedir(canal, montar_pedido(PEDIR_VERSAO), 3)
            self._canal = canal
            self.fila.put(("aparelho", {"versao": f"{versao[1]}.{versao[2]:02d}"}))
            hora = await self._pedir(canal, pedido_da_hora(datetime.now()), 1)
            log.info("Hora do bastão %s", "acertada" if hora[0] == 0 else f"recusada (código {hora[0]})")
            self.fila.put(("aparelho", {"hora": hora[0] == 0}))
            while True:
                bateria = await self._pedir(canal, montar_pedido(PEDIR_BATERIA), 2)
                self.fila.put(("aparelho", {"bateria": min(bateria[1], 100)}))
                await asyncio.sleep(INTERVALO_BATERIA_S)
        except asyncio.TimeoutError:
            log.warning("O bastão não respondeu a um pedido; não peço mais nada nesta conexão")
        except Exception:
            log.exception("Falha ao conversar com o bastão; as leituras continuam")

    async def _quantas_guardadas(self, canal):
        dados = await self._pedir(canal, montar_pedido(CONTAR_GUARDADAS), 5)
        return int.from_bytes(dados[1:], "big")

    async def _contar_guardadas(self):
        try:
            self.fila.put(("guardadas", "contadas", await self._quantas_guardadas(self._canal)))
        except Exception as e:
            log.warning("Não deu para contar as leituras guardadas no bastão: %r", e)
            self.fila.put(("guardadas", "sem_resposta", None))

    async def _apagar_guardadas(self, confirmadas):
        canal, enviado = self._canal, False
        try:
            agora = await self._quantas_guardadas(canal)
            if agora != confirmadas or not agora:
                log.info("Nada apagado no bastão: confirmadas %s, guardadas %s", confirmadas, agora)
                self.fila.put(("guardadas", "mudou", agora))
                return
            log.warning("Apagando as %d leituras guardadas no bastão, a pedido do usuário", agora)
            enviado = True              # daqui em diante, qualquer falha deixa o resultado em dúvida
            await self._pedir(canal, montar_pedido(APAGAR_GUARDADAS), None, ESPERA_APAGAR_S)
            restam = await self._quantas_guardadas(canal)
            log.warning("Memória do bastão depois de apagar: %d leitura(s)", restam)
            self.fila.put(("guardadas", "apagadas", restam))
        except Exception as e:
            log.warning("Falha ao apagar as leituras do bastão (pedido enviado: %s): %r", enviado, e)
            self.fila.put(("guardadas", "sem_confirmacao" if enviado else "sem_resposta", None))

    async def _pedir(self, canal, pedido, tamanho, espera=None):
        """Envia um pedido e devolve os dados da resposta (tamanho=None aceita qualquer um).

        Depois de um pedido sem resposta não se pode pedir de novo na mesma conexão: a resposta
        atrasada seria tomada pela do pedido seguinte."""
        async with self._vez:
            if canal is None or canal.mudo:
                raise asyncio.TimeoutError("o bastão não está respondendo a pedidos")
            self._resposta = self.loop.create_future()
            try:
                log.debug("Pedido ao bastão: %s", pedido.hex(" "))
                await canal.cli.write_gatt_char(canal.caract, pedido,
                                                response="write-without-response" not in canal.caract.properties)
                dados = await asyncio.wait_for(self._resposta, espera or ESPERA_RESPOSTA_S)
            except asyncio.TimeoutError:
                canal.mudo = True
                raise
            finally:
                self._resposta = None
        if tamanho is not None and len(dados) != tamanho:
            raise ValueError(f"resposta inesperada: {dados.hex(' ')}")
        return dados

    @staticmethod
    def _caracteristicas_de_dados(cli):
        for s in cli.services:
            for c in s.characteristics:
                if c.uuid.lower() == UUID_DADOS:
                    return [c]
        return [c for s in cli.services for c in s.characteristics
                if "notify" in c.properties or "indicate" in c.properties]

    def _recebeu(self, caract, dados: bytearray):
        log.debug("Bytes recebidos de %s: hex=%s texto=%r", getattr(caract, "uuid", caract),
                  bytes(dados).hex(" "), bytes(dados))
        resposta = dados_da_resposta(dados)
        if resposta is not None:                # não é leitura: não pode entrar no meio de uma linha
            if self._resposta and not self._resposta.done():
                self._resposta.set_result(resposta)
            return
        self._entregar(self._montador.receber(dados))
        # linha sem terminador: processa depois de uma pausa
        if self._flush:
            self._flush.cancel()
        if self._montador.resto:
            self._flush = self.loop.call_later(0.5, lambda: self._entregar(self._montador.descarregar()))

    def _entregar(self, linhas):
        for linha in linhas:
            for evento in eventos_da_linha(linha):
                self.fila.put(evento)
