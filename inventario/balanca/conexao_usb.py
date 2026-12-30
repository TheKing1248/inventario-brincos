"""Leitura da balança S3 pelo cabo USB, numa thread própria.

Pergunta o peso algumas vezes por segundo e põe os eventos na fila da interface:

    ("balanca", estado, mensagem)       estado: procurando|conectado|desconectado|erro
    ("peso", Peso)

A porta do bastão nunca é tocada: nada pode ser enviado a ele. Uma porta só é tomada como da balança depois que ela
responde um peso.
"""

import logging
import threading
import time

from inventario.balanca.protocolo import PEDIR_PESO, MontadorDePesos

log = logging.getLogger("inventario.balanca")

ENTRE_PEDIDOS_S = 0.3
SEM_RESPOSTA_S = 3.0
PROCURAR_DE_NOVO_S = 2.0


class BalancaUSB:
    def __init__(self, fila, procurar=None, abrir=None):
        if procurar is None or abrir is None:
            from inventario.balanca import portas
            procurar, abrir = procurar or portas.procurar, abrir or portas.Porta
        self.fila, self._procurar, self._abrir = fila, procurar, abrir
        self._parar = threading.Event()
        self._thread = None

    def ligar(self):
        if self._thread is None or not self._thread.is_alive():
            self._parar = threading.Event()
            self._thread = threading.Thread(target=self._laco, args=(self._parar,), name="balanca-usb", daemon=True)
            self._thread.start()

    def desligar(self):
        self._parar.set()
        self._thread = None

    def _laco(self, parar):
        avisado = None
        while not parar.is_set():
            achou = False
            try:
                for caminho in self._procurar():
                    if self._conversar(caminho, parar):
                        achou = True
                        break
                recado = ("procurando", "Procurando a balança no cabo USB…")
            except Exception as e:
                log.exception("Falha na balança pelo cabo USB")
                recado = ("erro", f"Não deu para usar a balança: {e}")
            if parar.is_set():
                break
            if achou:
                avisado = None
            if recado != avisado:
                self.fila.put(("balanca", *recado))
                avisado = recado
            parar.wait(PROCURAR_DE_NOVO_S)
        self.fila.put(("balanca", "desconectado", "Balança desligada"))

    def _conversar(self, caminho, parar):
        """Pergunta o peso até o cabo sair ou a balança calar. Devolve True se era a balança."""
        porta, montador, respondeu = self._abrir(caminho), MontadorDePesos(), False
        ultima = time.monotonic()
        try:
            while not parar.is_set():
                porta.escrever(PEDIR_PESO)
                dados = porta.ler(ENTRE_PEDIDOS_S)
                if dados is None:
                    break
                for peso in montador.receber(dados):
                    if not respondeu:
                        respondeu = True
                        log.info("Balança no cabo USB: %s", caminho)
                        self.fila.put(("balanca", "conectado", "Balança no cabo USB"))
                    ultima = time.monotonic()
                    self.fila.put(("peso", peso))
                if time.monotonic() - ultima > SEM_RESPOSTA_S:
                    break
                if dados:
                    parar.wait(ENTRE_PEDIDOS_S)
        finally:
            porta.fechar()
        return respondeu
