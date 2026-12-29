"""Página "Diferenças": o celular e o computador dizem coisas diferentes, e quem usa escolhe o que manter.

Uma pergunta por vez, com os dois valores lado a lado. Quem guarda as diferenças e grava a escolha é
inventario/armazenamento/divergencias.py."""

from inventario import identificacao as ID
from inventario import rebanho as R
from inventario.armazenamento import divergencias as D
from inventario.interface import textos
from inventario.interface.acoes import Recado, acao
from inventario.interface.paginas import Pagina
from inventario.interface.util import data_br

CAMPOS = {D.SITUACAO: "Situação do brinco", "numero_visual": "Número escrito no brinco", "descricao": "Descrição", "local": "Local",
          "observacao": "Observação", "visual": "Número do brinco"}


class Diferencas(Pagina):
    def __init__(self, app):
        super().__init__(app)
        self.banco_trocado()

    def ao_abrir(self):
        self.banco_trocado()

    def banco_trocado(self):
        self.depois = set()             # as deixadas para depois, nesta visita
        self.feitas = 0

    def _faltam(self):
        return [d for d in D.pendentes(self.db) if d["id"] not in self.depois]

    def dados(self):
        faltam = self._faltam()
        if not faltam:
            return {"pergunta": None}
        d, vistas = faltam[0], self.feitas + len(self.depois)
        if d["tipo"] == D.BRINCO:
            quem, detalhe = textos.partes(d["alvo"]), ""
        else:
            quem, detalhe = textos.partes_do_animal(d["ficha"]), f"animal nº {d['alvo']}, {d['ficha']['fazenda']}"
        return {"pergunta": {
            "id": d["id"], "vez": vistas + 1, "total": vistas + len(faltam), **quem, "campo": CAMPOS.get(d["campo"]) or R.ROTULOS[d["campo"]].capitalize(),
            "detalhe": detalhe,
            "lados": [{"lado": D.COMPUTADOR, "nome": "No computador", "valor": _valor(d["campo"], d["do_computador"]),
                       "quando": f"última mudança em {data_br(d['computador_em'])}"},
                      {"lado": D.CELULAR, "nome": "No celular", "valor": _valor(d["campo"], d["do_celular"]),
                       "quando": f"{'lido' if d['campo'] == D.SITUACAO else 'mudou'} em {data_br(d['celular_em'])}"
                                 + (f", em “{d['origem']}”" if d["origem"] else "")}]}}

    @acao
    def manter(self, id, lado):
        try:
            feita = D.escolher(self.db, id, lado)
        except R.ErroRebanho as e:
            raise Recado(f"{e} Nada mudou.") from e
        self.feitas += feita
        if feita:
            self.app.som("ok")
        self._seguir()

    @acao
    def deixar_para_depois(self, id):
        self.depois.add(id)
        self._seguir()

    def _seguir(self):
        if not self._faltam():
            feitas = self.feitas
            self.app.abrir("celular")
            if feitas:
                self.app.paginas["celular"].escolhas_feitas(feitas)


def _valor(campo, valor):
    if not valor:
        return "Vazio"
    if campo == D.SITUACAO:
        return textos.SITUACOES.get(valor, valor)
    if campo == "sexo":
        return R.SEXOS.get(valor, valor)
    return ID.formatar(valor) if campo == "visual" else valor
