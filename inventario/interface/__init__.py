"""Interface gráfica (Tkinter).

    janela_principal.py  janela e coordenação (bastão, modos, painel da última leitura)
    abas/                as abas da parte de baixo (leituras, cadastro, conferência, sessões, monitor)
    dialogos/            janelas auxiliares (editar brinco, escolher bastão, lidos fora do estoque,
                         banco de dados e backup, modo debug)
    tema.py              cores, sons, textos dos modos e resultados, tabela padrão
    util.py              funções pequenas usadas em vários lugares
"""

import os as _os
import sys as _sys


def _localizar_tcl_tk():
    """Indica ao Tcl/Tk onde estão os arquivos de biblioteca deles.

    O Python "standalone" (instalado pelo uv), quando usado dentro de um ambiente virtual (.venv),
    às vezes não acha o init.tcl e falha ao criar janelas ("Can't find a usable init.tcl").
    Os arquivos ficam em <python base>/lib/tcl8.6 e tk8.6; se existirem e ninguém tiver definido
    as variáveis, apontamos para eles. Em outros Pythons (python.org, Homebrew) nada muda.
    """
    for variavel, pasta in (("TCL_LIBRARY", "tcl8.6"), ("TK_LIBRARY", "tk8.6")):
        caminho = _os.path.join(_sys.base_prefix, "lib", pasta)
        if variavel not in _os.environ and _os.path.isfile(_os.path.join(caminho, "init.tcl" if pasta.startswith("tcl") else "tk.tcl")):
            _os.environ[variavel] = caminho


_localizar_tcl_tk()
