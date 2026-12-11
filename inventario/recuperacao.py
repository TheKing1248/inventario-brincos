"""Recuperação depois de um travamento (queda de energia, falha do macOS, programa morto).

Como funciona:
  * As leituras já são gravadas no banco uma a uma, no momento em que chegam (cada uma numa
    transação). Então, num travamento, nenhuma leitura confirmada na tela se perde.
  * O que se perderia é o contexto: que sessão estava aberta, em que modo, com que lote, local e
    motivo de saída, qual foi a última leitura. Isso fica no arquivo dados/sessao_em_andamento.json,
    atualizado a cada leitura e a cada troca de modo ou opção.
  * Ao fechar normalmente, o arquivo é marcado como "fechado_normalmente". Se ao abrir ele existir
    sem essa marca, o programa foi interrompido: a tela inicial oferece retomar a sessão do ponto
    em que parou.
  * Falhas graves (falha de segmentação, por exemplo) também deixam o rastro técnico em
    dados/travamentos.log, pelo faulthandler do Python.
"""

import faulthandler
import json
import logging
import os
from datetime import datetime

from inventario import caminhos
from inventario.arquivos import gravar_json_atomico

log = logging.getLogger("inventario.app")

_arquivo_travamentos = None


def caminho_marcador():
    """Fica ao lado do banco: o marcador descreve aquele banco, e não outro."""
    return os.path.join(os.path.dirname(caminhos.ARQ_BANCO), "sessao_em_andamento.json")


def caminho_travamentos():
    return os.path.join(caminhos.PASTA_DADOS, "travamentos.log")


def ativar_registro_de_travamentos():
    """Faz o Python escrever a pilha de chamadas em travamentos.log se o processo morrer por falha grave."""
    global _arquivo_travamentos
    if _arquivo_travamentos is None:
        caminhos.garantir_pasta_dados()
        _arquivo_travamentos = open(caminho_travamentos(), "a", encoding="utf-8")
        _arquivo_travamentos.write(f"\n=== programa aberto em {datetime.now():%d/%m/%Y %H:%M:%S} (pid {os.getpid()}) ===\n")
        _arquivo_travamentos.flush()
        faulthandler.enable(_arquivo_travamentos, all_threads=True)


def registrar(estado):
    """Grava o estado atual (sessão, modo, opções, última leitura). Chamado a cada mudança."""
    dados = {**estado, "fechado_normalmente": False, "pid": os.getpid(),
             "atualizado_em": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
    try:
        gravar_json_atomico(caminho_marcador(), dados)
    except OSError:
        log.exception("Não foi possível gravar o marcador de recuperação")


def marcar_fechamento_normal():
    try:
        dados = ler() or {}
        dados["fechado_normalmente"] = True
        dados["fechado_em"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        gravar_json_atomico(caminho_marcador(), dados)
    except OSError:
        log.exception("Não foi possível marcar o fechamento normal")


def descartar_marcador():
    """Usado quando o banco é trocado por um backup: o marcador falava do banco anterior."""
    try:
        os.remove(caminho_marcador())
    except OSError:
        pass


def ler():
    try:
        with open(caminho_marcador(), encoding="utf-8") as f:
            dados = json.load(f)
        return dados if isinstance(dados, dict) else None
    except (OSError, ValueError):
        return None


def interrupcao_anterior(db):
    """Se a última execução foi interrompida, devolve um resumo para oferecer a retomada; senão None.

    Resumo: {"quando", "sessao" (linha do banco ou None), "brincos_lidos", "ultima_leitura",
    "modo", "lote", "local", "motivo_saida"}.
    """
    m = ler()
    if not m or m.get("fechado_normalmente", True):
        return None
    sessao = db.sessao(m["sessao_id"]) if m.get("sessao_id") else None
    if sessao is not None and sessao["fim"] is not None:
        sessao = None                          # a sessão já foi encerrada; nada a retomar
    resumo = {"quando": m.get("atualizado_em", ""), "sessao": sessao,
              "modo": m.get("modo"), "lote": m.get("lote", ""), "local": m.get("local", ""),
              "motivo_saida": m.get("motivo_saida", ""), "brincos_lidos": 0, "ultima_leitura": None}
    if sessao is not None:
        leituras = db.leituras_sessao(sessao["id"])
        resumo["brincos_lidos"] = len(leituras)
        resumo["ultima_leitura"] = leituras[0] if leituras else None
    log.warning("A última execução foi interrompida em %s (sessão %s)", resumo["quando"], m.get("sessao_id"))
    return resumo
