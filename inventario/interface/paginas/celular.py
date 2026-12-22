"""Página "Celular": levar o rebanho para o aplicativo Android e trazer o que foi feito no campo.

Quem grava e confere os arquivos é inventario/armazenamento/celular.py. Aqui fica só a resposta na tela."""

import logging
import os

from inventario import rebanho as R
from inventario.armazenamento import celular
from inventario.interface import textos
from inventario.interface.acoes import Recado, acao
from inventario.interface.paginas import Pagina
from inventario.interface.util import abrir_no_finder

log = logging.getLogger("inventario.app")


class Celular(Pagina):
    def __init__(self, app):
        super().__init__(app)
        self._n = 0
        self.ao_abrir()

    def ao_abrir(self):
        self.arquivo = None             # o último arquivo gravado para o celular
        self.leituras = self.contagens = self.manejos = False      # o que acabou de chegar, para oferecer "Ver"
        self._responder(textos.ESPERA, "", "Celular")

    def banco_trocado(self):
        self.ao_abrir()

    def _responder(self, cor, frase, titulo, detalhe=""):
        self._n += 1
        self.resposta = {"n": self._n, "cor": cor, "frase": frase, "titulo": titulo, "numero": "", "prefixo": "",
                         "cor_brinco": "", "detalhe": detalhe}

    def dados(self):
        return {"resposta": self.resposta, "arquivo": bool(self.arquivo), "leituras": self.leituras,
                "contagens": self.contagens, "manejos": self.manejos, "animais": R.contar(self.db)[1], "brincos": self.db.contagens()[0]}

    def levar(self, caminho):
        self.ao_abrir()
        try:
            animais, brincos = celular.exportar_rebanho(self.db, caminho)
        except Exception as e:
            log.exception("Falha ao gravar o arquivo para o celular %s", caminho)
            self._recusar("O arquivo não foi gravado", "Não deu certo", "Escolha outra pasta e tente de novo.", e)
        self.arquivo = caminho
        partes = [textos.plural(animais, "animal", "animais"), textos.plural(brincos, "brinco", "brincos")]
        titulo, resto = partes if animais else partes[::-1]
        self._responder(textos.OK, "Arquivo pronto", titulo,
                        f"E mais {resto}. Envie-o ao celular. Lá, toque em Receber do computador.")

    def trazer(self, caminho):
        self.ao_abrir()
        try:
            r = celular.importar(self.db, caminho)
        except Exception as e:
            log.exception("Falha ao importar do celular %s", caminho)
            texto = str(e) if isinstance(e, celular.ErroCelular) else "Não foi possível ler o arquivo. Nada foi importado."
            self._recusar("O arquivo não entrou", "Corrompido" if texto == celular.CORROMPIDO else "Arquivo recusado", texto, e)
        self.leituras, self.contagens, self.manejos = r["sessoes"] > 0, r["contagens"] > 0, r["manejos"] > 0
        partes = [textos.plural(r["brincos"], "brinco", "brincos")] if r["brincos"] else []
        if r["contagens"]:
            partes.append(textos.plural(r["contagens"], "contagem", "contagens"))
        if r["manejos"]:
            partes.append(textos.plural(r["manejos"], "manejo", "manejos"))
        if r["perfis"]:
            partes.append(textos.plural(r["perfis"], "perfil completado", "perfis completados"))
        titulo = partes[0] if partes else "Nada de novo"
        detalhe = f"E mais {', '.join(partes[1:])}." if len(partes) > 1 else ""
        if r["animais"]:
            novos = textos.plural(r["animais"], "animal cadastrado", "animais cadastrados")
            detalhe = f"{detalhe} {novos} agora.".strip()
        if r["sem_efeito"]:
            leituras = textos.plural(r["sem_efeito"], "leitura não mudou", "leituras não mudaram")
            self._responder(textos.REPETIDO, f"{leituras} o que está aqui", titulo, detalhe)
        elif r["ignoradas"]:
            self._responder(textos.REPETIDO, f"{textos.plural(r['ignoradas'], 'linha ficou', 'linhas ficaram')} de fora, com erro",
                            titulo, detalhe)
        else:
            self._responder(textos.OK, "Arquivo conferido", titulo, detalhe)
        return r

    def _recusar(self, frase, titulo, detalhe, causa):
        self._responder(textos.ERRO, frase, titulo, detalhe)
        raise Recado(detalhe) from causa

    @acao
    def mostrar_arquivo(self):
        if self.arquivo and os.path.exists(self.arquivo):
            abrir_no_finder(self.arquivo)
        else:
            raise Recado("O arquivo não está mais onde foi gravado.")
