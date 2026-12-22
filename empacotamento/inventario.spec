# Receita do PyInstaller: gera dist/Inventario de Brincos.app
# Use por ferramentas/nova_versao.py (ou: .venv/bin/pyinstaller empacotamento/inventario.spec)
import os
import re

from PyInstaller.utils.hooks import collect_submodules

RAIZ = os.path.dirname(SPECPATH)
VERSAO = re.search(r'^VERSAO = "([^"]+)"', open(os.path.join(RAIZ, "inventario", "__init__.py"),
                                                encoding="utf-8").read(), re.M).group(1)
NOME = "Inventário de Brincos"
# O arquivo do aplicativo não leva acento desde o começo: com outro nome, a versão nova ficaria ao
# lado da instalada em vez de substituí-la. O nome com acento aparece dentro do programa.
ARQUIVO = "Inventario de Brincos"

a = Analysis(
    [os.path.join(SPECPATH, "iniciar.py")],
    pathex=[RAIZ],
    datas=[(os.path.join(RAIZ, "inventario", "interface", "web"), os.path.join("inventario", "interface", "web"))],
    hiddenimports=collect_submodules("bleak.backends.corebluetooth") + collect_submodules("inventario")
                  + ["webview.platforms.cocoa"],
    excludes=["testes", "tkinter"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name=ARQUIVO, console=False, upx=False)
coll = COLLECT(exe, a.binaries, a.datas, name=ARQUIVO, upx=False)
app = BUNDLE(
    coll,
    name=f"{ARQUIVO}.app",
    icon=os.path.join(SPECPATH, "icone.icns"),
    bundle_identifier="br.inventario.brincos",
    version=VERSAO,
    info_plist={
        "CFBundleDisplayName": NOME,
        "CFBundleName": NOME,
        "CFBundleShortVersionString": VERSAO,
        "CFBundleVersion": VERSAO,
        "NSHighResolutionCapable": True,
        "LSMinimumSystemVersion": "11.0",
        # sem este texto o macOS fecha o aplicativo quando ele tenta usar o Bluetooth
        "NSBluetoothAlwaysUsageDescription":
            "O Inventário de Brincos usa o Bluetooth para receber as leituras do bastão leitor de brincos.",
    },
)
