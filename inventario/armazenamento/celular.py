"""Troca de dados com o aplicativo Android (repositório app-bastao), que é a extensão deste programa no campo.

    exportar_rebanho()   leva fazendas e animais para o celular, para contar e consultar no curral
    importar()           traz do celular as leituras, as informações extras e as contagens finalizadas

Os dois arquivos são JSON. O formato está em docs/INTEGRACAO_COM_O_CELULAR.md. A versão 0.3 do
aplicativo gerava um CSV só com as leituras, que continua aceito.

Regras das leituras:
    - brinco que não existe entra no estoque; a situação de um brinco já cadastrado não muda;
    - campo vazio no celular nunca apaga o que está no computador;
    - se os dois lados têm valores diferentes, fica o mais recente;
    - linha cujo código de verificação não confere é ignorada.

Regras das contagens:
    - o resultado de cada leitura e a lista de quem faltou são os do dia da contagem, como no celular;
    - o animal é achado pelo brinco ou pela marca de fogo, e não pelo número interno, que muda de um
      computador para outro;
    - a contagem aparece em "Contagens anteriores", já finalizada.

Importar o mesmo arquivo de novo, ou um mais novo que repete dados antigos, não duplica nada.
"""

import csv
import io
import json
import logging
from datetime import datetime

from inventario import contagem as C
from inventario import estoque
from inventario import rebanho as R
from inventario.arquivos import gravar_json_atomico
from inventario.bastao.protocolo import extrair_tag, problema_da_linha

log = logging.getLogger("inventario.app")

CAMPOS = ("numero_visual", "descricao", "lote", "local", "observacao")
COLUNAS_OBRIGATORIAS = {"chip", "lido_em", "alterado_em", "linha_do_bastao"}
PREFIXO_DA_SESSAO = "Celular: "

FORMATO_IDA, FORMATO_VOLTA, VERSAO = "rebanho-para-o-celular", "celular-para-o-computador", 1
CAMPOS_DO_ANIMAL = ("chip", "visual", "marca_fogo", "nome", "sexo", "categoria", "raca", "fazenda_id", "lote",
                    "pasto", "situacao")


class ErroCelular(ValueError):
    """Arquivo recusado; a mensagem é para o usuário."""


def e_do_celular(cabecalho):
    """True se estas são as colunas da planilha gerada pela versão 0.3 do aplicativo."""
    return COLUNAS_OBRIGATORIAS <= set(cabecalho)


# ------------------------- computador -> celular -------------------------
def exportar_rebanho(banco, caminho):
    """Grava as fazendas e os animais num arquivo para o celular. Devolve quantos animais foram."""
    animais = R.buscar_animais(banco, situacao=None)
    gravar_json_atomico(caminho, {
        "formato": FORMATO_IDA, "versao": VERSAO, "gerado_em": f"{datetime.now():%Y-%m-%d %H:%M:%S}",
        "fazendas": [{"id": f["id"], "nome": f["nome"]} for f in R.listar_fazendas(banco)],
        "animais": [{"id": a["id"], **{c: a[c] or "" for c in CAMPOS_DO_ANIMAL}} for a in animais]})
    log.info("Rebanho exportado para o celular: %s, %d animal(is)", caminho, len(animais))
    return len(animais)


# ------------------------- celular -> computador -------------------------
def importar(banco, caminho):
    """Importa o arquivo. Tudo ou nada. Devolve {brincos, contagens, ignoradas}; `contagens` são as novas."""
    linhas, contagens = _abrir(caminho)
    boas, ignoradas = [], 0
    for linha in linhas:
        leitura = _ler_linha(linha)
        if leitura:
            boas.append(leitura)
        else:
            ignoradas += 1
            log.warning("Linha do celular ignorada: %r", linha)
    with banco.transacao():
        _importar_leituras(banco, boas)
        novas = 0
        for c in contagens:
            nova, ruins = _importar_contagem(banco, c)
            novas += nova
            ignoradas += ruins
    log.info("Importado do celular %s: %d leitura(s), %d contagem(ns) nova(s), %d linha(s) ignorada(s)",
             caminho, len(boas), novas, ignoradas)
    return {"brincos": len({l["tag"] for l in boas}), "contagens": novas, "ignoradas": ignoradas}


def _abrir(caminho):
    """(leituras, contagens) do arquivo, como dicionários."""
    with open(caminho, encoding="utf-8-sig", newline="") as f:
        texto = f.read()
    if not texto.lstrip().startswith("{"):
        linhas = csv.DictReader(io.StringIO(texto), delimiter=";")
        if not e_do_celular(linhas.fieldnames or ()):
            raise ErroCelular("Este arquivo não veio do aplicativo do celular.")
        return list(linhas), []
    try:
        dados = json.loads(texto)
    except ValueError as e:
        raise ErroCelular("O arquivo chegou incompleto. Envie de novo do celular.") from e
    if dados.get("formato") == FORMATO_IDA:
        raise ErroCelular("Este é o arquivo que vai para o celular, não o que vem dele.")
    if dados.get("formato") != FORMATO_VOLTA:
        raise ErroCelular("Este arquivo não veio do aplicativo do celular.")
    if dados.get("versao") != VERSAO:
        raise ErroCelular("O aplicativo do celular é mais novo que este programa. Atualize o programa.")
    return dados["leituras"], dados["contagens"]


def _importar_leituras(banco, boas):
    boas.sort(key=lambda l: l["lido_em"])
    situacao = _atualizar_cadastros(banco, boas)
    novas = {}                                # lote -> leituras que o banco ainda não tem
    for leitura in boas:
        resultado = situacao[leitura["tag"]]
        if resultado == estoque.ADICIONADO:       # as próximas leituras do mesmo brinco já o encontram
            situacao[leitura["tag"]] = estoque.JA_NO_ESTOQUE
        if not _ja_importada(banco, leitura):
            novas.setdefault(leitura["campos"]["lote"], []).append((leitura, resultado))
    for lote, leituras in novas.items():
        _gravar_sessao(banco, lote, leituras)


def _ler_linha(linha):
    """A linha pronta para gravar, ou None se ela não é confiável."""
    tag = extrair_tag(linha.get("chip") or "")
    bruto = linha.get("linha_do_bastao") or ""
    if not tag or (bruto and (problema_da_linha(bruto) or extrair_tag(bruto) != tag)):
        return None
    if not _data_valida(linha.get("lido_em")) or not _data_valida(linha.get("alterado_em")):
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


def _importar_contagem(banco, c):
    """Grava uma contagem feita no celular. Devolve (1 se é nova, linhas ignoradas)."""
    nome, lote = _limpo(c.get("nome")) or C.nome_sugerido(), _limpo(c.get("lote"))
    inicio, fim = c.get("inicio"), c.get("fim")
    if not _data_valida(inicio) or not _data_valida(fim):
        raise ErroCelular(f"A contagem “{nome}” chegou sem data. Envie de novo do celular.")
    fazenda = banco.con.execute("SELECT id, nome FROM fazendas WHERE nome=? COLLATE NOCASE",
                                (_limpo(c.get("fazenda")),)).fetchone()
    if fazenda is None:
        raise ErroCelular(f"A contagem “{nome}” é da fazenda “{_limpo(c.get('fazenda'))}”, que não está cadastrada "
                          "neste computador. Nada foi importado.")
    if banco.con.execute("SELECT 1 FROM contagens WHERE nome=? AND fazenda_id=? AND lote=? AND inicio=?",
                         (nome, fazenda["id"], lote, inicio)).fetchone():
        return 0, 0
    contagem_id = banco.con.execute(
        "INSERT INTO contagens (nome, fazenda_id, lote, responsavel, observacao, inicio, fim) VALUES (?,?,?,?,?,?,?)",
        (nome, fazenda["id"], lote, _limpo(c.get("responsavel")), (c.get("observacao") or "").strip(), inicio, fim)
    ).lastrowid
    onde = fazenda["nome"] + (f", lote {lote}" if lote else "")
    totais, vistos, ignoradas = dict.fromkeys(C.DESCRICOES, 0), set(), 0
    for item in c.get("itens") or ():
        lido = _ler_item(banco, item)
        if lido is None or (lido["animal_id"] or lido["chip"]) in vistos:
            ignoradas += 1
            log.warning("Contagem do celular, item ignorado: %r", item)
            continue
        vistos.add(lido["animal_id"] or lido["chip"])
        _gravar_item(banco, contagem_id, lido, nome, onde)
        totais[lido["resultado"]] += 1
    banco.con.execute(
        "UPDATE contagens SET esperados=?, contados=?, faltando=?, de_fora=?, sem_animal=? WHERE id=?",
        (totais[C.CONTADO] + totais[C.FALTANDO], totais[C.CONTADO], totais[C.FALTANDO],
         sum(totais[r] for r in C.DE_FORA), totais[C.SEM_ANIMAL], contagem_id))
    return 1, ignoradas


def _ler_item(banco, item):
    """O item pronto para gravar, ou None se ele não é confiável ou o animal não existe aqui."""
    chip, bruto, resultado = item.get("chip") or "", item.get("linha_do_bastao") or "", item.get("resultado")
    if resultado not in (C.CONTADO, *C.DE_FORA, C.SEM_ANIMAL, C.FALTANDO) or not _data_valida(item.get("lido_em")):
        return None
    if chip and extrair_tag(chip) != chip or bruto and (problema_da_linha(bruto) or extrair_tag(bruto) != chip):
        return None
    detalhe, animal_id = item.get("detalhe") or "", None
    if resultado != C.SEM_ANIMAL:
        animal_id = _achar_animal(banco, chip, item.get("visual") or "", item.get("marca_fogo") or "", item.get("animal"))
        if animal_id is None and chip and resultado != C.FALTANDO:
            resultado, detalhe = C.SEM_ANIMAL, "o animal deste chip não está neste computador"
    if animal_id is None and (not chip or resultado != C.SEM_ANIMAL):
        return None
    return {"animal_id": animal_id, "chip": chip, "lido_em": item["lido_em"], "resultado": resultado, "detalhe": detalhe}


def _achar_animal(banco, chip, visual, marca_fogo, numero):
    """O animal com este brinco (mesmo que já o tenha perdido) ou com esta marca de fogo."""
    for tag in (chip, visual):
        if tag and (linha := banco.con.execute(
                "SELECT animal_id FROM animal_brincos WHERE tag=? ORDER BY retirado_em IS NOT NULL, id DESC LIMIT 1",
                (tag,)).fetchone()):
            return linha["animal_id"]
    if not marca_fogo:
        return None
    ids = [r["id"] for r in banco.con.execute("SELECT id FROM animais WHERE UPPER(marca_fogo)=UPPER(?)", (marca_fogo,))]
    if len(ids) == 1:
        return ids[0]
    return numero if numero in ids else None      # marca repetida: só o número interno desempata


def _gravar_item(banco, contagem_id, item, nome, onde):
    evento_id = None
    if item["resultado"] in (C.CONTADO, *C.DE_FORA):
        evento_id = R._evento(banco, item["animal_id"], R.CONTAGEM,
                              f"{'Contado' if item['resultado'] == C.CONTADO else 'Visto'} em “{nome}” · {onde}"
                              + (f" ({item['detalhe']})" if item["detalhe"] else ""), item["lido_em"])
    banco.con.execute(
        "INSERT INTO contagem_itens (contagem_id, animal_id, tag, lido_em, resultado, detalhe, evento_id) "
        "VALUES (?,?,?,?,?,?,?)", (contagem_id, item["animal_id"], item["chip"], item["lido_em"], item["resultado"],
                                   item["detalhe"], evento_id))


def _limpo(texto):
    return " ".join((texto or "").split())
