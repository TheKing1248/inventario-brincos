"""Backup, restauração e o resultado da verificação do banco, em palavras."""

import logging
import os
from datetime import datetime

from inventario.armazenamento import integridade
from inventario.interface.acoes import Recado

log = logging.getLogger("inventario.app")

MANTER_BACKUPS_AUTOMATICOS = 30


def texto_verificacao(resultado):
    if resultado["ok"]:
        return "Íntegro ✓  (estrutura do SQLite e consistência dos dados conferidas)"
    problemas = resultado["estrutura"] + resultado["consistencia"]
    tipo = "CORROMPIDO" if resultado["estrutura"] else "INCONSISTENTE"
    return f"{tipo}: " + "; ".join(problemas[:5]) + (" …" if len(problemas) > 5 else "")


def fazer(app, pasta, automatico=False):
    """Faz o backup, verifica a cópia e registra a data.

    Devolve (caminho_criado, avisos). Levanta erro se a cópia sair corrompida.
    Backups automáticos guardam os MANTER_BACKUPS_AUTOMATICOS mais recentes; manuais nunca são apagados.
    """
    destino, avisos = app.db.backup(pasta, manter=MANTER_BACKUPS_AUTOMATICOS if automatico else None,
                                    automatico=automatico)
    app.config["ultimo_backup"] = f"{datetime.now():%d/%m/%Y %H:%M}  →  {os.path.basename(destino)}"
    app.config.salvar()
    return destino, avisos


def conferir_origem(app, origem):
    """Recusa o que não pode ser restaurado, antes de mexer em qualquer coisa."""
    if os.path.abspath(origem) == os.path.abspath(app.db.caminho):
        raise Recado("Esse é o próprio banco em uso. Escolha um arquivo de backup.")
    defeitos = integridade.verificar_arquivo(origem)["estrutura"]
    if defeitos:
        raise Recado("Esse arquivo não é um backup válido, e nada foi alterado: " + "; ".join(defeitos))


def restaurar(app, origem):
    """Guarda uma cópia do banco atual e põe o conteúdo do backup no lugar. Devolve o caminho da cópia."""
    conferir_origem(app, origem)
    if app.sessao_id:
        app.db.fechar_sessao(app.sessao_id)
        app.sessao_id = None
    try:
        copia, _ = app.db.backup(os.path.join(os.path.dirname(app.db.caminho), "antes_de_restaurar"))
        app.db.restaurar(origem)
    except Exception as e:
        log.exception("Restauração falhou")
        raise Recado(f"A restauração falhou e o banco atual não foi alterado: {e}") from e
    app.banco_trocado()
    log.warning("Banco restaurado de %s (cópia anterior em %s)", origem, copia)
    return copia
