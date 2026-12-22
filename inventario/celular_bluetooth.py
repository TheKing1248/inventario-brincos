"""Troca de dados com o aplicativo Android direto por Bluetooth LE, sem mandar arquivo à mão.

O celular anuncia e o computador conecta. O que passa é o mesmo arquivo da troca manual, com o mesmo
SHA-256, comprimido em gzip (ver armazenamento/celular.py). Aqui só se transporta: quem confere e grava é
o programa. O protocolo está em docs/INTEGRACAO_COM_O_CELULAR.md; mudou aqui, mude no aplicativo também.

Roda numa thread própria e entrega os eventos na fila do programa:

    ("celular", "achados", [codigo, ...])    celulares com a tela de conexão aberta
    ("celular", "permitir", codigo)          conectou; falta tocar em Permitir no celular
    ("celular", "trazendo", None)
    ("celular", "chegou", bytes)             o programa importa e responde com importado() ou recusar()
    ("celular", "levando", None)
    ("celular", "pronto", None)              os dois lados conferiram e gravaram
    ("celular", "erro", mensagem)
"""

import asyncio
import contextlib
import gzip
import json
import logging
import threading
import zlib

from bleak import BleakClient, BleakScanner

from inventario.armazenamento import celular

log = logging.getLogger("inventario.celular")

SERVICO = "7b1e0001-5c3a-4f0e-9d52-6a1f0c8e2b10"
CONTROLE = "7b1e0002-5c3a-4f0e-9d52-6a1f0c8e2b10"
DADOS = "7b1e0003-5c3a-4f0e-9d52-6a1f0c8e2b10"
PROTOCOLO = 1

LIMITE = 20 * 1024 * 1024       # bytes, comprimido ou aberto
PEDACO_MAXIMO = 512             # o maior valor que uma característica aceita
CABECALHO = 4                   # a posição do pedaço, em bytes
CONTROLE_MAXIMO = 180           # bytes de uma mensagem de controle
BUSCA_S, REUNIR_S, NEGOCIAR_S = 30, 1.5, 2
PERMISSAO_S, GRAVACAO_S, SILENCIO_S = 120, 60, 20       # SILENCIO_S: sem chegar nada, com dados em andamento

SEM_CELULAR = "Nenhum celular encontrado. No aplicativo, toque em ••• e em Sincronizar por Bluetooth, e deixe os dois perto."
CAIU = "A conexão com o celular caiu. Tente de novo."
CORROMPIDO = "Os dados chegaram corrompidos ou incompletos. Tente de novo."
PEQUENO = "O Bluetooth deste computador não serve para a troca. Use o arquivo."
SEM_RESPOSTA = "O celular não respondeu. Tente de novo."


class ErroTroca(Exception):
    """A troca parou; a mensagem é para o usuário."""


# ======================= pedaços e compressão =======================
class Recepcao:
    """Junta os pedaços na ordem. Falta, repetição ou sobra: os dados não servem."""

    def __init__(self, total):
        if type(total) is not int or not 0 < total <= LIMITE:
            raise ErroTroca(CORROMPIDO)
        self.total = total
        self.dados = bytearray()

    def receber(self, pedaco):
        posicao, conteudo = int.from_bytes(pedaco[:CABECALHO], "big"), pedaco[CABECALHO:]
        if len(pedaco) <= CABECALHO or posicao != len(self.dados) or posicao + len(conteudo) > self.total:
            raise ErroTroca(CORROMPIDO)
        self.dados += conteudo

    @property
    def completa(self):
        return len(self.dados) == self.total


def dividir(dados, tamanho):
    """Os pedaços, já com a posição na frente; `tamanho` conta tudo."""
    util = tamanho - CABECALHO
    for i in range(0, len(dados), util):
        yield i.to_bytes(CABECALHO, "big") + dados[i:i + util]


def abrir(comprimido):
    """Desfaz o gzip sem deixar um arquivo malfeito encher a memória."""
    d = zlib.decompressobj(wbits=31)
    try:
        dados = d.decompress(comprimido, LIMITE + 1)
    except zlib.error as e:
        raise ErroTroca(CORROMPIDO) from e
    if not d.eof or d.unused_data or len(dados) > LIMITE:
        raise ErroTroca(CORROMPIDO)
    return dados


def selo(arquivo):
    """O SHA-256 escrito no envelope: é por ele que um lado diz ao outro o que gravou."""
    return json.loads(arquivo)["sha256"]


def mensagem(op, **campos):
    """Uma mensagem de controle. O motivo é cortado para caber."""
    while True:
        texto = json.dumps({"op": op, **campos}, ensure_ascii=False).encode("utf-8")
        if len(texto) <= CONTROLE_MAXIMO or not campos.get("motivo"):
            return texto
        campos["motivo"] = campos["motivo"][:-1]


# ======================= a conversa =======================
class TrocaBluetooth:
    def __init__(self, fila, cliente=BleakClient, buscador=BleakScanner):
        self.fila = fila
        self._cliente, self._buscador = cliente, buscador
        self.loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self.loop.run_forever, daemon=True)
        self._thread.start()
        self._tarefa = None
        self._achados = {}              # codigo -> aparelho
        self._resposta = None           # o que o programa decidiu sobre o que chegou

    # ---------- chamadas do programa: só agendam e voltam na hora ----------
    def procurar(self):
        self._agendar(self._procurar)

    def sincronizar(self, codigo):
        self._agendar(self._sincronizar, codigo)

    def importado(self, rebanho):
        """O que chegou foi gravado. `rebanho` é o arquivo (bytes) que vai de volta, já atualizado."""
        self._responder(rebanho)

    def recusar(self, motivo):
        self._responder(ErroTroca(motivo))

    def cancelar(self):
        self._agendar(None)

    def encerrar(self):
        async def parar():
            await self._parar()
            self.loop.stop()
        asyncio.run_coroutine_threadsafe(parar(), self.loop)

    # ---------- dentro da thread do Bluetooth ----------
    def _agendar(self, trabalho, *args):
        async def trocar():
            await self._parar()
            if trabalho:
                self._tarefa = asyncio.ensure_future(self._proteger(trabalho, *args))
        asyncio.run_coroutine_threadsafe(trocar(), self.loop)

    async def _parar(self):
        tarefa, self._tarefa = self._tarefa, None
        if tarefa and not tarefa.done():
            tarefa.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await tarefa

    async def _proteger(self, trabalho, *args):
        try:
            await trabalho(*args)
        except ErroTroca as e:
            log.warning("Troca com o celular parou: %s", e)
            self._avisar("erro", str(e))
        except Exception:
            log.exception("Falha na troca com o celular")
            self._avisar("erro", "O Bluetooth falhou. Confira se está ligado e tente de novo.")

    def _avisar(self, tipo, valor=None):
        self.fila.put(("celular", tipo, valor))

    def _responder(self, resposta):
        def entregar():
            if self._resposta and not self._resposta.done():
                self._resposta.set_result(resposta)
        self.loop.call_soon_threadsafe(entregar)

    async def _procurar(self):
        self._achados = {}
        achou = asyncio.Event()

        def anuncio(aparelho, adv):
            codigo = bytes(adv.service_data.get(SERVICO, b""))
            if len(codigo) == 4 and codigo.isdigit():
                self._achados[codigo.decode()] = aparelho
                achou.set()

        async with self._buscador(detection_callback=anuncio, service_uuids=[SERVICO]):
            try:
                await asyncio.wait_for(achou.wait(), BUSCA_S)
            except asyncio.TimeoutError:
                raise ErroTroca(SEM_CELULAR) from None
            await asyncio.sleep(REUNIR_S)           # pode haver mais de um celular por perto
        self._avisar("achados", sorted(self._achados))

    async def _sincronizar(self, codigo):
        aparelho = self._achados.get(codigo)
        if aparelho is None:
            raise ErroTroca(SEM_CELULAR)
        canal = _Canal()
        try:
            await self._conversar(aparelho, codigo, canal)
        except ErroTroca:
            raise
        except Exception:
            canal.conferir()            # a queda no meio de uma escrita aparece antes como erro do Bluetooth
            raise
        self._avisar("pronto")

    async def _conversar(self, aparelho, codigo, canal):
        async with self._cliente(aparelho, timeout=20, disconnected_callback=lambda _c: canal.falhar(CAIU)) as cli:
            await cli.start_notify(CONTROLE, canal.controle)
            await cli.start_notify(DADOS, canal.dados)

            async def mandar(op, **campos):
                await cli.write_gatt_char(CONTROLE, mensagem(op, **campos), response=True)

            cabe = await _espaco(cli)
            self._avisar("permitir", codigo)
            await mandar("ola", protocolo=PROTOCOLO, versao=celular.VERSAO, codigo=codigo)
            await canal.esperar("permitido", PERMISSAO_S)

            self._avisar("trazendo")
            await mandar("trazer")
            chegou = abrir(await canal.receber_tudo())
            self._resposta = self.loop.create_future()
            self._avisar("chegou", chegou)
            rebanho = await self._resposta
            if isinstance(rebanho, ErroTroca):
                with contextlib.suppress(Exception):    # o motivo que importa é o da recusa
                    await mandar("recusado", motivo=str(rebanho))
                raise rebanho
            await mandar("recebido", sha256=selo(chegou))      # só agora o celular pode marcar como enviado

            self._avisar("levando")
            comprimido = gzip.compress(rebanho)
            await mandar("inicio", bytes=len(comprimido))
            for pedaco in dividir(comprimido, min(cabe, PEDACO_MAXIMO)):
                canal.conferir()
                await cli.write_gatt_char(DADOS, pedaco, response=True)
            if (await canal.esperar("recebido", GRAVACAO_S)).get("sha256") != selo(rebanho):
                raise ErroTroca("O celular não confirmou o rebanho. Tente de novo.")
            canal.encerrar()


async def _espaco(cli):
    """Quantos bytes cabem por vez. O valor começa em 20 e pode levar um instante para subir."""
    caract = cli.services.get_characteristic(DADOS)
    for _ in range(20):
        if caract.max_write_without_response_size >= CONTROLE_MAXIMO:
            return caract.max_write_without_response_size
        await asyncio.sleep(NEGOCIAR_S / 20)
    raise ErroTroca(PEQUENO)


class _Canal:
    """O que o celular manda. Os avisos do Bluetooth chegam aqui, na ordem, e a conversa espera por eles."""

    def __init__(self):
        self._mensagens = asyncio.Queue()
        self._novidade = asyncio.Event()
        self._recepcao = None
        self._erro = None
        self._encerrado = False

    def controle(self, _caract, dados):
        try:
            m = json.loads(bytes(dados))
            if m["op"] == "inicio":             # os dados vêm logo atrás: prepara já
                self._recepcao = Recepcao(m.get("bytes"))
                self._novidade.set()
            elif m["op"] == "recusado":
                self.falhar(str(m.get("motivo") or "O celular recusou a troca.")[:200])     # já vem pronto para a tela
            else:
                self._mensagens.put_nowait(m)
        except ErroTroca as e:
            self.falhar(str(e))
        except (ValueError, KeyError, TypeError):
            self.falhar(CORROMPIDO)

    def dados(self, _caract, pedaco):
        try:
            if self._recepcao is None:
                raise ErroTroca(CORROMPIDO)
            self._recepcao.receber(bytes(pedaco))
            self._novidade.set()
        except ErroTroca as e:
            self.falhar(str(e))

    def falhar(self, motivo):
        if not self._encerrado and self._erro is None:
            self._erro = motivo
            self._mensagens.put_nowait(None)
            self._novidade.set()

    def encerrar(self):
        """Daqui em diante, desconectar é o esperado."""
        self._encerrado = True

    def conferir(self):
        if self._erro:
            raise ErroTroca(self._erro)

    async def esperar(self, op, segundos):
        self.conferir()
        try:
            m = await asyncio.wait_for(self._mensagens.get(), segundos)
        except asyncio.TimeoutError:
            raise ErroTroca(SEM_RESPOSTA) from None
        self.conferir()
        if m["op"] != op:
            raise ErroTroca(CORROMPIDO)
        return m

    async def receber_tudo(self):
        while True:
            self.conferir()
            if self._recepcao and self._recepcao.completa:
                return bytes(self._recepcao.dados)
            self._novidade.clear()
            try:
                await asyncio.wait_for(self._novidade.wait(), SILENCIO_S)
            except asyncio.TimeoutError:
                raise ErroTroca(SEM_RESPOSTA) from None
