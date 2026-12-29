"""Preparação ao abrir: arruma tudo e segue direto, ou pergunta o que fazer se algo deu errado.

Etapas: pasta de dados, configuração, selo SHA-256, abertura do banco, verificação de integridade,
recuperação e resumo. Terminadas, o programa abre direto, a menos que haja algo a decidir: o programa
caiu no meio de uma sessão, ou o banco tem problema.
"""

import logging
import sys
from dataclasses import dataclass, field

from inventario import VERSAO, caminhos, recuperacao, registro
from inventario.armazenamento import integridade
from inventario.armazenamento.banco import Banco, substituir_por_backup
from inventario.configuracao import Configuracao
from inventario.identificacao import formatar
from inventario.interface.acoes import Recado, acao
from inventario.interface.textos import MODOS, plural

log = logging.getLogger("inventario.app")


@dataclass
class Preparacao:
    """O que a abertura preparou e o que o usuário escolheu, entregue ao programa."""
    config: Configuracao
    db: Banco
    situacao_selo: str = "sem_selo"
    verificacao: dict = field(default_factory=lambda: {"ok": True, "estrutura": [], "consistencia": []})
    interrupcao: dict = None            # resumo da execução anterior, se ela foi interrompida
    acao_interrupcao: str = "retomar"   # retomar | finalizar


class Inicio:
    ETAPAS = ("Preparando a pasta de dados", "Lendo as configurações", "Conferindo o selo do banco",
              "Abrindo o banco de dados", "Verificando a integridade do banco",
              "Conferindo se a última execução terminou bem", "Carregando")

    def __init__(self, ao_concluir):
        self.ao_concluir = ao_concluir
        self.prep = None
        self.config = None
        self.etapa = 0
        self.falha = None                   # texto do erro que impediu a abertura
        self.pergunta = False

    # ---------- carregamento, uma etapa por vez (a tela acompanha) ----------
    @property
    def carregando(self):
        return self.falha is None and not self.pergunta and self.etapa < len(self.ETAPAS)

    def avancar(self):
        """Executa a próxima etapa. Na última, entrega a preparação ou passa a perguntar."""
        try:
            self._executar(self.etapa)
        except Exception as e:
            log.exception("Falha ao iniciar na etapa %r", self.ETAPAS[self.etapa])
            self.falha = f"{self.ETAPAS[self.etapa]}: {e}"
            return
        self.etapa += 1
        if self.etapa < len(self.ETAPAS):
            return
        r = self.prep.interrupcao
        if not self.prep.verificacao["ok"] or (r and r["sessao"] is not None):
            self.pergunta = True
        else:
            self._comecar()

    def _executar(self, i):
        if i == 0:
            caminhos.garantir_pasta_dados()
        elif i == 1:
            self.config = Configuracao(caminhos.ARQ_CONFIG)
            registro.configurar(self.config.get("debug", False))
            log.info("Inventário de Brincos %s iniciado (Python %s)", VERSAO, sys.version.split()[0])
        elif i == 2:
            self._selo, _ = integridade.conferir_selo(caminhos.ARQ_BANCO)
        elif i == 3:
            self.prep = Preparacao(self.config, Banco(caminhos.ARQ_BANCO), self._selo)
        elif i == 4:
            self.prep.verificacao = self.prep.db.verificar_integridade()
        elif i == 5:
            self.prep.interrupcao = recuperacao.interrupcao_anterior(self.prep.db)

    # ---------- o que a tela mostra ----------
    def estado(self):
        base = {"fase": "inicio", "versao_programa": VERSAO, "etapa": self.etapa, "etapas": len(self.ETAPAS),
                "texto": self.ETAPAS[min(self.etapa, len(self.ETAPAS) - 1)], "interrupcao": None,
                "problema": "", "falha": self.falha, "restaurar": False, "abrir_assim": False}
        if self.falha:
            # um defeito no meio do arquivo pode só aparecer depois de o banco abrir
            base["restaurar"] = self.etapa >= 3
        elif self.pergunta:
            r = self.prep.interrupcao
            if r and r["sessao"] is not None:
                base["interrupcao"] = self._texto_da_interrupcao(r)
            v = self.prep.verificacao
            if not v["ok"]:
                base["problema"] = "; ".join(v["estrutura"] + v["consistencia"])[:300]
                base["restaurar"] = True
                base["abrir_assim"] = base["interrupcao"] is None
        return base

    @staticmethod
    def _texto_da_interrupcao(r):
        s, u = r["sessao"], r["ultima_leitura"]
        modo = MODOS.get(s["modo"] or "conferencia", (s["modo"],))[0]
        return {"modo": modo, "nome": s["nome"], "lidos": r["brincos_lidos"],
                "texto": f"{modo} em andamento, com {plural(r['brincos_lidos'], 'brinco lido', 'brincos lidos')}. "
                         "Todos estão salvos.",
                "ultimo": f"O último foi {formatar(u['tag'])}, às {u['ultima'][11:16]}. Se leu outro depois, leia de novo."
                          if u is not None else ""}

    # ---------- o que a tela pede ----------
    @acao
    def comecar(self, como="retomar"):
        if self.pergunta:
            self._comecar(como)

    def _comecar(self, como="retomar"):
        prep, self.prep = self.prep, None
        prep.acao_interrupcao = "finalizar" if como == "finalizar" else "retomar"
        log.info("Início: modo=%s recuperação=%s", prep.config.get("modo"), como if prep.interrupcao else "-")
        self.ao_concluir(prep)

    @acao
    def restaurar(self, caminho):
        """Põe um backup no lugar do banco que não abre (ou tem problema) e recomeça a verificação."""
        if self.prep:
            self.prep.db.fechar()
            self.prep = None
        try:
            guardados = substituir_por_backup(caminhos.ARQ_BANCO, caminho)
        except Exception as e:
            log.exception("Restauração na abertura falhou")
            self.falha, self.pergunta = self.falha or "O banco de dados tem problemas.", False
            self.etapa = max(3, min(self.etapa, 4))
            raise Recado(str(e)) from e
        recuperacao.descartar_marcador()            # o que estava em andamento era do banco antigo
        self.falha, self.pergunta, self.etapa = None, False, 2
        return guardados

    def cancelar(self):
        if self.prep:
            self.prep.db.fechar()
            self.prep = None


def preparar_sem_tela():
    """Mesma preparação, de uma vez (usada nos testes)."""
    prontas = []
    inicio = Inicio(prontas.append)
    while inicio.carregando:
        inicio.avancar()
    if inicio.falha:
        raise RuntimeError(inicio.falha)
    return prontas[0] if prontas else inicio.prep
