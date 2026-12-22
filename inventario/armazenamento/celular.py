"""Importa o arquivo que o aplicativo Android (repositório app-bastao) gera para o computador.

É uma planilha CSV com uma linha por leitura. Além do que o cadastro já aceitava (número visual,
descrição, lote, local e observação), traz a data de cada leitura, o tipo do chip e a linha original
do bastão, com o código de verificação. O formato está em docs/INTEGRACAO_COM_O_CELULAR.md.

Regras:
    - brinco que não existe entra no estoque; a situação de um brinco já cadastrado não muda;
    - campo vazio no celular nunca apaga o que está no computador;
    - se os dois lados têm valores diferentes, fica o mais recente;
    - importar o mesmo arquivo de novo, ou um mais novo que repete leituras antigas, não duplica nada;
    - linha cujo código de verificação não confere é ignorada.
"""

import csv
import logging
from datetime import datetime

from inventario import estoque
from inventario.bastao.protocolo import extrair_tag, problema_da_linha

log = logging.getLogger("inventario.app")

CAMPOS = ("numero_visual", "descricao", "lote", "local", "observacao")
COLUNAS_OBRIGATORIAS = {"chip", "lido_em", "alterado_em", "linha_do_bastao"}
PREFIXO_DA_SESSAO = "Celular: "


def e_do_celular(cabecalho):
    """True se estas são as colunas do arquivo gerado pelo aplicativo Android."""
    return COLUNAS_OBRIGATORIAS <= set(cabecalho)


def importar(banco, caminho):
    """Importa o arquivo. Devolve (brincos no arquivo, linhas ignoradas). Tudo ou nada."""
    with open(caminho, encoding="utf-8-sig", newline="") as f:
        linhas = list(csv.DictReader(f, delimiter=";"))
    boas, ignoradas = [], 0
    for linha in linhas:
        leitura = _ler_linha(linha)
        if leitura:
            boas.append(leitura)
        else:
            ignoradas += 1
            log.warning("Linha do celular ignorada: %r", linha)

    with banco.transacao():
        boas.sort(key=lambda l: l["lido_em"])
        situacao = _atualizar_cadastros(banco, boas)
        novas = {}                            # lote -> leituras que o banco ainda não tem
        for leitura in boas:
            resultado = situacao[leitura["tag"]]
            if resultado == estoque.ADICIONADO:       # as próximas leituras do mesmo brinco já o encontram
                situacao[leitura["tag"]] = estoque.JA_NO_ESTOQUE
            if not _ja_importada(banco, leitura):
                novas.setdefault(leitura["campos"]["lote"], []).append((leitura, resultado))
        for lote, leituras in novas.items():
            _gravar_sessao(banco, lote, leituras)
    log.info("Importado do celular %s: %d leitura(s), %d nova(s), %d ignorada(s)", caminho, len(boas),
             sum(len(l) for l in novas.values()), ignoradas)
    return len({l["tag"] for l in boas}), ignoradas


def _ler_linha(linha):
    """A linha pronta para gravar, ou None se ela não é confiável."""
    tag = extrair_tag(linha["chip"] or "")
    bruto = linha["linha_do_bastao"] or ""
    if not tag or (bruto and (problema_da_linha(bruto) or extrair_tag(bruto) != tag)):
        return None
    if not _data_valida(linha["lido_em"]) or not _data_valida(linha["alterado_em"]):
        return None
    return {"tag": tag, "bruto": bruto, "lido_em": linha["lido_em"], "alterado_em": linha["alterado_em"],
            "tipo_chip": linha.get("tipo_chip") or "",
            "campos": {c: _texto(linha.get(c)) for c in CAMPOS}}


def _data_valida(texto):
    try:
        # comparar com o próprio texto garante o formato exato: as datas são comparadas como texto
        return datetime.strptime(texto or "", "%Y-%m-%d %H:%M:%S").strftime("%Y-%m-%d %H:%M:%S") == texto
    except ValueError:
        return False


def _texto(valor):
    """Tira o apóstrofo que o aplicativo põe para o Excel não ler o texto como fórmula."""
    valor = (valor or "").strip()
    return valor[1:] if valor[:1] == "'" and valor[1:2] in ("=", "+", "-", "@") else valor


def _atualizar_cadastros(banco, leituras):
    """Cadastra os brincos ou completa o cadastro deles. Devolve {tag: resultado da leitura}.

    Um brinco lido em mais de um lote fica com os dados da leitura mais recente."""
    brincos = {}
    for l in leituras:
        campos, alterado_em = brincos.get(l["tag"], ({}, ""))
        brincos[l["tag"]] = ({**campos, **{c: v for c, v in l["campos"].items() if v}},
                             max(alterado_em, l["alterado_em"]))
    situacao = {}
    for tag, (campos, alterado_em) in brincos.items():
        atual = banco.brinco(tag)
        if atual is None:
            banco.salvar_brinco(tag, **campos)
            situacao[tag] = estoque.ADICIONADO
            continue
        celular_mais_novo = alterado_em > atual["atualizado_em"]
        mudancas = {c: v for c, v in campos.items() if v != atual[c] and (celular_mais_novo or not atual[c])}
        if mudancas:
            banco.salvar_brinco(tag, **mudancas)
        situacao[tag] = estoque.JA_NO_ESTOQUE if atual["status"] == "ativo" else estoque.INATIVO
    return situacao


def _ja_importada(banco, leitura):
    return banco.con.execute("SELECT 1 FROM leituras WHERE tag=? AND lido_em=? AND bruto=? LIMIT 1",
                             (leitura["tag"], leitura["lido_em"], leitura["bruto"])).fetchone() is not None


def _gravar_sessao(banco, lote, leituras):
    """Uma sessão de Entrada já fechada por lote, com as datas em que o celular leu."""
    cur = banco.con.execute(
        "INSERT INTO sessoes (nome, modo, inicio, fim) VALUES (?, 'entrada', ?, ?)",
        (PREFIXO_DA_SESSAO + (lote or "sem lote"), leituras[0][0]["lido_em"], leituras[-1][0]["lido_em"]))
    banco.con.executemany(
        "INSERT INTO leituras (sessao_id, tag, tipo_chip, lido_em, bruto, resultado) VALUES (?, ?, ?, ?, ?, ?)",
        [(cur.lastrowid, l["tag"], l["tipo_chip"], l["lido_em"], l["bruto"], resultado) for l, resultado in leituras])
