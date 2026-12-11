"""Registro (log) de tudo que o programa faz, para o modo debug.

Todos os módulos usam loggers filhos de "inventario":
    inventario.bastao – Bluetooth: busca, conexão, serviços, bytes recebidos, interpretação
    inventario.sql  – cada comando enviado ao banco SQLite
    inventario.estoque – regras dos modos (o que cada leitura causou no estoque)
    inventario.app  – ações da interface, modos, sessões

Os registros vão para:
    * a memória (últimos 5000), mostrados na janela de debug;
    * o arquivo dados/inventario.log (até 3 arquivos de 1 MB).
Com o modo debug desligado, só INFO ou mais grave é registrado; ligado, tudo (DEBUG).
"""

import collections
import logging
import logging.handlers
import threading

from inventario.caminhos import ARQ_LOG

raiz = logging.getLogger("inventario")


class MemoriaHandler(logging.Handler):
    """Guarda os últimos registros para a janela de debug (seguro entre threads)."""

    def __init__(self, maximo=5000):
        super().__init__()
        self.registros = collections.deque(maxlen=maximo)
        self.contador = 0           # total já recebido, para a janela saber o que é novo
        self._trava = threading.Lock()

    def emit(self, record):
        try:
            texto = self.format(record)
        except Exception:
            texto = record.getMessage()
        with self._trava:
            self.contador += 1
            self.registros.append((self.contador, record.levelno, record.name, texto))

    def desde(self, ultimo):
        with self._trava:
            return [r for r in self.registros if r[0] > ultimo]

    def limpar(self):
        with self._trava:
            self.registros.clear()


memoria = MemoriaHandler()


def categoria(nome_logger):
    """Agrupa os loggers nas categorias que a janela de debug deixa filtrar."""
    if nome_logger.startswith(("inventario.bastao", "bleak")):
        return "Bluetooth"
    if nome_logger.startswith("inventario.sql"):
        return "Banco (SQL)"
    return "Programa"


def configurar(debug=False):
    formato = logging.Formatter("%(asctime)s.%(msecs)03d %(levelname)-7s %(name)-15s %(message)s",
                                "%H:%M:%S")
    memoria.setFormatter(formato)
    arquivo = logging.handlers.RotatingFileHandler(ARQ_LOG, maxBytes=1_000_000, backupCount=2,
                                                   encoding="utf-8")
    arquivo.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(name)-15s %(message)s"))
    raiz.handlers[:] = [memoria, arquivo]
    raiz.propagate = False
    ativar_debug(debug)
    # o bleak também registra o que faz no Bluetooth; aparece no modo debug
    logging.getLogger("bleak").handlers[:] = [memoria, arquivo]
    logging.getLogger("bleak").propagate = False


def ativar_debug(ligado):
    nivel = logging.DEBUG if ligado else logging.INFO
    raiz.setLevel(nivel)
    logging.getLogger("bleak").setLevel(logging.DEBUG if ligado else logging.WARNING)
    raiz.info("Modo debug %s", "LIGADO" if ligado else "desligado")
