"""Caminhos dos arquivos do programa.

Os dados do usuário ficam separados do código, na pasta dados/ do projeto.
A variável de ambiente INVENTARIO_DADOS troca essa pasta (usado nos testes).
"""

import os

PASTA_PROJETO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTA_DADOS = os.environ.get("INVENTARIO_DADOS") or os.path.join(PASTA_PROJETO, "dados")

ARQ_BANCO = os.path.join(PASTA_DADOS, "inventario.db")
ARQ_CONFIG = os.path.join(PASTA_DADOS, "config.json")
ARQ_LOG = os.path.join(PASTA_DADOS, "inventario.log")


def garantir_pasta_dados():
    os.makedirs(PASTA_DADOS, exist_ok=True)


PASTA_RELATORIOS_PADRAO = os.path.join(PASTA_DADOS, "relatorios")
