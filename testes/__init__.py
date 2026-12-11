"""Testes automatizados. Rodar com:  .venv/bin/python -m unittest discover -s testes -v"""
import os
import tempfile

# os testes nunca mexem nos dados reais
os.environ["INVENTARIO_DADOS"] = tempfile.mkdtemp(prefix="inventario_teste_")
