"""Página "Histórico": os dias de curral à esquerda e, à direita, o dia escolhido ou a ficha de um animal."""

from inventario import historico as H
from inventario import manejo as M
from inventario import rebanho as R
from inventario.interface import janelas, textos
from inventario.interface.acoes import acao
from inventario.interface.paginas import Pagina


class Historico(Pagina):
    def __init__(self, app):
        super().__init__(app)
        self.banco_trocado()

    def banco_trocado(self):
        self.tipo, self.manejo_id, self.animal_id, self.faltaram = "", None, None, False

    def _animal(self, a, extra=""):
        return {"id": a["animal_id"] if "animal_id" in a.keys() else a["id"], "partes": textos.partes_do_animal(a),
                "detalhe": extra, "quem": " · ".join(p for p in (a["categoria"], a["lote"] and f"lote {a['lote']}") if p)}

    def dados(self):
        cartoes = [H.cartao(self.db, juntos) for juntos in H.trabalhos(self.db)]
        usados = [t for t in M.TIPOS if any(t in c["tipos"] for c in cartoes)]
        if self.tipo not in usados:
            self.tipo = ""
        dias = [c for c in cartoes if not self.tipo or self.tipo in c["tipos"]]
        dia = H.do_dia(self.db, self.manejo_id) if self.manejo_id else None
        if dia is None and self.animal_id is None:              # nada escolhido (ou foi apagado): o mais recente
            self.manejo_id = dias[0]["id"] if dias else None
            dia = H.do_dia(self.db, self.manejo_id) if self.manejo_id else None
        d = {"tipo": self.tipo, "tipos": [("", "Tudo")] + [(t, M.TIPOS[t]) for t in usados],
             "varias_fazendas": len({c["fazenda"] for c in cartoes}) > 1,
             "dias": dias, "escolhido": dia["id"] if dia else None, "dia": None, "animal": None}
        if dia:
            falta = dia["faltaram"]
            continua = all(M.pode_continuar(self.db, m) for m in dia["manejos"])
            d["dia"] = {"id": dia["id"], "dia": dia["dia"], "fazenda": dia["fazenda"], "total": len(dia["animais"]),
                        "resumo": dia["resumo"], "partes": dia["partes"], "faltaram": H.faltaram_texto(falta),
                        "faltam": len(falta["animais"]), "so_faltaram": self.faltaram and bool(falta["animais"]),
                        "continua": continua,
                        "animais": [self._animal(a) for a in falta["animais"]] if self.faltaram and falta["animais"]
                        else [self._animal(a["animal"], a["recebeu"]) for a in dia["animais"]]}
        a = R.animal(self.db, self.animal_id) if self.animal_id else None
        if a is not None:
            vida = H.do_animal(self.db, a["id"])
            d["animal"] = {"id": a["id"], "partes": textos.partes_do_animal(a), **vida,
                           "quem": " · ".join(p for p in (a["categoria"], a["raca"], a["fazenda"], a["lote"] and f"lote {a['lote']}") if p),
                           "situacao": "" if a["situacao"] == "rebanho" else a["situacao"]}
        return d

    @acao
    def filtrar(self, tipo=""):
        self.tipo, self.manejo_id, self.animal_id, self.faltaram = tipo, None, None, False

    @acao
    def ver(self, manejo_id, faltaram=False):
        self.manejo_id, self.animal_id, self.faltaram = manejo_id, None, bool(faltaram)

    @acao
    def ver_animal(self, animal_id):
        self.animal_id = animal_id

    @acao
    def voltar(self):
        """Da ficha do animal para o dia; de quem faltou para quem passou."""
        if self.animal_id is not None:
            self.animal_id = None
        else:
            self.faltaram = False

    @acao
    def editar(self):
        if self.animal_id:
            self.app.abrir_ficha(self.animal_id)

    @acao
    def continuar(self):
        if self.manejo_id:
            self.app.paginas["manejo"].continuar(self.manejo_id)

    @acao
    def lancar_no_fertili(self):
        self.app.abrir_janela(janelas.LancarNoFertili(self.app))

    def chip_lido(self, tag):
        """O bastão lido nesta página abre a ficha do animal; nada é gravado."""
        dono = R.animal_do_brinco(self.db, tag)
        if dono is None:
            self.app.avisar(f"Brinco {textos.partes(tag)['numero']} não está em nenhum animal", textos.NOVO)
            self.app.som("novo")
            return
        self.animal_id = dono["id"]
        self.app.som("ok")
