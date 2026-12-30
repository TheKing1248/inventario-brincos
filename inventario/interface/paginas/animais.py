"""Página "Animais": a lista do rebanho, com busca, filtro por fazenda e acesso à ficha."""

import logging
import os

from inventario import exportacao, fertili
from inventario import identificacao as ID
from inventario import rebanho as R
from inventario.armazenamento.planilhas import exportar_csv
from inventario.interface import janelas, textos
from inventario.interface.acoes import Recado, acao
from inventario.interface.paginas import Pagina, opcoes_de_fazenda, tabela
from inventario.interface.paginas.fazendas import abrir_animal

log = logging.getLogger("inventario.app")

COLUNAS_DA_PLANILHA = ("animal", "chip", "brinco numerado", "marca de fogo", "sexo", "raça", "categoria", "fazenda",
                       "pasto", "lote", "nascimento", "pelagem", "origem", "nome", "número no Fertili",
                       "situação", "observação")


class Animais(Pagina):
    def __init__(self, app):
        super().__init__(app)
        self.busca = ""
        self.fazenda_id = None

    def banco_trocado(self):
        self.fazenda_id = None

    def _animais(self):
        return R.buscar_animais(self.db, self.busca, self.fazenda_id, situacao=None)

    def dados(self):
        animais = self._animais()
        fazendas = opcoes_de_fazenda(self.db)
        return {"total": sum(1 for a in animais if a["situacao"] == "rebanho"), "busca": self.busca,
                "fazenda_id": self.fazenda_id, "fazendas": fazendas,
                "tabela": tabela(("Brinco", "Chip", "Marca de fogo", "Categoria", "Fazenda", "Lote", "Nº"), [
                    (a["id"], (textos.partes(a["visual"]) if a["visual"] else "", textos.partes(a["chip"]) if a["chip"] else "",
                               a["marca_fogo"], a["categoria"], a["fazenda"] if len(fazendas) > 1 else "", a["lote"], a["id"]),
                     "" if a["situacao"] == "rebanho" else "apagado") for a in animais])}

    def chip_lido(self, tag):
        abrir_animal(self.app, tag)

    @acao
    def buscar(self, texto="", fazenda_id=None):
        self.busca = texto or ""
        self.fazenda_id = fazenda_id

    @acao
    def ficha(self, animal_id):
        self.app.abrir_ficha(animal_id)

    @acao
    def transferir(self, ids):
        self.app.abrir_janela(janelas.TransferirAnimais(self.app, ids))

    @acao
    def dar_baixa(self, ids):
        self.app.abrir_janela(janelas.BaixaDeAnimais(self.app, ids))

    @acao
    def completar(self, ids):
        self.app.abrir_janela(janelas.CompletarPerfis(self.app, ids))

    @acao
    def comparar_com_fertili(self, caminho):
        """A lista de Bovinos exportada de lá, contra este banco. Só lê o arquivo."""
        try:
            de_la = fertili.ler_bovinos(caminho)
        except fertili.ErroFertili as e:
            raise Recado(str(e)) from e
        except (OSError, ValueError) as e:
            log.warning("Lista do Fertili não lida: %s", e)
            raise Recado("Não deu para ler este arquivo.") from e
        self.app.abrir_janela(janelas.ConfrontoComFertili(self.app, os.path.basename(caminho), de_la, self.fazenda_id))

    @acao
    def exportar_pacote(self, caminho):
        """O rebanho inteiro, com os manejos, para levar a outro sistema (ver inventario/exportacao.py)."""
        animais, manejos = exportacao.exportar(self.db, caminho)
        self.app.avisar(f"Pacote salvo e conferido: {textos.plural(animais, 'animal', 'animais')} e "
                        f"{textos.plural(manejos, 'manejo', 'manejos')}")

    @acao
    def exportar(self, caminho):
        numero = lambda tag: ID.formatar(tag) if tag else ""
        exportar_csv(caminho, COLUNAS_DA_PLANILHA, [
            (a["id"], numero(a["chip"]), numero(a["visual"]), a["marca_fogo"], R.SEXOS.get(a["sexo"], ""), a["raca"],
             a["categoria"], a["fazenda"] or "", a["pasto"], a["lote"], a["nascimento"], a["pelagem"], a["origem"],
             a["nome"], a["numero_fertili"], a["situacao"], a["observacao"]) for a in self._animais()])
        self.app.avisar("Planilha salva")
