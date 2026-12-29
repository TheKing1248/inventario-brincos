"""Abre o programa de verdade, numa pasta de dados vazia, confere se a tela apareceu e fecha.

    python ferramentas/conferir_janela.py [segundos para olhar a tela antes de fechar]

Serve para saber se a janela funciona num sistema novo. Não toca nos dados reais. Sai com 0 se deu certo.
"""

import os
import sys
import tempfile
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["INVENTARIO_DADOS"] = tempfile.mkdtemp(prefix="inventario_janela_")

import webview                                          # noqa: E402

from inventario import recuperacao                      # noqa: E402
from inventario.interface import janela                 # noqa: E402

LIMITE_S = 90
CHIP = "901025000000001"


def _esperar(condicao, o_que, limite=LIMITE_S):
    fim = time.monotonic() + limite
    while time.monotonic() < fim:
        try:
            if condicao():
                return
        except Exception:                               # a página ainda não carregou
            pass
        time.sleep(0.3)
    print("FALHOU: não aconteceu em tempo:", o_que, flush=True)
    os._exit(1)


def _conferir(pausa):
    _esperar(lambda: webview.windows and webview.windows[0].events.loaded.is_set(), "a janela carregar")
    tela = webview.windows[0]
    texto = lambda: tela.evaluate_js("document.body.innerText") or ""      # noqa: E731
    _esperar(lambda: "Estoque de brincos" in texto() and "Manejo com gado" in texto(), "a tela inicial aparecer")
    tela.evaluate_js("window.pywebview.api.chamar('app.abrir', {pagina: 'entrada'})")
    _esperar(lambda: "Entrada" in texto() and "Conferência" in texto(), "o menu do estoque aparecer")
    # a ida e volta completa: a página pede, o programa grava no banco e a tela muda
    tela.evaluate_js(f"window.pywebview.api.chamar('pagina.inserir', {{texto: '{CHIP}'}}).then(r => window.resposta = r)")
    _esperar(lambda: tela.evaluate_js("window.resposta"), "o programa responder à página")
    _esperar(lambda: CHIP[-4:] in texto(), "o brinco aparecer na tela", 20)
    print("Navegador da janela:", tela.evaluate_js("navigator.userAgent"), flush=True)
    print("Resposta do programa:", str(tela.evaluate_js("window.resposta"))[:200], flush=True)
    time.sleep(pausa)
    threading.Timer(20, lambda: (print("FALHOU: o programa não fechou", flush=True), os._exit(1))).start()
    tela.destroy()


def main():
    pausa = float(sys.argv[1]) if len(sys.argv) > 1 else 0
    threading.Thread(target=_conferir, args=(pausa,), daemon=True).start()
    sair = os._exit

    def ao_sair(codigo):                                # o programa termina com os._exit(0)
        certo = codigo == 0 and (recuperacao.ler() or {}).get("fechado_normalmente")
        print("Janela aberta e fechada direito." if certo else "FALHOU: não fechou direito.", flush=True)
        sair(0 if certo else 1)
    os._exit = ao_sair
    janela.main()


if __name__ == "__main__":
    main()
