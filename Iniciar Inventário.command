#!/bin/zsh
# Clique duas vezes neste arquivo para abrir o Inventário de Brincos.
# (Precisa ser aberto pelo Terminal: é ele que tem a permissão de Bluetooth do macOS.)
cd "$(dirname "$0")"
PYTHON="${INVENTARIO_PYTHON:-python3}"

if [ ! -x .venv/bin/python ]; then
  "$PYTHON" -c 'import sys, tkinter; sys.exit(sys.version_info < (3, 10))' 2>/dev/null || {
    echo "É preciso o Python 3.10 ou mais novo, com Tkinter (python.org)."; read; exit 1; }
  echo "Preparando na primeira execução…"
  "$PYTHON" -m venv .venv || { echo "Não foi possível criar o ambiente."; read; exit 1; }
fi
# confere as dependências toda vez: uma instalação interrompida é refeita
if ! .venv/bin/python -c 'import bleak' 2>/dev/null; then
  echo "Instalando dependências…"
  .venv/bin/pip install -q -r requirements.txt || { echo "Falha ao instalar (sem internet?)."; read; exit 1; }
fi
exec .venv/bin/python -m inventario
