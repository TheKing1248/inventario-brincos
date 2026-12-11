"""Ponto de entrada do aplicativo empacotado (Inventario de Brincos.app).

    --versao      mostra a versão e sai
    --autoteste   confere se tudo o que o programa precisa veio dentro do aplicativo
                  (janelas, banco de dados, Bluetooth) e sai com 0 se estiver certo.
                  É usado por ferramentas/nova_versao.py logo depois de empacotar.
"""

import sys


def _autoteste():
    import os
    import tempfile
    import tkinter

    os.environ["INVENTARIO_DADOS"] = tempfile.mkdtemp()
    import bleak.backends.corebluetooth.scanner    # noqa: F401  (a parte de Bluetooth do macOS)
    from inventario import VERSAO, caminhos
    from inventario.armazenamento.banco import Banco
    from inventario.interface import janela_principal  # noqa: F401
    raiz = tkinter.Tk()
    raiz.withdraw()
    tk = raiz.tk.call("info", "patchlevel")
    raiz.destroy()
    banco = Banco(os.path.join(os.environ["INVENTARIO_DADOS"], "t.db"))
    banco.salvar_brinco("901025000000001")
    integro = banco.verificar_integridade()["ok"]
    banco.fechar()
    print(f"autoteste: versão {VERSAO}, Tk {tk}, banco {'íntegro' if integro else 'COM PROBLEMA'}, "
          f"empacotado={caminhos.EMPACOTADO}")
    return 0 if integro and caminhos.EMPACOTADO else 1


if "--versao" in sys.argv:
    from inventario import VERSAO
    print(VERSAO)
elif "--autoteste" in sys.argv:
    sys.exit(_autoteste())
else:
    from inventario.interface.janela_principal import main
    main()
