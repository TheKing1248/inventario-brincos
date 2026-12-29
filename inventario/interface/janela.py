"""A janela do programa: cria, entrega a página e trata o fechamento e os sinais do sistema."""

import base64
import logging
import os
import signal
import sys
import threading

from inventario import caminhos, recuperacao
from inventario.interface.ponte import Ponte

log = logging.getLogger("inventario.app")

PASTA_WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
TITULO = "Inventário de Brincos"
JA_ABERTO = """<!doctype html><meta charset="utf-8"><style>body{margin:0;height:100vh;display:grid;place-content:center;
background:#07331e;color:#fff;font:600 22px -apple-system,"Segoe UI",sans-serif;text-align:center}</style>
O programa já está aberto<br>em outra janela."""


def pagina():
    """A página inteira num texto só: estilos, comportamento e fonte vão dentro dela, sem servidor."""
    def ler(nome, modo="r"):
        with open(os.path.join(PASTA_WEB, nome), modo, encoding=None if "b" in modo else "utf-8") as f:
            return f.read()
    fonte = "data:font/woff2;base64," + base64.b64encode(ler("archivo.woff2", "rb")).decode()
    return (ler("index.html").replace("/*ESTILO*/", ler("estilo.css").replace("archivo.woff2", fonte))
            .replace("/*PROGRAMA*/", "\n".join(ler(n) for n in ("pecas.js", "telas.js", "janelas.js", "app.js"))))


def _travar_instancia():
    """Impede dois programas abertos ao mesmo tempo usando o mesmo banco. Devolve o arquivo da trava
    (mantê-lo aberto mantém a trava) ou None se outro programa já estiver aberto."""
    caminhos.garantir_pasta_dados()
    arquivo = open(os.path.join(caminhos.PASTA_DADOS, ".programa_aberto"), "w")
    try:
        if sys.platform == "win32":
            import msvcrt
            msvcrt.locking(arquivo.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(arquivo, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        arquivo.close()
        return None
    return arquivo


def atender_sinais_de_encerramento(encerrar):
    """Transforma SIGHUP/SIGTERM num fechamento limpo: chama encerrar() numa thread própria.

    Fechar a janela do Terminal (SIGHUP) ou desligar o Mac (SIGTERM) mataria o programa na hora, sem
    selo nem marca de fechamento normal. A thread principal fica dentro da janela do sistema e não roda
    funções Python de sinal; por isso os dois ficam bloqueados e uma thread só espera por eles. Tem de ser
    chamado antes de criar qualquer outra thread, que herda o bloqueio.

    No Windows não há esses sinais: fechar a janela preta do atalho avisa pelo console. Desligar o
    computador fecha a janela do programa, como se fosse pelo X."""
    if sys.platform == "win32":
        _atender_console_do_windows(encerrar)
        return
    sinais = {signal.SIGHUP, signal.SIGTERM}
    signal.pthread_sigmask(signal.SIG_BLOCK, sinais)

    def vigiar():
        numero = signal.sigwait(sinais)
        log.warning("O sistema pediu para encerrar (sinal %s)", numero)
        encerrar()
    threading.Thread(target=vigiar, name="sinais", daemon=True).start()


def _atender_console_do_windows(encerrar):
    """O Windows chama o aviso numa thread própria e mata o programa quando ele volta (ou em 5 segundos)."""
    import ctypes

    @ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_uint)
    def aviso(evento):
        log.warning("O sistema pediu para encerrar (console, evento %s)", evento)
        encerrar()
        return 1
    ctypes.windll.kernel32.SetConsoleCtrlHandler(aviso, 1)
    _atender_console_do_windows.aviso = aviso       # sem esta referência, o Python apagaria a função


def main():
    janela = ponte = None

    def fechar_a_pedido_do_sistema():
        if janela is None:
            os._exit(0)                     # ainda não abriu nada
        ponte._encerrar(silencioso=True)
        janela.destroy()
    atender_sinais_de_encerramento(fechar_a_pedido_do_sistema)

    import webview
    trava = _travar_instancia()
    if trava is None:
        webview.create_window(TITULO, html=JA_ABERTO, width=420, height=200, resizable=False)
        webview.start()
        return
    recuperacao.ativar_registro_de_travamentos()
    ponte = Ponte()
    janela = webview.create_window(TITULO, html=pagina(), js_api=ponte, width=1180, height=780, min_size=(1000, 660),
                                   background_color="#07331e", text_select=False)
    # Cmd+Q, o Dock, o botão vermelho e o desligamento do Mac passam todos por aqui. Devolver False
    # mantém a janela aberta (o backup automático falhou e é preciso responder).
    janela.events.closing += lambda: ponte._encerrar()

    webview.start(lambda: ponte._comecar(janela))
    ponte._encerrar(silencioso=True)        # a janela sumiu por outro caminho: fecha direito assim mesmo
    trava.close()
    logging.shutdown()
    # chamadas da página que ainda esperavam resposta não podem segurar o programa na memória
    os._exit(0)
