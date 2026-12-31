"""Página "Celular": levar o rebanho para o aplicativo Android e trazer o que foi feito no campo.

Quem grava e confere os arquivos é inventario/armazenamento/celular.py, e quem os passa por Bluetooth é
inventario/celular_bluetooth.py. Aqui fica só a resposta na tela."""

import logging
from datetime import datetime
import os
import tempfile

from inventario import rebanho as R
from inventario.armazenamento import celular
from inventario.armazenamento import divergencias
from inventario.celular_bluetooth import TrocaBluetooth
from inventario.interface import textos
from inventario.interface.acoes import Recado, acao
from inventario.interface.paginas import Pagina
from inventario.interface.util import mostrar_arquivo

log = logging.getLogger("inventario.app")


class Celular(Pagina):
    def __init__(self, app):
        super().__init__(app)
        self._n = 0
        self._bluetooth = None          # criado no primeiro uso
        self._limpar()

    def ao_abrir(self):
        if not self.trocando:           # a troca continua enquanto se olha outra tela
            self._limpar()

    def _limpar(self):
        self.trocando = False           # troca por Bluetooth em andamento
        self.codigos = []               # celulares achados, à espera da escolha
        self._recebido = None           # nesta troca: o resultado do que já foi gravado aqui
        self.arquivo = None             # o último arquivo gravado para o celular
        self.leituras = self.contagens = self.manejos = self.pontos = self.vendas = self.pesagens = False      # o que acabou de chegar, para oferecer "Ver"
        self._responder(textos.ESPERA, "", "Celular")
        self._lembrar()

    def _faltam(self):
        """As diferenças à espera da escolha, por extenso, ou "" se não há nenhuma."""
        n = len(divergencias.pendentes(self.db))
        return textos.plural(n, "diferença", "diferenças") if n else ""

    def _lembrar(self):
        """A tela em repouso fica amarela enquanto houver o que escolher."""
        if faltam := self._faltam():
            self._responder(textos.REPETIDO, "Celular e computador não estão iguais", faltam, "Até você escolher, vale o que está no computador.")

    def escolhas_feitas(self, n):
        if faltam := self._faltam():
            self._responder(textos.REPETIDO, f"{textos.plural(n, 'escolha gravada', 'escolhas gravadas')}, falta terminar", faltam)
        else:
            self._responder(textos.OK, "Tudo escolhido", textos.plural(n, "escolha", "escolhas"),
                            "Sincronize de novo, ou leve o arquivo, para o celular ficar igual.")

    def banco_trocado(self):
        self.cancelar()

    def encerrar(self):
        if self._bluetooth:
            self._bluetooth.encerrar()

    def _responder(self, cor, frase, titulo, detalhe="", numero=""):
        self._n += 1
        self.resposta = {"n": self._n, "cor": cor, "frase": frase, "titulo": titulo, "numero": numero, "prefixo": "",
                         "cor_brinco": "", "detalhe": detalhe}

    def dados(self):
        return {"resposta": self.resposta, "trocando": self.trocando, "codigos": self.codigos, "arquivo": bool(self.arquivo), "leituras": self.leituras,
                "contagens": self.contagens, "manejos": self.manejos, "pontos": self.pontos, "vendas": self.vendas, "pesagens": self.pesagens, "diferencas": len(divergencias.pendentes(self.db)), "animais": R.contar(self.db)[1], "brincos": self.db.contagens()[0],
                "ultimo_backup": (self.app.config.get("ultimo_backup") or "")[:16], "ultima_troca": self.app.config.get("ultima_troca") or ""}

    # ======================= por arquivo =======================
    def levar(self, caminho):
        self._livre()
        self._limpar()
        try:
            animais, brincos = celular.exportar_rebanho(self.db, caminho)
        except Exception as e:
            log.exception("Falha ao gravar o arquivo para o celular %s", caminho)
            self._recusar("O arquivo não foi gravado", "Não deu certo", "Escolha outra pasta e tente de novo.", e)
        self.arquivo = caminho
        partes = [textos.plural(animais, "animal", "animais"), textos.plural(brincos, "brinco", "brincos")]
        titulo, resto = partes if animais else partes[::-1]
        self._responder(textos.OK, "Arquivo pronto", titulo,
                        f"E mais {resto}. Envie-o ao celular. Lá, toque em •••, em Computador e em Receber arquivo do computador.")

    def trazer(self, caminho):
        self._livre()
        self._limpar()
        try:
            r = celular.importar(self.db, caminho)
        except Exception as e:
            log.exception("Falha ao importar do celular %s", caminho)
            texto = self._motivo(e)
            self._recusar("O arquivo não entrou", self._titulo_da_recusa(texto), texto, e)
        self._mostrar_resultado(r, "Arquivo conferido")
        return r

    @staticmethod
    def _motivo(erro):
        return str(erro) if isinstance(erro, celular.ErroCelular) else "Não foi possível ler o arquivo. Nada foi importado."

    @staticmethod
    def _titulo_da_recusa(texto):
        return "Corrompido" if texto == celular.CORROMPIDO else "Arquivo recusado"

    def _mostrar_resultado(self, r, frase, fim=""):
        self.app.config["ultima_troca"] = f"{datetime.now():%d/%m/%Y %H:%M}"
        self.leituras, self.contagens, self.manejos, self.pontos, self.vendas, self.pesagens = (
            r[t] > 0 for t in ("sessoes", "contagens", "manejos", "pontos", "vendas", "pesagens"))
        partes = [textos.plural(r["brincos"], "brinco", "brincos")] if r["brincos"] else []
        if r["contagens"]:
            partes.append(textos.plural(r["contagens"], "contagem", "contagens"))
        if r["manejos"]:
            partes.append(textos.plural(r["manejos"], "manejo", "manejos"))
        if r["vendas"]:
            partes.append(textos.plural(r["vendas"], "venda", "vendas"))
        if r["pesagens"]:
            partes.append(textos.plural(r["pesagens"], "pesagem", "pesagens"))
        if r["pontos"]:
            partes.append(textos.plural(r["pontos"], "ponto", "pontos"))
        if r["perfis"]:
            partes.append(textos.plural(r["perfis"], "perfil completado", "perfis completados"))
        if partes:                              # a tela inicial conta o que chegou, no mesmo dia
            self.app.config["chegou_quando"] = f"{datetime.now():%d/%m/%Y %H:%M}"
            self.app.config["chegou_texto"] = ", ".join(partes)
            self.app.config["chegou_manejos"] = bool(r["manejos"])
        titulo = partes[0] if partes else "Nada novo"
        detalhe = f"E mais {', '.join(partes[1:])}." if len(partes) > 1 else ""
        if r["animais"]:
            novos = textos.plural(r["animais"], "animal cadastrado", "animais cadastrados")
            detalhe = f"{detalhe} {novos} agora."
        detalhe = f"{detalhe} {fim}".strip()
        if r["divergencias"]:
            if r["sem_efeito"]:
                nada = textos.plural(r["sem_efeito"], "leitura não mudou", "leituras não mudaram")
                detalhe = f"{detalhe} {nada} o que está aqui.".strip()
            self._responder(textos.REPETIDO, f"Falta escolher {textos.plural(r['divergencias'], 'diferença', 'diferenças')}",
                            titulo, detalhe)
        elif r["sem_efeito"]:
            leituras = textos.plural(r["sem_efeito"], "leitura não mudou", "leituras não mudaram")
            self._responder(textos.REPETIDO, f"{leituras} o que está aqui", titulo, detalhe)
        elif r["ignoradas"]:
            self._responder(textos.REPETIDO, f"{textos.plural(r['ignoradas'], 'linha ficou', 'linhas ficaram')} de fora, com erro",
                            titulo, detalhe)
        else:
            self._responder(textos.OK, frase, titulo, detalhe)

    def _recusar(self, frase, titulo, detalhe, causa):
        self._responder(textos.ERRO, frase, titulo, detalhe)
        raise Recado(detalhe) from causa

    def _livre(self):
        if self.trocando:
            raise Recado("Espere a troca por Bluetooth terminar, ou cancele.")

    # ======================= por Bluetooth =======================
    @acao
    def sincronizar(self):
        """Traz o que foi feito no campo e leva o rebanho já atualizado, tudo de uma vez."""
        self._livre()
        self._limpar()
        self.trocando = True
        if self._bluetooth is None:
            self._bluetooth = TrocaBluetooth(self.app.fila)
        self._responder(textos.ESPERA, "", "Procurando…", "No celular, toque em Sincronizar.")
        self._bluetooth.procurar()

    @acao
    def escolher(self, codigo):
        if codigo in self.codigos:
            self.codigos = []
            self._responder(textos.NOVO, "Conectando ao celular", "", numero=codigo)
            self._bluetooth.sincronizar(codigo)

    @acao
    def cancelar(self):
        if self.trocando:
            self._bluetooth.cancelar()
        recebido = self._recebido
        self._limpar()
        if recebido:
            self._falta_levar(recebido, "Você cancelou.")

    def evento_bluetooth(self, tipo, valor):
        """O que a thread do Bluetooth avisou (ver celular_bluetooth.py)."""
        if not self.trocando:
            return                      # chegou depois de cancelar
        if tipo == "achados":
            self.codigos = valor
            um = len(valor) == 1
            self._responder(textos.NOVO, "É este o número no celular?" if um else "Qual é o número no celular?",
                            "" if um else "Escolha", numero=valor[0] if um else "")
        elif tipo == "permitir":
            self._responder(textos.NOVO, "Toque em Permitir no celular", "", numero=valor)
        elif tipo == "trazendo":
            self._responder(textos.ESPERA, "", "Trazendo…")
        elif tipo == "chegou":
            self._gravar_o_que_chegou(valor)
        elif tipo == "levando":
            self._responder(textos.ESPERA, "O que veio do campo já entrou", "Levando…")
        elif tipo == "pronto":
            recebido = self._recebido
            self._limpar()
            self._mostrar_resultado(recebido, "Tudo conferido nos dois lados", "O rebanho atualizado está no celular.")
            if recebido["divergencias"] and self.app.pagina != "celular":
                self.app.avisar("O celular trouxe diferenças para você escolher. Abra o ícone do celular.", textos.REPETIDO)
            self.app.som("ok")
        elif tipo == "erro":
            recebido = self._recebido
            self._limpar()
            if recebido:
                self._falta_levar(recebido, valor)
            else:
                self._responder(textos.ERRO, "Nada mudou aqui",
                                "Corrompido" if "corromp" in valor else "Não sincronizou", valor)
            self.app.som("erro")

    def _gravar_o_que_chegou(self, dados):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = os.path.join(pasta, "celular.json")
            try:
                with open(caminho, "wb") as f:
                    f.write(dados)
                self._recebido = celular.importar(self.db, caminho)
            except Exception as e:
                log.exception("Falha ao importar o que veio por Bluetooth")
                self._bluetooth.recusar(self._motivo(e))
                return
            try:
                celular.exportar_rebanho(self.db, caminho)
                with open(caminho, "rb") as f:
                    self._bluetooth.importado(f.read())
            except Exception:
                log.exception("Falha ao preparar o rebanho para o celular")
                self._bluetooth.recusar("Não foi possível preparar o rebanho para o celular.")

    def _falta_levar(self, r, motivo):
        """A primeira metade foi gravada, a segunda não."""
        self._mostrar_resultado(r, "", f"{motivo} Sincronize de novo para levar o rebanho.")
        self.resposta.update(cor=textos.REPETIDO, frase="Entrou, mas o rebanho não foi")

    @acao
    def mostrar_arquivo(self):
        if self.arquivo and os.path.exists(self.arquivo):
            mostrar_arquivo(self.arquivo)
        else:
            raise Recado("O arquivo não está mais onde foi gravado.")
