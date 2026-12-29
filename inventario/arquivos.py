"""Gravação segura de arquivos pequenos (configuração, selo)."""

import json
import os
import tempfile


def mesmo_arquivo(a, b):
    """True se os dois caminhos levam ao mesmo arquivo, mesmo por um atalho."""
    try:
        return os.path.samefile(a, b)
    except OSError:
        return os.path.abspath(a) == os.path.abspath(b)


def so_para_o_dono(caminho):
    """Outros usuários do computador não leem o arquivo. Pen drive pode não aceitar permissões: aí fica como está."""
    try:
        os.chmod(caminho, 0o600)
    except OSError:
        pass


def gravar_json_atomico(caminho, dados):
    """Grava num arquivo temporário e só então troca pelo definitivo.

    Uma queda de energia no meio deixa o arquivo antigo intacto, nunca um arquivo pela metade.
    """
    pasta = os.path.dirname(os.path.abspath(caminho))
    fd, temporario = tempfile.mkstemp(prefix=".tmp_", suffix=".json", dir=pasta)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(dados, f, indent=2, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporario, caminho)
    except BaseException:
        if os.path.exists(temporario):
            os.remove(temporario)
        raise
