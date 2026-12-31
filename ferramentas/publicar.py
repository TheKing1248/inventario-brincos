#!/usr/bin/env python3
"""Prepara o que o GitHub publica a cada versão: o versao.json, que o programa instalado lê, e as notas da página.

    python3 ferramentas/publicar.py versao                 # o número que está no código
    python3 ferramentas/publicar.py preparar PACOTE.zip PASTA   # grava PASTA/versao.json e PASTA/notas.md

O número e o esquema do banco vêm do código; as novidades, da entrada dessa versão em VERSOES.md.
O outro lado é inventario/atualizacao.py. Quem chama é .github/workflows/publicar.yml.
"""
import hashlib
import json
import platform
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
REPOSITORIO = "https://github.com/TheKing1248/inventario-brincos"
MAX_NOVIDADES = 8


def acha(arquivo, padrao):
    achado = re.search(padrao, (RAIZ / arquivo).read_text(encoding="utf-8"), re.M)
    if not achado:
        sys.exit(f"Não achei {padrao!r} em {arquivo}")
    return achado.group(1)


def versao():
    return acha("inventario/__init__.py", r'^VERSAO = "([^"]+)"')


def novidades(numero, texto=None):
    """As linhas da entrada da versão em VERSOES.md, sem a marcação. Sem entrada, para: versão sem nota não sai."""
    texto = (RAIZ / "VERSOES.md").read_text(encoding="utf-8") if texto is None else texto
    parte = re.search(rf"^## {re.escape(numero)} .*?\n(.*?)(?=^## |\Z)", texto, re.M | re.S)
    if not parte:
        sys.exit(f"VERSOES.md não tem a entrada da versão {numero}")
    linhas = re.findall(r"^- (.+)$", parte.group(1), re.M) or [l.strip() for l in parte.group(1).splitlines() if l.strip()]
    limpa = lambda l: re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", l).replace("**", "").replace("`", "")
    return [limpa(l) for l in linhas][:MAX_NOVIDADES]


def informacao(pacote, numero=None, maquina=None):
    numero = numero or versao()
    conteudo = Path(pacote).read_bytes()
    return {
        "versao": numero,
        "arquivo": f"{REPOSITORIO}/releases/download/v{numero}/{Path(pacote).name}",
        "sha256": hashlib.sha256(conteudo).hexdigest(),
        "tamanho": len(conteudo),
        "arquitetura": maquina or platform.machine(),
        "esquema": int(acha("inventario/armazenamento/esquema.py", r"^VERSAO_DO_ESQUEMA = (\d+)")),
        "novidades": novidades(numero),
    }


def main():
    if sys.argv[1:] == ["versao"]:
        print(versao())
    elif len(sys.argv) == 4 and sys.argv[1] == "preparar":
        info, pasta = informacao(sys.argv[2]), Path(sys.argv[3])
        pasta.mkdir(parents=True, exist_ok=True)
        (pasta / "versao.json").write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        notas = "\n".join(f"- {n}" for n in info["novidades"])
        (pasta / "notas.md").write_text(
            f"{notas}\n\n**Quem já tem o programa instalado não precisa baixar nada:** ele mostra o aviso de versão nova "
            f"no Início e se atualiza sozinho.\n\nSHA-256 de `{Path(sys.argv[2]).name}`:\n\n```\n{info['sha256']}\n```\n",
            encoding="utf-8")
        print(f"{Path(sys.argv[2]).name}: {info['tamanho']} bytes, SHA-256 {info['sha256']}")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
