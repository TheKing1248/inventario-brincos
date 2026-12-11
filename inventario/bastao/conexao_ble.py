"""Conexão Bluetooth LE com o bastão, numa thread própria.

Reconecta sozinho se o bastão desligar ou sair de alcance e entrega os eventos numa fila
para a interface:

    ("dispositivos", [(endereco, nome, rssi, provavel_bastao), ...])
    ("status", estado, mensagem)     estado: procurando|conectando|conectado|desconectado|erro
    ("bruto", texto)
    ("tag", tag15, tipo_chip, texto_bruto)
"""

import asyncio
import logging
import re
import threading

from bleak import BleakClient, BleakScanner

from inventario.bastao.protocolo import UUID_DADOS, extrair_tag, extrair_tipo, parece_bastao

log = logging.getLogger("inventario.bastao")


class LeitorBLE:
    def __init__(self, fila):
        self.fila = fila
        self.loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self.loop.run_forever, daemon=True)
        self._thread.start()
        self._tarefa = None
        self.endereco = None
        self._buffer = ""
        self._flush = None

    # ---------- chamadas feitas pela interface (thread principal) ----------
    def procurar(self, segundos=8):
        asyncio.run_coroutine_threadsafe(self._procurar(segundos), self.loop)

    # Os métodos públicos só agendam o trabalho na thread do Bluetooth e voltam na hora:
    # a interface nunca fica esperando. Toda troca de estado (_tarefa, _buffer) acontece lá.
    def conectar(self, endereco):
        log.info("Conectar ao bastão %s", endereco)
        self.endereco = endereco
        asyncio.run_coroutine_threadsafe(self._trocar(endereco), self.loop)

    def desconectar(self):
        self.endereco = None
        asyncio.run_coroutine_threadsafe(self._trocar(None), self.loop)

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
        self._buffer = ""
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
                    await caiu.wait()
                log.warning("Bastão desconectou; vou tentar reconectar")
                self.fila.put(("status", "desconectado", "Bastão desconectado. Reconectando…"))
            except asyncio.CancelledError:
                log.info("Conexão encerrada pelo usuário")
                self.fila.put(("status", "desconectado", "Desconectado"))
                return
            except Exception as e:
                log.exception("Falha na conexão BLE")
                self.fila.put(("status", "erro", f"Falha na conexão: {e}. Tentando de novo…"))
            await asyncio.sleep(2)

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
        self._buffer += bytes(dados).decode("latin-1", errors="replace")
        partes = re.split(r"[\r\n]+", self._buffer)
        self._buffer = partes.pop()
        for linha in partes:
            self._processar(linha)
        # linha sem terminador: processa depois de uma pausa
        if self._flush:
            self._flush.cancel()
        if self._buffer:
            self._flush = self.loop.call_later(0.5, self._descarregar)

    def _descarregar(self):
        log.debug("Linha sem terminador, processando após pausa: %r", self._buffer)
        linha, self._buffer = self._buffer, ""
        self._processar(linha)

    def _processar(self, linha):
        texto = linha.strip()
        if not texto:
            return
        self.fila.put(("bruto", texto))
        tag = extrair_tag(texto)
        if tag:
            log.debug("Linha %r -> brinco %s, chip %s", texto, tag, extrair_tipo(texto) or "?")
            self.fila.put(("tag", tag, extrair_tipo(texto), texto))
        else:
            log.warning("Linha recebida sem número de brinco reconhecível: %r", texto)
