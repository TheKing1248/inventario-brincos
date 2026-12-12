"""Hash SHA-256 ("assinatura") de cada instalador .dmg e publicação no GitHub.

Para cada versão ficam três registros do mesmo hash:
    versoes/<instalador>.dmg.sha256   arquivo ao lado do instalador (vai junto para o GitHub)
    SHA256SUMS.txt                    lista de todas as versões, guardada no repositório
    página da versão no GitHub        o hash aparece no texto, e o .dmg e o .sha256 ficam anexados

O hash prova que o arquivo não mudou desde que foi gerado (download incompleto, arquivo trocado
ou estragado). Não é a assinatura de desenvolvedor da Apple: essa exige conta paga.

Uso:
    .venv/bin/python ferramentas/assinaturas.py conferir versoes/Inventario-de-Brincos-1.4.0.dmg
    .venv/bin/python ferramentas/assinaturas.py publicar 1.3.1 [1.3.0 ...]    (versões já geradas)
"""

import hashlib
import os
import re
import shutil
import subprocess
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTA_VERSOES = os.path.join(RAIZ, "versoes")
ARQ_LISTA = os.path.join(RAIZ, "SHA256SUMS.txt")
ARQ_HISTORICO = os.path.join(RAIZ, "VERSOES.md")
_LINHA = re.compile(r"^([0-9a-f]{64})  (\S.*)$")


def nome_do_dmg(versao):
    return f"Inventario-de-Brincos-{versao}.dmg"


def sha256_do_arquivo(caminho):
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloco)
    return h.hexdigest()


def gravar_assinatura(dmg):
    """Cria <dmg>.sha256 no formato do comando shasum ("hash  nome"). Devolve (hash, caminho)."""
    valor = sha256_do_arquivo(dmg)
    destino = dmg + ".sha256"
    with open(destino, "w", encoding="utf-8") as f:
        f.write(f"{valor}  {os.path.basename(dmg)}\n")
    return valor, destino


def ler_lista(texto):
    """Texto de SHA256SUMS.txt -> {nome do arquivo: hash}. Linhas fora do formato são ignoradas."""
    achados = {}
    for linha in texto.splitlines():
        m = _LINHA.match(linha.strip())
        if m:
            achados[m.group(2)] = m.group(1)
    return achados


def _ordem(nome):
    return [int(n) for n in re.findall(r"\d+", nome)]


def registrar_na_lista(nome, valor, caminho=None):
    """Põe (ou corrige) a linha do arquivo em SHA256SUMS.txt, em ordem de versão."""
    caminho = caminho or ARQ_LISTA
    atual = ler_lista(open(caminho, encoding="utf-8").read()) if os.path.exists(caminho) else {}
    atual[nome] = valor
    with open(caminho, "w", encoding="utf-8") as f:
        for n in sorted(atual, key=_ordem):
            f.write(f"{atual[n]}  {n}\n")


def conferir(dmg, lista=None):
    """Compara o hash do arquivo com o .sha256 ao lado e com SHA256SUMS.txt.

    Devolve (tudo_certo, [linhas explicando]). Sem nenhum registro para comparar, não está certo."""
    nome = os.path.basename(dmg)
    valor = sha256_do_arquivo(dmg)
    linhas, certo, comparou = [f"{nome}", f"  hash do arquivo:  {valor}"], True, False
    ao_lado = dmg + ".sha256"
    fontes = []
    if os.path.exists(ao_lado):
        fontes.append((os.path.basename(ao_lado), ler_lista(open(ao_lado, encoding="utf-8").read()).get(nome)))
    lista = lista or ARQ_LISTA
    if os.path.exists(lista):
        fontes.append((os.path.basename(lista), ler_lista(open(lista, encoding="utf-8").read()).get(nome)))
    for origem, esperado in fontes:
        if esperado is None:
            linhas.append(f"  {origem}: não tem registro deste arquivo")
            continue
        comparou = True
        igual = esperado == valor
        certo = certo and igual
        linhas.append(f"  {origem}: {'confere' if igual else 'NÃO CONFERE (esperado ' + esperado + ')'}")
    if not comparou:
        linhas.append("  nenhum registro para comparar")
    return certo and comparou, linhas


def descricao_da_versao(versao, texto=None):
    """O que VERSOES.md diz sobre a versão (texto entre o título dela e o próximo título)."""
    texto = open(ARQ_HISTORICO, encoding="utf-8").read() if texto is None else texto
    m = re.search(rf"^## {re.escape(versao)} \(.*?\)\s*\n(.*?)(?=^## |\Z)", texto, re.M | re.S)
    return m.group(1).strip() if m else ""


def notas_da_versao(versao, valor, descricao):
    nome = nome_do_dmg(versao)
    return (f"{descricao}\n\n"
            f"**Instalador:** `{nome}` (macOS, chip Apple)\n\n"
            f"**SHA-256:** `{valor}`\n\n"
            f"Para conferir depois de baixar, na pasta onde o arquivo está:\n\n"
            f"```\nshasum -a 256 -c {nome}.sha256\n```\n")


def achar_gh():
    return shutil.which("gh") or next((c for c in (os.path.expanduser("~/.local/bin/gh"), "/opt/homebrew/bin/gh",
                                                   "/usr/local/bin/gh") if os.path.exists(c)), None)


def publicar(versao, descricao=None):
    """Cria (ou completa) a página da versão no GitHub, com o .dmg e o .sha256 anexados.

    Devolve o hash publicado. Erros viram RuntimeError com a explicação."""
    gh = achar_gh()
    if not gh:
        raise RuntimeError("o GitHub CLI (gh) não está instalado")
    dmg = os.path.join(PASTA_VERSOES, nome_do_dmg(versao))
    if not os.path.exists(dmg):
        raise RuntimeError(f"não achei {os.path.relpath(dmg, RAIZ)}")
    valor, assinatura = gravar_assinatura(dmg)
    notas = notas_da_versao(versao, valor, descricao or descricao_da_versao(versao) or f"Versão {versao}")
    etiqueta = f"v{versao}"

    def gh_rodar(*args):
        return subprocess.run([gh, *args], cwd=RAIZ, capture_output=True, text=True)
    if gh_rodar("release", "view", etiqueta).returncode == 0:
        r = gh_rodar("release", "upload", etiqueta, dmg, assinatura, "--clobber")
        if r.returncode == 0:
            r = gh_rodar("release", "edit", etiqueta, "--notes", notas)
    else:
        r = gh_rodar("release", "create", etiqueta, dmg, assinatura, "--verify-tag",
                     "--title", f"Inventário de Brincos {versao}", "--notes", notas)
    if r.returncode:
        raise RuntimeError(r.stderr.strip() or "o gh recusou a publicação")
    return valor


def main(args):
    if len(args) >= 2 and args[0] == "conferir":
        tudo = True
        for dmg in args[1:]:
            certo, linhas = conferir(dmg)
            print("\n".join(linhas))
            tudo = tudo and certo
        print("\nTudo confere." if tudo else "\nATENÇÃO: há arquivo que não confere ou sem registro.")
        return 0 if tudo else 1
    if len(args) >= 2 and args[0] == "publicar":
        for versao in args[1:]:
            valor = publicar(versao)
            registrar_na_lista(nome_do_dmg(versao), valor)
            print(f"{versao}: publicada  sha256={valor}")
        print("SHA256SUMS.txt atualizado: falta registrar essa mudança no git.")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
