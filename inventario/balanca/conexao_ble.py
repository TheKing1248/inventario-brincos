"""Conexão Bluetooth LE com a balança S3, numa thread própria e separada da do bastão: os dois ficam ligados juntos.

Só escuta: assina o que a balança avisa e nunca escreve um comando nela. Reconecta sozinha até desligar(). Eventos:

    ("balancas", [(endereco, nome, rssi, provavel), ...], erro)
    ("balanca_ble", estado, mensagem)       estado: procurando|conectado|desconectado|erro
    ("dados_balanca", canal, bytes)         o que chegou, para interface/balanca.py entender
    ("sobre_balanca", {"bateria": 83, "sinal": "bom"})     só o que ela informa e o que o computador mede
    ("registro_balanca", texto)             serviços e acontecimentos
"""

import asyncio
import logging
import threading

from bleak import BleakClient, BleakScanner

from inventario import sinal

log = logging.getLogger("inventario.balanca")

BUSCA_S = 8
PERTO_DBM = -70                 # a balança pode não dizer o nome: sem nome, só aparece o que está bem perto
TENTAR_DE_NOVO_S = 2.0
BATERIA = "2a19"                # o nível de bateria, no número padrão do Bluetooth
INTERVALO_BATERIA_S = 60
NOMES = ("s3", "scale", "weigh", "balan", "tru-test", "trutest", "datamars")
_BASE = "-0000-1000-8000-00805f9b34fb"
_PROPRIEDADES = (("read", "lê"), ("write", "escreve"), ("write-without-response", "escreve sem resposta"),
                 ("notify", "avisa"), ("indicate", "indica"))


def parece_balanca(nome):
    return any(n in (nome or "").lower() for n in NOMES)


def curto(uuid):
    """"2a19" para os números padrão do Bluetooth e o número inteiro para os da fábrica, como no app."""
    uuid = str(uuid).lower()
    return uuid[4:8] if uuid.startswith("0000") and uuid.endswith(_BASE) else uuid


class BalancaBLE:
    def __init__(self, fila):
        self.fila = fila
        self._loop = None
        self._tarefa = None         # só mexida na thread do Bluetooth

    # ---------- chamadas da interface: só agendam e voltam na hora ----------
    def procurar(self):
        self._agendar(self._procurar())

    def ligar(self, endereco):
        self._agendar(self._trocar(endereco))

    def desligar(self):
        if self._loop:
            self._agendar(self._trocar(None))

    def encerrar(self):
        if self._loop:
            loop, self._loop = self._loop, None
            asyncio.run_coroutine_threadsafe(self._trocar(None), loop).add_done_callback(
                lambda _: loop.call_soon_threadsafe(loop.stop))

    def _agendar(self, tarefa):
        if self._loop is None:              # quem não tem balança por Bluetooth não gasta nem a thread
            self._loop = asyncio.new_event_loop()
            threading.Thread(target=self._loop.run_forever, name="balanca-ble", daemon=True).start()
        asyncio.run_coroutine_threadsafe(tarefa, self._loop)

    # ---------- dentro da thread do Bluetooth ----------
    async def _trocar(self, endereco):
        anterior, self._tarefa = self._tarefa, None
        if anterior:
            anterior.cancel()
            await asyncio.gather(anterior, return_exceptions=True)
            self.fila.put(("balanca_ble", "desconectado", "Balança desligada"))
        if endereco:
            self._tarefa = asyncio.ensure_future(self._manter(endereco))

    async def _procurar(self):
        try:
            achados = await BleakScanner.discover(timeout=BUSCA_S, return_adv=True)
        except Exception as e:
            log.exception("Falha na busca da balança")
            self.fila.put(("balancas", [], f"Bluetooth indisponível: {e}"))
            return
        lista = [(endereco, nome, adv.rssi, parece_balanca(nome)) for endereco, (disp, adv) in achados.items()
                 if (nome := disp.name or adv.local_name or (adv.rssi >= PERTO_DBM and f"Sem nome, bem perto {endereco[-5:]}"))]
        self.fila.put(("balancas", sorted(lista, key=lambda d: (not d[3], -d[2])), ""))

    async def _manter(self, endereco):
        avisado = None
        while True:
            if avisado != "procurando":
                self.fila.put(("balanca_ble", "procurando", "Procurando a balança…"))
                avisado = "procurando"
            try:
                disp = await BleakScanner.find_device_by_address(endereco, timeout=10)
                if disp is not None:
                    avisado = None
                    await self._escutar(disp)
                    self.fila.put(("registro_balanca", "conexão caiu"))
            except Exception as e:
                log.warning("Falha na conexão com a balança: %s", e)
                self.fila.put(("registro_balanca", f"falha: {e}"))
                self.fila.put(("balanca_ble", "erro", "A balança não conectou. Tentando de novo…"))
                avisado = "procurando"      # o erro fica na tela enquanto se tenta de novo
            await asyncio.sleep(TENTAR_DE_NOVO_S)

    async def _escutar(self, disp):
        caiu = asyncio.Event()
        async with BleakClient(disp, timeout=20, disconnected_callback=lambda _c: caiu.set()) as cli:
            canais, bateria = [], None
            for s in cli.services:
                self.fila.put(("registro_balanca", f"serviço {curto(s.uuid)}"))
                for c in s.characteristics:
                    sabe = ", ".join(nome for p, nome in _PROPRIEDADES if p in c.properties)
                    self.fila.put(("registro_balanca", f"  {curto(c.uuid)} {sabe}"))
                    if curto(c.uuid) == BATERIA:        # não é peso: não pode entrar na conta de quem procura o formato
                        bateria = c if "read" in c.properties else None
                    elif "notify" in c.properties or "indicate" in c.properties:
                        canais.append(c)
            escutando = 0
            for c in canais:
                try:
                    await cli.start_notify(c, lambda _c, dados, canal=curto(c.uuid): self.fila.put(
                        ("dados_balanca", canal, bytes(dados))))
                    escutando += 1
                    self.fila.put(("registro_balanca", f"{curto(c.uuid)} escutando"))
                except Exception as e:
                    self.fila.put(("registro_balanca", f"{curto(c.uuid)} não deixou escutar: {e}"))
            if not escutando:
                raise RuntimeError("este aparelho não manda peso por aqui")
            self.fila.put(("balanca_ble", "conectado", f"Balança no Bluetooth: {disp.name or 'S3'}"))
            tarefas = [asyncio.ensure_future(sinal.acompanhar(cli, lambda s: self.fila.put(("sobre_balanca", {"sinal": s}))))]
            if bateria:
                tarefas.append(asyncio.ensure_future(self._acompanhar_bateria(cli, bateria)))
            try:
                await caiu.wait()
            finally:
                for t in tarefas:
                    t.cancel()

    async def _acompanhar_bateria(self, cli, caract):
        """Só lê. Uma falha encerra esta leitura, não a conexão."""
        try:
            while True:
                valor = bytes(await cli.read_gatt_char(caract))
                if valor and 1 <= valor[0] <= 100:       # a S3 manda 0 quando não informa: ligada, não está em 0%
                    self.fila.put(("sobre_balanca", {"bateria": valor[0]}))
                await asyncio.sleep(INTERVALO_BATERIA_S)
        except Exception as e:
            self.fila.put(("registro_balanca", f"bateria: {e}"))
