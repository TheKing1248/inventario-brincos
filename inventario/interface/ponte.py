"""Liga a página (JavaScript) ao programa (Python).

O pywebview chama os métodos públicos daqui numa thread nova a cada vez, e uma conexão SQLite só pode
ser usada pela thread que a abriu. Por isso tudo o que mexe no banco vai para uma thread só, a do
programa, uma coisa de cada vez. É ela também que trata as leituras que o bastão deixa na fila.

A página usa três chamadas:
    chamar(ação, dados, conhecido)  faz o que o usuário pediu e devolve o estado novo da tela
    esperar(versão)                 só volta quando houver algo novo (uma leitura do bastão, por exemplo)
    escolher_arquivo(tipo, ...)     as janelas do sistema para abrir, salvar e escolher pasta
"""

import concurrent.futures
import json
import logging
import queue
import sys
import threading
from datetime import datetime

from inventario.interface import acoes, janelas
from inventario.interface.acoes import Recado
from inventario.interface.inicio import Inicio
from inventario.interface.programa import Programa
from inventario.pontos import ErroPonto
from inventario.rebanho import ErroRebanho

log = logging.getLogger("inventario.app")

INTERVALO_FILA_S = 0.05         # de quanto em quanto tempo a fila do bastão é olhada
ESPERA_MAXIMA_S = 20


class Ponte:
    def __init__(self, iniciar_bastao=True):
        self._iniciar_bastao = iniciar_bastao
        self._janela = None                     # a janela do pywebview (nome com _: não aparece para a página)
        self._programa = None
        self._pedidos = queue.Queue()
        self._versao = 1
        self._novidade = threading.Condition()
        self._fim = threading.Event()           # o programa já foi fechado direito
        self._inicio = Inicio(self._iniciar)
        self._thread = threading.Thread(target=self._trabalhar, name="programa", daemon=True)

    def _comecar(self, janela=None):
        self._janela = janela
        self._thread.start()

    # ------------------------- thread do programa -------------------------
    def _iniciar(self, preparacao):
        self._programa = Programa(preparacao, self._iniciar_bastao)
        if self._janela is not None:            # sem janela é teste: nada de rede
            self._programa.depois_de_abrir()

    def _trabalhar(self):
        while not self._fim.is_set():
            try:
                tarefa, futuro = self._pedidos.get(timeout=0 if self._programa is None else INTERVALO_FILA_S)
            except queue.Empty:
                self._rotina()
                continue
            try:
                futuro.set_result(tarefa())
            except BaseException as e:
                futuro.set_exception(e)

    def _rotina(self):
        """Quando não há pedido da tela: avança a abertura ou trata as leituras do bastão."""
        try:
            if self._programa is not None:
                if self._programa.processar_fila():
                    self._avisar_novidade()
            elif self._inicio.carregando:
                self._inicio.avancar()
                self._avisar_novidade()
            else:
                self._fim.wait(INTERVALO_FILA_S)        # esperando a resposta a uma pergunta da abertura
        except Exception as e:
            log.exception("Erro inesperado")
            if self._programa is None:
                self._inicio.falha = str(e)
                self._avisar_novidade()

    def _avisar_novidade(self):
        with self._novidade:
            self._versao += 1
            self._novidade.notify_all()

    def _pedir(self, tarefa, limite=None):
        """Executa na thread do programa e espera o resultado."""
        futuro = concurrent.futures.Future()
        self._pedidos.put((tarefa, futuro))
        return futuro.result(limite)

    # ------------------------- chamado pela página -------------------------
    def chamar(self, nome, dados=None, conhecido=None):
        """Executa a ação e devolve, em JSON, {valor, erro, versao, estado}."""
        if self._fim.is_set():
            return "null"
        return self._pedir(lambda: self._atender(nome, dados, conhecido))

    def _atender(self, nome, dados, conhecido):
        valor = erro = None
        if nome != "estado":
            try:
                if self._programa is not None:
                    valor = self._programa.executar(nome, dados)
                else:
                    valor = acoes.executar(self._inicio, nome.removeprefix("inicio."), dados)
            except (Recado, ErroRebanho, ErroPonto) as e:
                erro = str(e)
            except Exception as e:
                log.exception("Erro na ação %s", nome)
                erro = f"Ocorreu um erro: {e}"
            self._avisar_novidade()
        alvo = self._programa
        try:
            estado = alvo.estado(conhecido) if alvo is not None else self._inicio.estado()
        except Exception as e:                  # a tela fica como estava e avisa, em vez de parar de acompanhar
            log.exception("Erro ao montar a tela")
            return json.dumps({"valor": valor, "erro": erro or f"A tela não pôde ser atualizada: {e}", "versao": self._versao - 1,
                               "estado": None})
        # valores que não são texto, número ou lista (linhas do banco, por exemplo) não interessam à página
        return json.dumps({"valor": valor, "erro": erro, "versao": self._versao, "estado": estado},
                          default=lambda _objeto: None)

    def esperar(self, versao):
        """Volta quando a versão passar da que a página já tem, ou depois de um tempo sem novidade."""
        with self._novidade:
            self._novidade.wait_for(lambda: self._versao > versao or self._fim.is_set(), ESPERA_MAXIMA_S)
            return -1 if self._fim.is_set() else self._versao

    def escolher_arquivo(self, tipo, nome="", pasta=""):
        """Abre a janela do sistema e devolve o caminho escolhido, ou None."""
        from webview import FileDialog
        planilha = ("Planilha CSV (*.csv)",)
        modo, filtros = {
            "abrir_csv": (FileDialog.OPEN, ("Planilha CSV (*.csv;*.txt)", "Todos os arquivos (*.*)")),
            "abrir_db": (FileDialog.OPEN, ("Banco de dados (*.db)", "Todos os arquivos (*.*)")),
            "abrir_celular": (FileDialog.OPEN, ("Arquivo do celular (*.json;*.csv)", "Todos os arquivos (*.*)")),
            "salvar_json": (FileDialog.SAVE, ("Arquivo para o celular (*.json)",)),
            "salvar_zip": (FileDialog.SAVE, ("Pacote de planilhas (*.zip)",)),
            "salvar_kml": (FileDialog.SAVE, ("Mapa do Google Earth (*.kml)",)),
            "salvar_csv": (FileDialog.SAVE, planilha), "salvar_log": (FileDialog.SAVE, ("Texto (*.log)",)),
            "pasta": (FileDialog.FOLDER, ())}[tipo]
        if modo == FileDialog.SAVE:
            nome = f"{nome} {datetime.now():%Y-%m-%d %H%M}.{tipo.rpartition('_')[2]}"
        escolhido = self._janela.create_file_dialog(modo, directory=pasta or "", save_filename=nome, file_types=filtros)
        if not escolhido:
            return None
        return escolhido if isinstance(escolhido, str) else escolhido[0]

    def tingir(self, cor, clara=False):
        """No Mac, a barra de título fica da cor da tela, como se fossem uma coisa só."""
        if sys.platform != "darwin":
            return
        import AppKit
        from PyObjCTools import AppHelper
        partes = [int(cor.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]

        def pintar():
            janela = self._janela.native
            janela.setTitlebarAppearsTransparent_(True)
            janela.setTitleVisibility_(AppKit.NSWindowTitleHidden)
            janela.setAppearance_(AppKit.NSAppearance.appearanceNamed_(
                AppKit.NSAppearanceNameAqua if clara else AppKit.NSAppearanceNameDarkAqua))
            janela.setBackgroundColor_(AppKit.NSColor.colorWithSRGBRed_green_blue_alpha_(*partes, 1))
        AppHelper.callAfter(pintar)

    def fechar_para_atualizar(self):
        """A versão nova já foi baixada e conferida: arma a troca e fecha. Devolve o motivo, se não deu."""
        erro = self._pedir(lambda: self._programa.armar_troca())
        if erro is None and self._encerrar():
            self._janela.destroy()
        return erro

    def fechar_mesmo_assim(self):
        """O backup automático falhou e o usuário mandou fechar sem ele."""
        if self._encerrar(sem_backup=True):
            self._janela.destroy()

    # ------------------------- fechamento -------------------------
    def _encerrar(self, silencioso=False, sem_backup=False):
        """Fecha o programa direito e só então deixa a janela sumir. Devolve False se é para ficar aberta."""
        if self._fim.is_set() or not self._thread.is_alive():
            return True                         # já fechado, ou nem começou

        def fechar():
            if self._programa is None:
                self._inicio.cancelar()         # ainda na abertura: nada em andamento
                return True
            erro = self._programa.sair(silencioso, sem_backup)
            if erro is None:
                return True
            self._programa.abrir_janela(janelas.BackupFalhou(self._programa, erro))
            self._avisar_novidade()
            return False
        try:
            fechou = self._pedir(fechar)
        except Exception:
            log.exception("Erro ao fechar; fechando assim mesmo")
            fechou = True
        if fechou:
            self._fim.set()
            self._avisar_novidade()             # solta quem está em esperar()
        return fechou
