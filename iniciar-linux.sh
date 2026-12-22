#!/bin/bash
# Abre o Inventário de Brincos no Linux:  bash iniciar-linux.sh
# Com a palavra "preparar" depois do nome, só instala o que falta e não abre o programa.
cd "$(dirname "$0")" || exit 1
# a janela usa pacotes do sistema, que só o Python do próprio sistema enxerga
PYTHON="${INVENTARIO_PYTHON:-/usr/bin/python3}"

"$PYTHON" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null || {
  echo "É preciso o Python 3.10 ou mais novo."; exit 1; }

if ! "$PYTHON" - 2>/dev/null <<'FIM'
import ensurepip, gi
gi.require_version("Gtk", "3.0")
try:
    gi.require_version("WebKit2", "4.1")
except ValueError:
    gi.require_version("WebKit2", "4.0")
FIM
then
  echo "Faltam pacotes do sistema. Instale com este comando e rode de novo:"
  if command -v dnf >/dev/null; then
    echo "  sudo dnf install python3-gobject gtk3 webkit2gtk4.1"
  else
    echo "  sudo apt install python3-venv python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1"
  fi
  exit 1
fi

if [ ! -x .venv/bin/python ]; then
  echo "Preparando na primeira execução…"
  "$PYTHON" -m venv --system-site-packages .venv || { echo "Não foi possível criar o ambiente."; exit 1; }
fi
# confere as dependências toda vez: uma instalação interrompida é refeita
if ! .venv/bin/python -c 'import bleak, webview, gi' 2>/dev/null; then
  echo "Instalando dependências…"
  .venv/bin/python -m pip install -q --disable-pip-version-check -r requirements.txt || {
    echo "Falha ao instalar (sem internet?)."; exit 1; }
fi
[ "$1" = preparar ] && exit 0
exec .venv/bin/python -m inventario
