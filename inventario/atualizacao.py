"""Atualização do programa pelo GitHub, como no aplicativo do celular.

A cada versão, o GitHub monta o aplicativo do Mac, calcula o SHA-256 dele e publica os dois numa página de
versão (Releases), com um arquivo versao.json. O programa lê esse arquivo uma vez por dia. Se há versão
nova, baixa o pacote, confere o tamanho e o SHA-256, abre-o numa pasta à parte, confere que é mesmo o
Inventário de Brincos na versão anunciada e só então troca o aplicativo instalado e reabre.

Os dados não são tocados: ficam em ~/Library/Application Support, fora do aplicativo. A versão anterior
fica guardada até a nova abrir, e volta ao lugar se a troca falhar.

Só o aplicativo empacotado do macOS se troca sozinho. Quem roda pelo código (Windows, Linux) só é avisado.
"""

import hashlib
import json
import logging
import os
import platform
import plistlib
import re
import shlex
import shutil
import subprocess
import sys

from inventario import VERSAO, caminhos
from inventario.armazenamento.esquema import VERSAO_DO_ESQUEMA

log = logging.getLogger(__name__)

REPOSITORIO = "https://github.com/TheKing1248/inventario-brincos"
ENDERECO = f"{REPOSITORIO}/releases/latest/download/versao.json"
PACOTES = f"{REPOSITORIO}/releases/download/"       # só daqui se baixa
IDENTIFICADOR = "br.inventario.brincos"
ARQUIVO_APP = "Inventario de Brincos.app"
TAMANHO_MAXIMO = 400 * 1024 * 1024
HORAS_ENTRE_BUSCAS = 24
CURL = "/usr/bin/curl"


class ErroAtualizacao(Exception):
    """A mensagem é para o usuário."""


def numero(versao):
    """"3.0.1" → (3, 0, 1), para comparar."""
    if not re.fullmatch(r"\d+(\.\d+){0,3}", versao or ""):
        raise ErroAtualizacao(f"Número de versão estranho: {versao!r}")
    return tuple(int(p) for p in versao.split("."))


def ler(texto):
    """Confere o versao.json publicado e devolve o que interessa. Lança ErroAtualizacao se não serve."""
    try:
        d = json.loads(texto)
        info = {"versao": str(d["versao"]), "arquivo": str(d["arquivo"]), "sha256": str(d["sha256"]).lower(),
                "tamanho": int(d["tamanho"]), "arquitetura": str(d.get("arquitetura", "")),
                "esquema": int(d.get("esquema", 0)), "novidades": [str(n) for n in d.get("novidades", [])][:8]}
    except (ValueError, KeyError, TypeError) as e:
        raise ErroAtualizacao("O aviso de versão nova veio ilegível.") from e
    numero(info["versao"])
    if not info["arquivo"].startswith(PACOTES) or not info["arquivo"].endswith(".zip"):
        raise ErroAtualizacao("O aviso de versão nova aponta para fora do GitHub do programa.")
    if not re.fullmatch(r"[0-9a-f]{64}", info["sha256"]) or not 0 < info["tamanho"] <= TAMANHO_MAXIMO:
        raise ErroAtualizacao("O aviso de versão nova veio incompleto.")
    return info


def e_nova(info, atual=VERSAO):
    return numero(info["versao"]) > numero(atual)


def troca_sozinho():
    """Só o aplicativo empacotado do macOS sabe se trocar."""
    return caminhos.EMPACOTADO and sys.platform == "darwin"


def impedimento(info, maquina=None, esquema=VERSAO_DO_ESQUEMA, sozinho=None):
    """Por que esta versão não pode ser instalada daqui, ou "" se pode."""
    if not (troca_sozinho() if sozinho is None else sozinho):
        return "Este programa roda pelo código. Para atualizar, baixe a versão nova do GitHub."
    maquina = maquina or platform.machine()
    if info["arquitetura"] and info["arquitetura"] != maquina:
        return f"A versão publicada é para Mac {info['arquitetura']}, e este é {maquina}."
    if info["esquema"] and info["esquema"] < esquema:
        return "A versão publicada usa um banco de dados mais antigo que o deste computador."
    return ""


# ------------------------- rede -------------------------
def _buscar(endereco, destino=None, limite_s=30):
    """Baixa por HTTPS. No Mac usa o curl do sistema, que confia nos certificados do próprio macOS."""
    if os.path.exists(CURL):
        comando = [CURL, "-fsSL", "--proto", "=https", "--proto-redir", "=https", "--max-time", str(limite_s),
                   "--max-filesize", str(TAMANHO_MAXIMO), endereco]
        r = subprocess.run(comando + (["-o", destino] if destino else []), capture_output=True)
        if r.returncode:
            raise ErroAtualizacao("Sem resposta do GitHub. Confira a internet e tente de novo.")
        return r.stdout
    import urllib.request
    try:
        with urllib.request.urlopen(endereco, timeout=limite_s) as resposta:
            if destino is None:
                return resposta.read(1024 * 1024)
            with open(destino, "wb") as f:
                shutil.copyfileobj(resposta, f)
    except OSError as e:
        raise ErroAtualizacao("Sem resposta do GitHub. Confira a internet e tente de novo.") from e
    return b""


def procurar(buscar=_buscar):
    """A versão publicada, já conferida. Lança ErroAtualizacao."""
    return ler(buscar(ENDERECO).decode("utf-8", "replace"))


def pasta_de_trabalho():
    return os.path.join(caminhos.PASTA_DADOS, "atualizacao")


def sha256_do_arquivo(caminho):
    resumo = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1024 * 1024), b""):
            resumo.update(bloco)
    return resumo.hexdigest()


def baixar(info, buscar=_buscar):
    """Baixa o pacote e confere tamanho e SHA-256. Devolve o caminho. O arquivo que não confere é apagado."""
    pasta = pasta_de_trabalho()
    shutil.rmtree(os.path.join(pasta, "novo"), ignore_errors=True)
    os.makedirs(pasta, exist_ok=True)
    destino = os.path.join(pasta, "pacote.zip")
    if os.path.exists(destino):
        os.remove(destino)
    buscar(info["arquivo"], destino, 900)
    try:
        if os.path.getsize(destino) != info["tamanho"] or sha256_do_arquivo(destino) != info["sha256"]:
            raise ErroAtualizacao("O arquivo baixado não é igual ao publicado. Nada foi trocado. Tente de novo.")
    except OSError as e:
        raise ErroAtualizacao("O download não terminou. Tente de novo.") from e
    except ErroAtualizacao:
        os.remove(destino)
        raise
    return destino


def abrir_pacote(pacote, info, extrair=None, perguntar_versao=None):
    """Abre o pacote numa pasta à parte e confere que é o programa, na versão anunciada. Devolve o .app novo."""
    pasta = os.path.join(pasta_de_trabalho(), "novo")
    shutil.rmtree(pasta, ignore_errors=True)
    os.makedirs(pasta)
    (extrair or _extrair)(pacote, pasta)
    app = os.path.join(pasta, ARQUIVO_APP)
    try:
        with open(os.path.join(app, "Contents", "Info.plist"), "rb") as f:
            ficha = plistlib.load(f)
    except (OSError, ValueError) as e:
        raise ErroAtualizacao("O pacote baixado não traz o programa. Nada foi trocado.") from e
    if ficha.get("CFBundleIdentifier") != IDENTIFICADOR or ficha.get("CFBundleShortVersionString") != info["versao"]:
        raise ErroAtualizacao("O pacote baixado é de outro programa ou de outra versão. Nada foi trocado.")
    if (perguntar_versao or _perguntar_versao)(app) != info["versao"]:
        raise ErroAtualizacao("A versão nova não abriu neste Mac. Nada foi trocado.")
    return app


def _extrair(pacote, pasta):
    if subprocess.run(["/usr/bin/ditto", "-x", "-k", pacote, pasta], capture_output=True).returncode:
        raise ErroAtualizacao("O pacote baixado não abriu. Nada foi trocado.")


def _perguntar_versao(app):
    executavel = os.path.join(app, "Contents", "MacOS", os.path.splitext(ARQUIVO_APP)[0])
    try:
        r = subprocess.run([executavel, "--versao"], capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return r.stdout.strip() if r.returncode == 0 else ""


# ------------------------- troca -------------------------
def aplicativo_instalado(executavel=None):
    """O .app de onde este programa está rodando, ou None."""
    caminho = os.path.realpath(executavel or sys.executable)
    while caminho != os.path.dirname(caminho):
        if caminho.endswith(".app"):
            return caminho
        caminho = os.path.dirname(caminho)
    return None


def roteiro_da_troca(novo, instalado, pid):
    """O roteiro que espera o programa fechar, troca o aplicativo e o reabre. Se a troca falhar, o anterior volta."""
    pasta = pasta_de_trabalho()
    q = shlex.quote
    return f"""#!/bin/sh
# Gerado pelo Inventário de Brincos para se atualizar. Pode ser apagado.
NOVO={q(novo)}; INSTALADO={q(instalado)}; ANTERIOR={q(os.path.join(pasta, "anterior.app"))}
exec >> {q(os.path.join(pasta, "troca.log"))} 2>&1
echo "--- $(date) troca para $NOVO"
n=0
while kill -0 {int(pid)} 2>/dev/null; do
  n=$((n+1)); [ $n -gt 3000 ] && echo "o programa não fechou; nada trocado" && exit 1
  sleep 0.2
done
rm -rf "$ANTERIOR"
if mv "$INSTALADO" "$ANTERIOR" && mv "$NOVO" "$INSTALADO"; then
  echo "trocado"
else
  echo "a troca falhou; devolvendo o anterior"
  [ -d "$INSTALADO" ] || mv "$ANTERIOR" "$INSTALADO"
fi
/usr/bin/open "$INSTALADO"
"""


def preparar_troca(novo, instalado=None, pid=None, iniciar=None):
    """Deixa a troca armada: ela acontece quando este programa fechar. Lança ErroAtualizacao se não dá."""
    instalado = instalado or aplicativo_instalado()
    if not instalado or not os.path.isdir(novo):
        raise ErroAtualizacao("Não achei o aplicativo instalado para trocar.")
    if not os.access(os.path.dirname(instalado), os.W_OK) or not os.access(instalado, os.W_OK):
        raise ErroAtualizacao(f"Sem permissão para trocar o aplicativo em {os.path.dirname(instalado)}.")
    roteiro = os.path.join(pasta_de_trabalho(), "trocar.sh")
    with open(roteiro, "w", encoding="utf-8") as f:
        f.write(roteiro_da_troca(novo, instalado, pid or os.getpid()))
    os.chmod(roteiro, 0o700)
    (iniciar or _iniciar)(roteiro)
    log.info("Troca armada: %s toma o lugar de %s quando o programa fechar", novo, instalado)


def _iniciar(roteiro):
    subprocess.Popen(["/bin/sh", roteiro], start_new_session=True, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def limpar_depois_de_atualizar():
    """A versão nova abriu: o pacote e a versão anterior guardada não servem mais."""
    pasta = pasta_de_trabalho()
    for nome in ("anterior.app", "novo", "pacote.zip", "trocar.sh"):
        caminho = os.path.join(pasta, nome)
        try:
            shutil.rmtree(caminho) if os.path.isdir(caminho) else os.remove(caminho)
        except OSError:
            pass
