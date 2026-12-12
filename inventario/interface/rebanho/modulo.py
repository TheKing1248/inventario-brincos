"""O módulo Rebanho: as abas e o destino das leituras do bastão enquanto ele está na tela."""

import logging
import time
from tkinter import ttk

from inventario import rebanho as R
from inventario.interface import tema
from inventario.interface.rebanho import ficha
from inventario.interface.rebanho.animais import AbaAnimais
from inventario.interface.rebanho.contagem import AbaContagem
from inventario.interface.rebanho.fazendas import AbaFazendas
from inventario.interface.rebanho.identificar import AbaIdentificar
from inventario.interface.rebanho.transferir import AbaTransferir

log = logging.getLogger("inventario.app")

IGNORAR_REPETICAO_S = 1.5   # o bastão repete a mesma leitura em sequência


class ModuloRebanho(ttk.Frame):
    def __init__(self, pai, app):
        super().__init__(pai)
        self.app = app
        self._ultima = ("", 0.0)
        self.abas = ttk.Notebook(self)
        self.abas.pack(fill="both", expand=True, padx=tema.ESPACO, pady=(10, tema.ESPACO))
        self.aba_identificar = AbaIdentificar(self.abas, app)
        self.aba_transferir = AbaTransferir(self.abas, app)
        self.aba_contagem = AbaContagem(self.abas, app)
        self.aba_animais = AbaAnimais(self.abas, app)
        self.aba_fazendas = AbaFazendas(self.abas, app)
        for aba in self._abas():
            self.abas.add(aba, text=aba.titulo)
        self.abas.bind("<<NotebookTabChanged>>", lambda e: self._aba_mudou())

    def _abas(self):
        return (self.aba_identificar, self.aba_transferir, self.aba_contagem, self.aba_animais, self.aba_fazendas)

    def aba_atual(self):
        return self._abas()[self.abas.index("current")]

    def _aba_mudou(self):
        self.atualizar()
        self.focar()

    def atualizar(self):
        for aba in self._abas():
            aba.atualizar()

    def focar(self):
        aba = self.aba_atual()
        if hasattr(aba, "focar"):
            aba.focar()

    def leitura_do_bastao(self, tag):
        """Chip lido pelo bastão com o módulo Rebanho na tela. Vai para a aba aberta: identificar,
        transferir ou contagem. Nas outras, abre a ficha do animal (ou leva o chip para a aba Identificar)."""
        agora = time.monotonic()
        if tag == self._ultima[0] and agora - self._ultima[1] < IGNORAR_REPETICAO_S:
            return
        self._ultima = (tag, agora)
        log.info("Rebanho: chip lido %s (aba %s)", tag, self.aba_atual().titulo)
        if self.app.dialogo_aberto:
            self.app.som("erro")      # há uma ficha aberta: a leitura não tem para onde ir
            return
        aba = self.aba_atual()
        if aba in (self.aba_identificar, self.aba_transferir, self.aba_contagem):
            aba.chip_lido(tag)
            return
        animal = R.animal_do_brinco(self.app.db, tag)
        if animal is not None:
            self.app.som("ok")
            ficha.abrir(self.app, animal["id"])
        else:
            self.abas.select(self.aba_identificar)
            self.aba_identificar.chip_lido(tag)
