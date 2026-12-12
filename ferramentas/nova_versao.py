"""Gera uma versão nova do programa: testa, numera, empacota para macOS e registra no git.

Uso:
    .venv/bin/python ferramentas/nova_versao.py <tipo> "o que mudou" [opções]

tipo (numeração GRANDE.RECURSO.CORRECAO, por exemplo 1.4.2):
    correcao   conserto ou ajuste pequeno          1.4.2 -> 1.4.3
    recurso    função nova                         1.4.2 -> 1.5.0
    grande     mudança que quebra o uso anterior   1.4.2 -> 2.0.0

opções:
    --sem-enviar     não envia ao GitHub (só commit e etiqueta locais)
    --rodape TEXTO   linha extra no fim da mensagem do commit

Antes de tudo, traz as alterações que estiverem no GitHub e ainda não estiverem aqui.
O que acontece depois, nesta ordem (qualquer falha desfaz a troca de número e para tudo):
    1. roda todos os testes;
    2. troca o número em inventario/__init__.py e anota a mudança em VERSOES.md;
    3. empacota com o PyInstaller  ->  dist/Inventario de Brincos.app;
    4. roda o autoteste do aplicativo empacotado;
    5. monta versoes/Inventario-de-Brincos-<versão>.dmg, calcula o hash SHA-256 dele, grava o
       arquivo .sha256 ao lado e anota o hash em SHA256SUMS.txt (ver ferramentas/assinaturas.py);
    6. faz o commit de tudo, cria a etiqueta v<versão> e envia ao GitHub;
    7. publica a versão no GitHub com o .dmg e o .sha256 anexados.
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import assinaturas      # noqa: E402

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARQ_VERSAO = os.path.join(RAIZ, "inventario", "__init__.py")
ARQ_HISTORICO = os.path.join(RAIZ, "VERSOES.md")
NOME = "Inventário de Brincos"
ARQUIVO = "Inventario de Brincos"      # sem acento: ver empacotamento/inventario.spec
PADRAO = re.compile(r'^VERSAO = "([^"]+)"', re.M)
MARCA = "<!-- versões novas entram aqui -->"
TIPOS = {"grande": 0, "recurso": 1, "correcao": 2}


def versao_atual(texto=None):
    texto = open(ARQ_VERSAO, encoding="utf-8").read() if texto is None else texto
    return PADRAO.search(texto).group(1)


def proxima_versao(atual, tipo):
    """'1.4.2', 'recurso' -> '1.5.0' (aceita também '1.0', tratado como 1.0.0)."""
    partes = [int(p) for p in atual.split(".")]
    partes += [0] * (3 - len(partes))
    posicao = TIPOS[tipo]
    partes[posicao] += 1
    partes[posicao + 1:] = [0] * (2 - posicao)
    return ".".join(str(p) for p in partes)


def anotar_historico(texto, versao, tipo, descricao, dia):
    rotulo = {"grande": "Mudança grande", "recurso": "Recurso novo", "correcao": "Correção"}[tipo]
    entrada = f"{MARCA}\n\n## {versao} ({dia:%d/%m/%Y})\n\n**{rotulo}:** {descricao}\n"
    if MARCA not in texto:
        raise SystemExit(f"VERSOES.md está sem a marca {MARCA!r}")
    return texto.replace(MARCA, entrada, 1)


def rodar(comando, **opcoes):
    print("→", " ".join(os.path.basename(c) if i == 0 else c for i, c in enumerate(comando)))
    return subprocess.run(comando, cwd=RAIZ, **opcoes)


def git(*args, capturar=False):
    r = rodar(["git", *args], capture_output=capturar, text=True)
    if r.returncode:
        raise RuntimeError(f"git {args[0]} falhou" + (f": {r.stderr.strip()}" if capturar else ""))
    return r.stdout.strip() if capturar else ""


def ambiente_tk():
    """O PyInstaller precisa achar os arquivos do Tcl/Tk (ver inventario/interface/__init__.py)."""
    amb = dict(os.environ)
    for variavel, pasta in (("TCL_LIBRARY", "tcl8.6"), ("TK_LIBRARY", "tk8.6")):
        caminho = os.path.join(sys.base_prefix, "lib", pasta)
        if os.path.isdir(caminho):
            amb.setdefault(variavel, caminho)
    return amb


def empacotar(versao):
    for pasta in ("build", "dist"):
        shutil.rmtree(os.path.join(RAIZ, pasta), ignore_errors=True)
    r = rodar([sys.executable, "-m", "PyInstaller", "--noconfirm", "--log-level", "WARN",
               os.path.join("empacotamento", "inventario.spec")], env=ambiente_tk())
    app = os.path.join(RAIZ, "dist", f"{ARQUIVO}.app")
    if r.returncode or not os.path.isdir(app):
        raise RuntimeError("o empacotamento falhou")
    executavel = os.path.join(app, "Contents", "MacOS", ARQUIVO)
    r = rodar([executavel, "--autoteste"], capture_output=True, text=True, timeout=120,
              env={k: v for k, v in os.environ.items() if k not in ("TCL_LIBRARY", "TK_LIBRARY")})
    print(r.stdout.strip() or r.stderr.strip())
    if r.returncode or f"versão {versao}," not in r.stdout:
        raise RuntimeError("o aplicativo empacotado não passou no autoteste")
    r = rodar(["codesign", "--verify", "--deep", "--strict", app], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"a assinatura do aplicativo está inválida: {r.stderr.strip()}")
    os.makedirs(os.path.join(RAIZ, "versoes"), exist_ok=True)
    dmg = os.path.join(RAIZ, "versoes", f"Inventario-de-Brincos-{versao}.dmg")
    conteudo = os.path.join(RAIZ, "build", "dmg")
    os.makedirs(conteudo)
    shutil.copytree(app, os.path.join(conteudo, f"{ARQUIVO}.app"), symlinks=True)
    os.symlink("/Applications", os.path.join(conteudo, "Applications"))
    r = rodar(["hdiutil", "create", "-volname", f"{NOME} {versao}", "-srcfolder", conteudo,
               "-ov", "-format", "UDZO", dmg], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"não consegui montar o .dmg: {r.stderr.strip()}")
    return app, dmg


def main():
    p = argparse.ArgumentParser(description="Gera uma versão nova (testa, numera, empacota, registra no git).")
    p.add_argument("tipo", choices=list(TIPOS))
    p.add_argument("descricao")
    p.add_argument("--sem-enviar", action="store_true")
    p.add_argument("--rodape", default="")
    a = p.parse_args()
    descricao = " ".join(a.descricao.split())
    if not descricao:
        raise SystemExit("Diga em uma frase o que mudou.")
    if sys.platform != "darwin":
        raise SystemExit("O empacotamento para macOS só funciona num Mac.")

    if not a.sem_enviar:
        # alterações feitas direto no GitHub (por exemplo, uma edição do README no site) entram antes,
        # senão o envio do final seria recusado
        try:
            git("fetch", "-q", "origin")
            if git("rev-list", "--count", "HEAD..@{upstream}", capturar=True) != "0":
                if git("status", "--porcelain", capturar=True):
                    git("stash", "-q", "--include-untracked")
                    try:
                        git("merge", "-q", "--no-edit", "@{upstream}")
                    finally:
                        git("stash", "pop", "-q")
                else:
                    git("merge", "-q", "--no-edit", "@{upstream}")
                print("Alterações que estavam no GitHub foram trazidas para cá.")
        except RuntimeError as erro:
            raise SystemExit(f"Não consegui juntar as alterações do GitHub ({erro}). Resolva isso antes "
                             "de gerar a versão, ou use --sem-enviar.")

    print("1/6  Testes")
    if rodar([sys.executable, "-W", "ignore", "-m", "unittest", "discover", "-s", "testes", "-t", "."],
             capture_output=True).returncode:
        raise SystemExit("Os testes falharam. Nada foi alterado. Rode os testes para ver o erro.")

    original_versao = open(ARQ_VERSAO, encoding="utf-8").read()
    original_historico = open(ARQ_HISTORICO, encoding="utf-8").read()
    atual = versao_atual(original_versao)
    nova = proxima_versao(atual, a.tipo)
    if f"v{nova}" in git("tag", capturar=True).split():
        raise SystemExit(f"A etiqueta v{nova} já existe.")
    print(f"2/6  Versão {atual} -> {nova}")
    try:
        with open(ARQ_VERSAO, "w", encoding="utf-8") as f:
            f.write(PADRAO.sub(f'VERSAO = "{nova}"', original_versao, count=1))
        with open(ARQ_HISTORICO, "w", encoding="utf-8") as f:
            f.write(anotar_historico(original_historico, nova, a.tipo, descricao, date.today()))
        print("3/6  Empacotando (leva cerca de um minuto)")
        app, dmg = empacotar(nova)
        hash_dmg, _ = assinaturas.gravar_assinatura(dmg)
        assinaturas.registrar_na_lista(os.path.basename(dmg), hash_dmg)
        print(f"5/6  Hash do instalador: sha256={hash_dmg}")
        print("6/6  Registrando no git")
        git("add", "-A")
        mensagem = f"Versão {nova}: {descricao}" + (f"\n\n{a.rodape}" if a.rodape else "")
        git("commit", "-q", "-m", mensagem)
        git("tag", "-a", f"v{nova}", "-m", f"Versão {nova}: {descricao}")
    except BaseException as erro:
        with open(ARQ_VERSAO, "w", encoding="utf-8") as f:
            f.write(original_versao)
        with open(ARQ_HISTORICO, "w", encoding="utf-8") as f:
            f.write(original_historico)
        raise SystemExit(f"Falhou: {erro}\nO número da versão voltou a {atual}.")
    if not a.sem_enviar:
        try:
            git("push", "origin", "HEAD", f"v{nova}")
            print("7/7  Publicando o instalador e o hash no GitHub")
            assinaturas.publicar(nova, descricao)
            print(f"     publicado em releases/tag/v{nova}")
        except RuntimeError as erro:
            print(f"AVISO: a versão foi criada, mas o envio ao GitHub não terminou ({erro}).")
    print(f"\nVersão {nova} pronta.\n  aplicativo: {os.path.relpath(app, RAIZ)}\n  instalador: {os.path.relpath(dmg, RAIZ)}"
          f"\n  sha256:     {hash_dmg}")


if __name__ == "__main__":
    main()
