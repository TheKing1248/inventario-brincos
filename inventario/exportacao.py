"""Pacote de dados do rebanho, para levar a outro sistema.

Um .zip com planilhas CSV simples, que abrem no Excel e que qualquer sistema consegue ler:

    animais.csv   um perfil por linha: brincos, marca de fogo, sexo, categoria, nascimento, idade, fazenda
    manejos.csv   um manejo de um animal por linha, com a data, o produto, a dose e o motivo
    iatf.csv      uma linha por animal e IATF, com a data de cada etapa (D0, D8, D10)
    SHA256SUMS.txt  o código de verificação de cada planilha

As três planilhas se ligam pela coluna "animal". O pacote é relido e conferido antes de tomar o nome final.
"""

import csv
import hashlib
import io
import logging
import os
import zipfile
from datetime import date

from inventario import idade
from inventario import manejo as M
from inventario import rebanho as R
from inventario.armazenamento.planilhas import _sem_formula
from inventario.identificacao import decompor_visual

log = logging.getLogger("inventario.app")

SOMAS = "SHA256SUMS.txt"
QUEM = ("animal", "chip", "brinco", "cor do brinco", "marca de fogo")
PERFIL = ("sexo", "categoria", "nascimento", "idade", "idade em meses", "raça", "pelagem", "nome", "origem", "fazenda",
          "pasto", "lote", "número no Fertili", "situação", "observação", *(R.ROTULOS[c] for c in R.SO_NA_FICHA))
MANEJOS = ("data", "manejo", "nome", "protocolo", "etapa", "resultado", "produto", "dose", "motivo", "sêmen", "inseminador",
           "observação")


def _data(iso):
    return f"{date.fromisoformat(iso[:10]):%d/%m/%Y}" if iso else ""


def _quem(a):
    cor, numero = decompor_visual(a["visual"]) if a["visual"] else ("", "")
    return a["id"], a["chip"] or "", numero, cor, a["marca_fogo"]


def tabelas(banco):
    """{nome do arquivo: (cabeçalho, linhas)}"""
    animais = R.buscar_animais(banco, situacao=None)[::-1]
    perfis, manejos, inseminacoes = [], [], []
    for a in animais:
        meses = idade.meses(a["nascimento"])
        perfis.append((*_quem(a), R.SEXOS.get(a["sexo"], ""), a["categoria"], a["nascimento"],
                       idade.por_extenso(a["nascimento"]), "" if meses is None else meses, a["raca"], a["pelagem"],
                       a["nome"], a["origem"], a["fazenda"] or "", a["pasto"], a["lote"], a["numero_fertili"], a["situacao"], a["observacao"],
                       *(a[c] or "" for c in R.SO_NA_FICHA)))
        for m in reversed(M.do_animal(banco, a["id"])):
            manejos.append((*_quem(a), _data(m["data"]), M.TIPOS[m["tipo"]], m["nome"], m["protocolo"] or "",
                            f"D{m['dia']}" if m["dia"] is not None else "", M.valor_por_extenso(m["tipo"], m["valor"]), m["produto"], m["dose"], m["motivo"],
                            m["semen"], m["inseminador"], m["observacao"]))
        inseminacoes += [(a, i) for i in reversed(M.iatf_do_animal(banco, a["id"]))]
    dias = sorted({d for _a, i in inseminacoes for d, _data_feita in i["etapas"]})
    return {"animais.csv": (QUEM + PERFIL, perfis), "manejos.csv": (QUEM + MANEJOS, manejos),
            "iatf.csv": (QUEM + ("protocolo", *(f"D{d}" for d in dias)),
                         [(*_quem(a), i["nome"], *(_data(dict(i["etapas"]).get(d, "")) for d in dias))
                          for a, i in inseminacoes])}


def _csv(cabecalho, linhas):
    texto = io.StringIO(newline="")
    w = csv.writer(texto, delimiter=";")
    w.writerow(cabecalho)
    w.writerows([_sem_formula(v) for v in linha] for linha in linhas)
    return texto.getvalue().encode("utf-8-sig")


def conferir(caminho):
    """Relê o pacote e confere cada planilha com o código dela. Devolve os nomes; ValueError se não bater."""
    with zipfile.ZipFile(caminho) as z:
        esperados = dict(reversed(l.split("  ", 1)) for l in z.read(SOMAS).decode().splitlines())
        if set(z.namelist()) != {SOMAS, *esperados}:
            raise ValueError("O pacote está incompleto.")
        for nome, soma in esperados.items():
            if hashlib.sha256(z.read(nome)).hexdigest() != soma:
                raise ValueError(f"{nome} não confere com o código de verificação.")
    return list(esperados)


def exportar(banco, caminho):
    """Grava o pacote e o confere. Devolve (animais, manejos)."""
    dados = tabelas(banco)
    arquivos = {nome: _csv(*t) for nome, t in dados.items()}
    somas = "".join(f"{hashlib.sha256(b).hexdigest()}  {nome}\n" for nome, b in arquivos.items())
    provisorio = caminho + ".parcial"
    try:
        with zipfile.ZipFile(provisorio, "w", zipfile.ZIP_DEFLATED) as z:
            for nome, conteudo in {**arquivos, SOMAS: somas.encode()}.items():
                z.writestr(nome, conteudo)
        conferir(provisorio)
        os.replace(provisorio, caminho)
    finally:
        if os.path.exists(provisorio):
            os.remove(provisorio)
    totais = len(dados["animais.csv"][1]), len(dados["manejos.csv"][1])
    log.info("Pacote do rebanho salvo em %s: %d animal(is), %d manejo(s)", caminho, *totais)
    return totais
