"""Caminhos dos arquivos do programa.

Os dados do usuário ficam separados do código:

    * rodando pelo código-fonte (Iniciar Inventário.command): pasta dados/ do projeto;
    * rodando como aplicativo empacotado (Inventario de Brincos.app): pasta
      ~/Library/Application Support/Inventário de Brincos, que sobrevive às atualizações do aplicativo.

A variável de ambiente INVENTARIO_DADOS troca essa pasta (usado nos testes).
"""

import os
import sys

NOME_APLICATIVO = "Inventário de Brincos"
EMPACOTADO = bool(getattr(sys, "frozen", False))        # True dentro do .app gerado pelo PyInstaller
PASTA_PROJETO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def pasta_de_dados(empacotado=EMPACOTADO, ambiente=None):
    ambiente = os.environ if ambiente is None else ambiente
    if ambiente.get("INVENTARIO_DADOS"):
        return ambiente["INVENTARIO_DADOS"]
    if empacotado:
        return os.path.join(os.path.expanduser("~/Library/Application Support"), NOME_APLICATIVO)
    return os.path.join(PASTA_PROJETO, "dados")


PASTA_DADOS = pasta_de_dados()

ARQ_BANCO = os.path.join(PASTA_DADOS, "inventario.db")
ARQ_CONFIG = os.path.join(PASTA_DADOS, "config.json")
ARQ_LOG = os.path.join(PASTA_DADOS, "inventario.log")
PASTA_RELATORIOS_PADRAO = os.path.join(PASTA_DADOS, "relatorios")


def garantir_pasta_dados():
    os.makedirs(PASTA_DADOS, exist_ok=True)
    try:
        os.chmod(PASTA_DADOS, 0o700)        # só o dono abre a pasta
    except OSError:
        pass
