"""Tela inicial: os três modos do programa, um botão para cada.

    Estoque de brincos    os brincos que ainda não estão num animal
    Manejo com gado       os animais, que já têm brinco: contagem, manejo, troca de brinco
    Pontos da fazenda     cochos, porteiras e cercas, marcados com o GPS do celular
"""

from datetime import date, datetime

from inventario import manejo as M
from inventario import pontos as P
from inventario.interface import programa, textos
from inventario.interface.paginas import Pagina


DIAS_SEM_BACKUP = 7


class Inicio(Pagina):
    def dados(self):
        brincos = self.db.con.execute("SELECT COUNT(*) FROM brincos WHERE status='ativo'").fetchone()[0]
        animais = self.db.con.execute("SELECT COUNT(*) FROM animais WHERE situacao='rebanho'").fetchone()[0]
        andamento = self.app.em_andamento()
        aberto = lambda modo: f"{andamento[modo][1]} em andamento" if andamento[modo] else ""
        return {"avisos": self._avisos(brincos + animais), "modos": [
            {"modo": programa.ESTOQUE, "nome": "Estoque de brincos", "texto": "Brincos que ainda não estão no gado",
             "total": textos.plural(brincos, "brinco em estoque", "brincos em estoque"), "aberto": aberto(programa.ESTOQUE)},
            {"modo": programa.GADO, "nome": "Manejo com gado", "texto": "Contar, trocar brinco e fazer manejo",
             "total": textos.plural(animais, "animal", "animais"), "aberto": aberto(programa.GADO)},
            {"modo": programa.CAMPO, "nome": "Pontos da fazenda", "texto": "Cochos, porteiras e cercas no mapa",
             "total": textos.plural(P.contar(self.db), "ponto", "pontos"), "aberto": ""}]}

    def _avisos(self, registros):
        """No máximo três, com o da versão nova na frente, e só quando há o que fazer ou o que saber: [{texto, acao, dados}]."""
        avisos = []
        for p in M.protocolos(self.db):
            etapa = M.proxima_etapa(M.etapas(self.db, p["id"]))
            atraso = (date.today() - date.fromisoformat(etapa["prevista"])).days
            if atraso > 0 and (not etapa["feita"] or etapa["faltam"]):
                falta = f", faltam {etapa['faltam']}" if etapa["feita"] else ""
                avisos.append({"texto": f"IATF {p['nome']}: D{etapa['dia']} atrasado {textos.plural(atraso, 'dia', 'dias')}{falta}",
                               "acao": "app.abrir", "dados": {"pagina": "manejo"}})
        c = self.app.config
        if (c.get("chegou_quando") or "")[:10] == f"{datetime.now():%d/%m/%Y}":
            avisos.append({"texto": f"Chegou do celular hoje {c['chegou_quando'][11:]} · {c.get('chegou_texto', '')}",
                           "acao": "app.abrir", "dados": {"pagina": "historico" if c.get("chegou_manejos") else "celular"}})
        dias = self._dias_sem_backup()
        if registros and (dias is None or dias >= DIAS_SEM_BACKUP):
            avisos.append({"texto": "Nenhum backup feito ainda" if dias is None else f"Último backup há {dias} dias",
                           "acao": "app.abrir_backup", "dados": {}})
        nova = self.app.atualizacao["nova"]
        if nova:
            return [{"texto": f"Atualizar para a versão {nova['versao']}", "acao": "app.abrir_atualizacao", "dados": {}}] + avisos[-2:]
        return avisos[-3:]

    def _dias_sem_backup(self):
        try:
            return (datetime.now() - datetime.strptime(self.app.config.get("ultimo_backup", "")[:16], "%d/%m/%Y %H:%M")).days
        except ValueError:
            return None
