"""O módulo Rebanho: as páginas e o destino das leituras do bastão enquanto ele está na tela."""

import logging
import time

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


class ModuloRebanho:
    """As páginas do Rebanho e para onde vai cada leitura do bastão. Quem troca de página é o App."""

    def __init__(self, pai, app):
        self.app = app
        self._ultima = ("", 0.0)
        self.aba_identificar = AbaIdentificar(pai, app)
        self.aba_transferir = AbaTransferir(pai, app)
        self.aba_contagem = AbaContagem(pai, app)
        self.aba_animais = AbaAnimais(pai, app)
        self.aba_fazendas = AbaFazendas(pai, app)
        self.paginas = {"identificar": self.aba_identificar, "transferir": self.aba_transferir,
                        "contagem": self.aba_contagem, "animais": self.aba_animais, "fazendas": self.aba_fazendas}

    def aba_atual(self):
        return self.paginas[self.app.pagina]

    def banco_trocado(self):
        """Depois de restaurar um backup: as listas de "feitos agora" apontavam para o banco antigo."""
        for aba in (self.aba_identificar, self.aba_transferir):
            aba.feitos.clear()
            tema.limpar(aba.tv)
        self.aba_contagem.feitos.clear()
        self.aba_contagem.contagem_id = None

    def leitura_do_bastao(self, tag):
        """Chip lido com uma página do Rebanho na tela. Identificar, Transferir e Contagem tratam a leitura;
        em Animais e Fazendas ela abre a ficha do animal (ou leva o chip para Identificar)."""
        agora = time.monotonic()
        if tag == self._ultima[0] and agora - self._ultima[1] < IGNORAR_REPETICAO_S:
            return
        self._ultima = (tag, agora)
        log.info("Rebanho: chip lido %s (aba %s)", tag, self.aba_atual().titulo)
        aba = self.aba_atual()
        if self.app.dialogo_aberto and aba is not self.aba_contagem:    # contagem não pode perder animal
            self.app.som("erro")      # há uma ficha aberta: a leitura não tem para onde ir
            return
        if aba in (self.aba_identificar, self.aba_transferir, self.aba_contagem):
            aba.chip_lido(tag)
            return
        animal = R.animal_do_brinco(self.app.db, tag)
        if animal is not None:
            self.app.som("ok")
            ficha.abrir(self.app, animal["id"])
        else:
            self.app.abrir("identificar")
            self.aba_identificar.chip_lido(tag)

    def leitura_recusada(self, texto):
        """Leitura corrompida: avisa na página, quando ela tem onde mostrar. Quem toca o som é o App."""
        aba = self.aba_atual()
        if aba in (self.aba_identificar, self.aba_transferir, self.aba_contagem):
            aba._mostrar(tema.COR_ERRO, texto)
