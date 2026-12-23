"""As páginas: o que cada uma mostra (dados) e o que cada botão faz (métodos com @acao)."""

from inventario import rebanho as R


class Pagina:
    def __init__(self, app):
        self.app = app

    @property
    def db(self):
        return self.app.db

    def dados(self):
        """O que a tela mostra, só com tipos simples (vira JSON)."""
        return {}

    def ao_abrir(self):
        """Chamado quando a página entra na tela."""

    def banco_trocado(self):
        """Um backup foi restaurado: esquecer o que apontava para o banco anterior."""


def tabela(colunas, linhas):
    """Tabela para a tela. linhas = [(id, valores, tom), ...]; coluna em que tudo está vazio não vai.

    Um valor pode ser texto, número ou o dict de textos.partes() (brinco com o número em destaque)."""
    cheias = [i for i in range(len(colunas)) if i == 0 or any(v[i] not in ("", None) for _id, v, _t in linhas)]
    return {"colunas": [colunas[i] for i in cheias],
            "linhas": [{"id": id_, "valores": [v[i] if v[i] is not None else "" for i in cheias], "tom": tom}
                       for id_, v, tom in linhas]}


def opcoes_de_animal(a):
    """Um animal, para a lista de escolha entre os que têm o mesmo número."""
    return {"animal_id": a["id"], "texto": R.resumo(a).partition(" · ")[2],
            "detalhe": " · ".join(p for p in (a["categoria"], a["lote"] and f"lote {a['lote']}", a["fazenda"]) if p)}


def opcoes_de_fazenda(db):
    """[{id, nome}] em ordem, para as listas de escolha."""
    return [{"id": f["id"], "nome": f["nome"]} for f in R.listar_fazendas(db)]
