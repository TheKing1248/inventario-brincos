"""Troca de dados com o aplicativo Android (repositório app-bastao), que é a extensão deste programa no campo.

    exportar_rebanho()   leva fazendas, animais e o estoque de brincos, para trabalhar no curral
    importar()           traz do celular as sessões, as informações extras, as contagens, os manejos finalizados e os pontos

Os dois arquivos são JSON: um envelope com o conteúdo, em texto, e o SHA-256 dele. Se um byte mudar no
caminho, a conta não bate e o arquivo é recusado. O formato está em docs/INTEGRACAO_COM_O_CELULAR.md.
Mudou o formato? Aumente VERSAO aqui e em Envelope.kt, no app-bastao, e atualize os dois juntos.

Este banco é o principal: o celular manda o que foi lido, e quem decide o que muda é este módulo.

Regras das sessões de Entrada, Saída e Conferência:
    - cada leitura passa pelas regras de estoque.py, na ordem em que foi feita no campo;
    - se a situação do brinco mudou aqui depois da leitura, fica como está até a escolha na tela;
    - linha cujo código de verificação não confere é ignorada.

Regras das informações extras:
    - campo vazio no celular nunca apaga o que está no computador;
    - o que só mudou no celular entra; o que mudou nos dois lados espera a escolha na tela.
As duas esperas ficam em divergencias.py.

Regras dos manejos e dos perfis: em celular_manejo.py.

Regras das contagens:
    - o resultado de cada leitura e a lista de quem faltou são os do dia da contagem, como no celular;
    - o animal é achado pelo brinco ou pela marca de fogo, e não pelo número interno, que muda de um
      computador para outro;
    - animal ou fazenda que o celular cadastrou no campo é cadastrado aqui, se ainda não existir;
    - a contagem aparece em "Contagens anteriores", já finalizada.

Regras das vendas (inventario/venda.py):
    - só chegam as finalizadas; a que já está aqui, mesmo reaberta ou cancelada, fica como está;
    - os animais recebem a baixa "vendido", com o peso e o valor; o que aqui consta como morto ou sumido fica como está;
    - o campo "vendas" é opcional: um programa ou aplicativo sem ele continua trocando o resto.

Regras das pesagens sem número (inventario/pesagem.py): só chegam as finalizadas, uma vez só. O campo "pesagens" é opcional.

Regras dos pontos marcados com o GPS (inventario/pontos.py):
    - ponto que já está aqui, mesmo apagado ou alterado, fica como está;
    - ponto com erro é ignorado; o de fazenda que não existe mais aqui entra sem fazenda.

O que mudou no campo fica com a data do campo; se o relógio do celular está adiantado, com a da importação.
Antes de importar, uma cópia do banco vai para PASTA_DAS_COPIAS, ao lado dele. Importar o mesmo arquivo de novo
não muda nada, e o arquivo de ida diz ao celular o que já chegou.
"""

import hashlib
import json
import logging
import os
from datetime import datetime

from inventario import contagem as C
from inventario import estoque as E
from inventario import identificacao as ID
from inventario import pesagem as PS
from inventario import pontos as P
from inventario import preco as PRECO
from inventario import rebanho as R
from inventario import venda as V
from inventario.armazenamento import celular_manejo
from inventario.armazenamento import divergencias as D
from inventario.armazenamento.banco import agora
from inventario.arquivos import gravar_json_atomico
from inventario.bastao.protocolo import extrair_tag, problema_da_linha

log = logging.getLogger("inventario.app")

CAMPOS = ("numero_visual", "descricao", "local", "observacao")
PREFIXO_DA_SESSAO = "Celular: "
PASTA_DAS_COPIAS, MANTER_COPIAS = "antes_do_celular", 10

FORMATO_IDA, FORMATO_VOLTA, VERSAO = "rebanho-para-o-celular", "celular-para-o-computador", 7
# a 4 acrescentou os manejos e os perfis; a 5, as listas, o lote e a troca de brinco; a 6, o parto e outros; a 7, os pontos
ACEITAS = (3, 4, 5, 6, 7)
CAMPOS_DO_ANIMAL = ("chip", "visual", "marca_fogo", "nome", "sexo", "categoria", "raca", "nascimento", "fazenda_id", "lote",
                    "pasto", "situacao", "atualizado_em")
CAMPOS_DO_BRINCO = ("tag", "numero_visual", "descricao", "lote", "local", "observacao", "status", "atualizado_em")

# leituras que não fizeram no estoque o que quem estava no campo esperava
SEM_EFEITO = {"entrada": (E.INATIVO, E.NO_ANIMAL),
              "saida": (E.JA_NO_ESTOQUE, E.NAO_CADASTRADO, E.NO_ANIMAL),
              "conferencia": ()}

COLUNAS_DA_PLANILHA = {"chip", "lido_em", "alterado_em", "linha_do_bastao"}
CSV_ANTIGO = b"chip;"             # começo da planilha que o aplicativo 0.3 mandava, sem verificação
LIMITE = 20 * 1024 * 1024         # bytes; o de um rebanho grande tem menos de 5 MB
CORROMPIDO = "O arquivo chegou corrompido ou incompleto. Nada foi importado. Envie de novo do celular."
APP_ANTIGO = "Este arquivo é de uma versão antiga do aplicativo. Atualize o aplicativo e envie de novo."


class ErroCelular(ValueError):
    """Arquivo recusado; a mensagem é para o usuário."""


def e_do_celular(cabecalho):
    """True se estas são as colunas da planilha que o aplicativo gera para o Excel."""
    return COLUNAS_DA_PLANILHA <= set(cabecalho)


def verificacao(formato, versao, conteudo):
    """O SHA-256 do que está no envelope, em hexadecimal: qualquer mudança dá outro resultado."""
    return hashlib.sha256(f"{formato}\n{versao}\n{conteudo}".encode("utf-8")).hexdigest()


def embalar(formato, conteudo):
    """O envelope pronto para gravar. O conteúdo vai como texto, para a conta não depender de como o JSON foi escrito."""
    texto = json.dumps(conteudo, ensure_ascii=False)
    return {"formato": formato, "versao": VERSAO, "sha256": verificacao(formato, VERSAO, texto), "conteudo": texto}


# ------------------------- computador -> celular -------------------------
def exportar_rebanho(banco, caminho):
    """Grava fazendas, animais e brincos num arquivo para o celular. Devolve quantos (animais, brincos) foram."""
    animais, brincos = R.buscar_animais(banco, situacao=None), banco.listar_brincos()
    sessoes = banco.con.execute("SELECT modo, inicio FROM sessoes WHERE nome LIKE ?", (PREFIXO_DA_SESSAO + "%",))
    contagens = banco.con.execute("SELECT nome, inicio FROM contagens")
    gravar_json_atomico(caminho, embalar(FORMATO_IDA, {
        "gerado_em": f"{datetime.now():%Y-%m-%d %H:%M:%S}",
        "fazendas": [{"id": f["id"], "nome": f["nome"]} for f in R.listar_fazendas(banco)],
        "animais": [{"id": a["id"], **{c: a[c] or "" for c in CAMPOS_DO_ANIMAL}} for a in animais],
        "brincos": [{c: b[c] or "" for c in CAMPOS_DO_BRINCO} for b in brincos],
        "sessoes_recebidas": [dict(s) for s in sessoes],
        "contagens_recebidas": [dict(c) for c in contagens],
        "edicoes_recebidas": [r[0] for r in banco.con.execute("SELECT chave FROM edicoes_recebidas")],
        "divergencias": len(D.pendentes(banco)),
        "vendas_recebidas": V.chaves_recebidas(banco), "pesagens_recebidas": PS.chaves_recebidas(banco),
        **celular_manejo.exportar(banco), **P.para_o_celular(banco)}))
    log.info("Exportado para o celular: %s, %d animal(is), %d brinco(s)", caminho, len(animais), len(brincos))
    return len(animais), len(brincos)


# ------------------------- celular -> computador -------------------------
def importar(banco, caminho):
    """Importa o arquivo. Tudo ou nada. Devolve quantos: brincos lidos, sessões e contagens novas, animais
    cadastrados, pontos novos, leituras sem_efeito (este banco não aceitou a mudança), divergencias (à espera da escolha) e
    linhas ignoradas (com erro)."""
    conteudo = _abrir(caminho)
    banco.backup(os.path.join(os.path.dirname(banco.caminho), PASTA_DAS_COPIAS), manter=MANTER_COPIAS, automatico=True)
    total = dict.fromkeys(("brincos", "sessoes", "contagens", "animais", "manejos", "perfis", "pontos", "vendas", "pesagens", "sem_efeito",
                           "divergencias", "ignoradas"), 0)
    # como estava aqui antes deste arquivo: o que ele mesmo mudar não é diferença entre os dois lados
    fichas = {c.get("tag"): banco.brinco(c.get("tag") or "") for c in conteudo["cadastros"]}
    ultimo_animal = banco.con.execute("SELECT COALESCE(MAX(id), 0) FROM animais").fetchone()[0]
    with banco.transacao():
        _importar_sessoes(banco, conteudo["sessoes"], total)
        _importar_cadastros(banco, conteudo["cadastros"], fichas, total)
        trocas = celular_manejo.importar_trocas(banco, conteudo, total)
        for c in conteudo["contagens"]:
            _importar_contagem(banco, c, total, trocas)
        celular_manejo.importar(banco, conteudo, ultimo_animal, total, trocas)
        for v in conteudo.get("vendas") or ():
            _importar_venda(banco, v, total, trocas)
        for p in conteudo.get("pesagens") or ():
            _importar_pesagem(banco, p, total)
        _importar_pontos(banco, conteudo.get("pontos") or (), total)
    log.info("Importado do celular %s: %s", caminho, total)
    return total


def _abrir(caminho):
    """O conteúdo do arquivo, depois de conferir que ele chegou inteiro."""
    with open(caminho, "rb") as f:
        dados = f.read(LIMITE + 1)
    if len(dados) > LIMITE:
        raise ErroCelular("Este arquivo é grande demais para ter vindo do aplicativo do celular.")
    try:
        texto = dados.decode("utf-8-sig")
        envelope = json.loads(texto)
    except ValueError as e:
        if dados.lstrip(b"\xef\xbb\xbf").startswith(CSV_ANTIGO):
            raise ErroCelular(APP_ANTIGO) from e
        raise ErroCelular(CORROMPIDO) from e
    formato = envelope.get("formato") if isinstance(envelope, dict) else None
    if formato == FORMATO_IDA:
        raise ErroCelular("Este é o arquivo que vai para o celular, não o que vem dele.")
    if formato != FORMATO_VOLTA:
        raise ErroCelular("Este arquivo não veio do aplicativo do celular.")
    if envelope.get("versao") in range(1, ACEITAS[0]):
        raise ErroCelular(APP_ANTIGO)
    if envelope.get("versao") not in ACEITAS:
        raise ErroCelular("O aplicativo do celular é mais novo que este programa. Atualize o programa.")
    conteudo = envelope.get("conteudo")
    if not isinstance(conteudo, str) or verificacao(formato, envelope["versao"], conteudo) != envelope.get("sha256"):
        raise ErroCelular(CORROMPIDO)
    return json.loads(conteudo)


def _importar_sessoes(banco, sessoes, total):
    """Aplica no estoque as leituras das sessões que ainda não chegaram, todas juntas em ordem de data."""
    leituras = []
    for s in sessoes:
        modo, inicio, fim = s.get("modo"), s.get("inicio"), s.get("fim")
        if modo not in E.MODOS or not _data_valida(inicio) or not _data_valida(fim):
            raise ErroCelular("Uma sessão chegou sem modo ou sem data. Nada foi importado. Envie de novo do celular.")
        if banco.con.execute("SELECT 1 FROM sessoes WHERE modo=? AND inicio=? AND nome LIKE ?",
                             (modo, inicio, PREFIXO_DA_SESSAO + "%")).fetchone():
            continue
        nome = _limpo(s.get("nome")) or E.NOMES_MODOS[modo]
        sessao_id = banco.con.execute("INSERT INTO sessoes (nome, modo, inicio, fim) VALUES (?,?,?,?)",
                                      (PREFIXO_DA_SESSAO + nome, modo, inicio, fim)).lastrowid
        total["sessoes"] += 1
        lidos = set()
        for linha in s["leituras"]:
            leitura = _ler_linha(linha)
            if leitura is None or leitura["tag"] in lidos:
                total["ignoradas"] += 1
                log.warning("Linha do celular ignorada: %r", linha)
                continue
            lidos.add(leitura["tag"])
            leituras.append({**leitura, "sessao_id": sessao_id, "modo": modo, "sessao": nome})
    leituras.sort(key=lambda l: l["lido_em"])
    ultimas, sem_efeito = {}, []              # a última entrada ou saída de cada brinco; as leituras que não mudaram nada
    mudados = set()                           # brincos que este arquivo já mudou: a data deles não é de uma mudança daqui
    for l in leituras:
        resultado = _aplicar_no_estoque(banco, l, mudados)
        banco.con.execute(
            "INSERT INTO leituras (sessao_id, tag, tipo_chip, lido_em, bruto, resultado) VALUES (?,?,?,?,?,?)",
            (l["sessao_id"], l["tag"], l["tipo_chip"], l["lido_em"], l["bruto"], resultado))
        if l["modo"] != "conferencia":
            ultimas[l["tag"]] = l
        if resultado in SEM_EFEITO[l["modo"]]:
            sem_efeito.append(l["tag"])
    diferentes = {tag for tag, l in ultimas.items() if _situacao_diferente(banco, l, total)}
    total["sem_efeito"] += sum(tag not in diferentes for tag in sem_efeito)
    total["brincos"] = len({l["tag"] for l in leituras})


def _aplicar_no_estoque(banco, l, mudados):
    tag, modo, atual = l["tag"], l["modo"], banco.brinco(l["tag"])
    if atual is not None and tag not in mudados and (atual["situacao_em"] or atual["atualizado_em"]) > l["lido_em"]:
        # A situação mudou aqui depois da leitura no campo: a situação fica como está.
        if modo == "entrada" and atual["status"] not in ("ativo", E.APLICADO_NO_ANIMAL):
            return E.INATIVO
        if modo == "saida" and atual["status"] == "ativo":
            return E.JA_NO_ESTOQUE
    resultado = E.mudar_estoque(banco, tag, modo, l["motivo"], l["lote"], l["local"])
    if resultado in (E.ADICIONADO, E.READICIONADO, E.REMOVIDO):
        mudados.add(tag)
        banco.con.execute("UPDATE brincos SET situacao_em=? WHERE tag=?", (l["lido_em"], tag))
        _datar(banco, tag, l["lido_em"])
    return resultado


def _situacao_diferente(banco, l, total):
    """Depois de tudo aplicado, o brinco ficou aqui como o celular o deixou? Se não, a escolha é de quem usa."""
    atual, do_celular = banco.brinco(l["tag"]), "ativo" if l["modo"] == "entrada" else l["motivo"]
    if atual is None or atual["status"] in (do_celular, E.APLICADO_NO_ANIMAL):
        D.encerrar(banco, D.BRINCO, l["tag"], D.SITUACAO)
        return False
    if do_celular == "removido" and atual["status"] != "ativo":
        return False                          # os dois dizem que saiu, e só aqui está dito o motivo
    total["divergencias"] += D.guardar(banco, D.BRINCO, l["tag"], D.SITUACAO, do_celular, l["lido_em"], atual["status"],
                                       atual["situacao_em"] or atual["atualizado_em"], l["sessao"])
    return True


def _datar(banco, tag, quando):
    """A mudança feita no campo fica com a data do campo, para a comparação com as próximas ser justa."""
    banco.con.execute("UPDATE brincos SET atualizado_em=? WHERE tag=?", (quando, tag))


def _ler_linha(linha):
    """A linha pronta para gravar, ou None se ela não é confiável."""
    tag, bruto, motivo = linha.get("tag") or "", linha.get("linha_do_bastao") or "", linha.get("motivo") or "removido"
    if not ID.chave_valida(tag) or (bruto and (problema_da_linha(bruto) or extrair_tag(bruto) != tag)):
        return None
    if not _data_valida(linha.get("lido_em")) or motivo not in E.MOTIVOS_SAIDA:
        return None
    return {"tag": tag, "bruto": bruto, "lido_em": _ate_agora(linha["lido_em"]), "tipo_chip": linha.get("tipo_chip") or "",
            "motivo": motivo, "lote": _texto(linha.get("lote")), "local": _texto(linha.get("local"))}


def _importar_cadastros(banco, cadastros, fichas, total):
    """Completa o cadastro dos brincos com o que foi escrito no celular. Não cadastra brinco novo."""
    for c in cadastros:
        tag, alterado_em = c.get("tag") or "", c.get("alterado_em")
        if not ID.chave_valida(tag) or not _data_valida(alterado_em):
            total["ignoradas"] += 1
            log.warning("Cadastro do celular ignorado: %r", c)
            continue
        atual, alterado_em = banco.brinco(tag), _ate_agora(alterado_em)
        if atual is None:                     # fica no celular até o brinco existir aqui
            continue
        campos = {k: _texto(c.get(k)) for k in CAMPOS if not (k == "numero_visual" and ID.e_visual(tag))}
        ja_mandou = D.receber(banco, c, D.BRINCO, tag, {k: v for k, v in campos.items() if v})
        if ja_mandou is None:
            continue
        antes, ficha, mudancas = D.valores_de_antes(c), fichas.get(tag), {}
        for k, v in campos.items():
            # o que este mesmo arquivo pôs no brinco também não é uma mudança feita aqui
            do_arquivo = atual[k] if ficha is None or antes.get(k) == ficha[k] else ""
            fazer = D.o_que_fazer(v, atual[k], (antes.get(k), ja_mandou.get(k), do_arquivo))
            if fazer == "gravar":
                mudancas[k] = v
                D.encerrar(banco, D.BRINCO, tag, k)
            elif fazer:
                total["divergencias"] += D.guardar(banco, D.BRINCO, tag, k, v, alterado_em, atual[k], atual["atualizado_em"])
        if mudancas:
            banco.salvar_brinco(tag, **mudancas)
            _datar(banco, tag, max(alterado_em, atual["atualizado_em"]))


def _data_valida(texto):
    try:
        # comparar com o próprio texto garante o formato exato: as datas são comparadas como texto
        return datetime.strptime(texto or "", "%Y-%m-%d %H:%M:%S").strftime("%Y-%m-%d %H:%M:%S") == texto
    except ValueError:
        return False


def _ate_agora(data):
    """Com o relógio do celular adiantado, a leitura pareceria mais nova que qualquer mudança feita aqui."""
    return min(data, agora())


def _texto(valor):
    return str(valor or "").strip()


def _importar_contagem(banco, c, total, trocas):
    """Grava uma contagem feita no celular, se ela ainda não está aqui."""
    nome, lote = _limpo(c.get("nome")) or C.nome_sugerido(), _limpo(c.get("lote"))
    inicio, fim = c.get("inicio"), c.get("fim")
    if not _data_valida(inicio) or not _data_valida(fim):
        raise ErroCelular(f"A contagem “{nome}” chegou sem data. Envie de novo do celular.")
    if banco.con.execute("SELECT 1 FROM contagens WHERE nome=? AND inicio=?", (nome, inicio)).fetchone():
        return
    fazenda_id, fazenda = _fazenda(banco, nome, c)
    contagem_id = banco.con.execute(
        "INSERT INTO contagens (nome, fazenda_id, lote, responsavel, observacao, inicio, fim) VALUES (?,?,?,?,?,?,?)",
        (nome, fazenda_id, lote, _limpo(c.get("responsavel")), (c.get("observacao") or "").strip(), inicio, fim)
    ).lastrowid
    total["contagens"] += 1
    onde = fazenda + (f", lote {lote}" if lote else "")
    totais, vistos = dict.fromkeys(C.DESCRICOES, 0), set()
    for item in c.get("itens") or ():
        lido = _ler_item(banco, item, fazenda_id, lote, total, trocas)
        if lido is None or (lido["animal_id"] or lido["chip"]) in vistos:
            total["ignoradas"] += 1
            log.warning("Contagem do celular, item ignorado: %r", item)
            continue
        vistos.add(lido["animal_id"] or lido["chip"])
        _gravar_item(banco, contagem_id, lido, nome, onde)
        totais[lido["resultado"]] += 1
    banco.con.execute(
        "UPDATE contagens SET esperados=?, contados=?, faltando=?, de_fora=?, sem_animal=? WHERE id=?",
        (totais[C.CONTADO] + totais[C.FALTANDO], totais[C.CONTADO], totais[C.FALTANDO],
         sum(totais[r] for r in C.DE_FORA), totais[C.SEM_ANIMAL], contagem_id))


def _fazenda(banco, nome_dele, c, o_que="A contagem"):
    """(id, nome) da fazenda da contagem ou do manejo. Cadastra a que foi criada no campo."""
    nome = _limpo(c.get("fazenda"))
    linha = R.fazenda_chamada(banco, nome)
    if linha is not None:
        return linha["id"], linha["nome"]
    if c.get("fazenda_nova") and nome:
        return R.salvar_fazenda(banco, nome), nome
    numero = c.get("fazenda_numero")            # o nome mudou aqui depois do trabalho no campo: vale o número dela
    if isinstance(numero, int) and numero > 0 and (linha := R.fazenda(banco, numero)) is not None:
        return linha["id"], linha["nome"]
    raise ErroCelular(f"{o_que} “{nome_dele}” é da fazenda “{nome}”, que não está cadastrada neste computador. "
                      "Nada foi importado.")


def _ler_item(banco, item, fazenda_id, lote, total, trocas):
    """O item pronto para gravar, ou None se ele não é confiável ou o animal não existe aqui."""
    chip, bruto, resultado = item.get("chip") or "", item.get("linha_do_bastao") or "", item.get("resultado")
    if resultado not in (C.CONTADO, *C.DE_FORA, C.SEM_ANIMAL, C.FALTANDO) or not _data_valida(item.get("lido_em")):
        return None
    if chip and extrair_tag(chip) != chip or bruto and (problema_da_linha(bruto) or extrair_tag(bruto) != chip):
        return None
    detalhe, animal_id = item.get("detalhe") or "", None
    if resultado != C.SEM_ANIMAL:
        visual, marca_fogo = item.get("visual") or "", _limpo(item.get("marca_fogo"))
        animal_id = _achar_animal(banco, chip, visual, marca_fogo, item.get("animal"), trocas, item["lido_em"])
        recusa = "o animal deste chip não está neste computador"
        if animal_id is None and item.get("novo") and resultado in (C.CONTADO, C.FALTANDO):
            try:
                animal_id = R.identificar_animal(banco, fazenda_id, chip=chip or None, visual=visual or None,
                                                 marca_fogo=marca_fogo, lote=lote, quando=item["lido_em"])["animal_id"]
                total["animais"] += 1
            except R.ErroRebanho as e:         # por exemplo, um brinco que aqui consta como vendido
                recusa = str(e)
                total["sem_efeito"] += 1
        if animal_id is None and chip and resultado != C.FALTANDO:
            resultado, detalhe = C.SEM_ANIMAL, recusa
    if animal_id is None and (not chip or resultado != C.SEM_ANIMAL):
        return None
    return {"animal_id": animal_id, "chip": chip, "lido_em": item["lido_em"], "resultado": resultado, "detalhe": detalhe}


def _achar_animal(banco, chip, visual, marca_fogo, numero, trocas=None, quando=""):
    """O animal com este brinco (mesmo que já o tenha perdido) ou com esta marca de fogo.
    trocas: as que não entraram aqui; no celular, o brinco novo já era do animal que o recebeu lá."""
    for tag in (chip, visual):
        if tag and trocas and tag in trocas and quando >= trocas[tag][1]:
            return trocas[tag][0]
        if tag and (linha := banco.con.execute(
                "SELECT animal_id FROM animal_brincos WHERE tag=? ORDER BY retirado_em IS NOT NULL, id DESC LIMIT 1",
                (tag,)).fetchone()):
            return linha["animal_id"]
    if not marca_fogo:
        return None
    ids = {r["id"]: r["situacao"] for r in banco.con.execute(
        "SELECT id, situacao FROM animais WHERE normalizar(marca_fogo)=normalizar(?)", (marca_fogo,))}
    if numero in ids:
        return numero
    vivos = [i for i, situacao in ids.items() if situacao == "rebanho"]     # a marca de um vendido pode ser usada de novo
    return vivos[0] if len(vivos) == 1 else None


def _importar_pesagem(banco, p, total):
    """Uma pesagem de animais sem número, finalizada no celular."""
    try:
        if not _data_valida(p.get("inicio")) or not _data_valida(p.get("fim")):
            raise ValueError("sem data")
        total["pesagens"] += PS.receber(banco, p)
    except (AttributeError, TypeError, ValueError) as e:
        raise ErroCelular("Uma pesagem chegou incompleta. Nada foi importado. Envie de novo do celular.") from e


def _importar_venda(banco, v, total, trocas):
    """Grava uma venda finalizada no celular e dá baixa nos animais dela, se ela ainda não está aqui."""
    chave, inicio, fim = v.get("chave"), v.get("inicio"), v.get("fim")
    try:
        dia, preco = datetime.strptime(v.get("data") or "", "%Y-%m-%d").strftime("%Y-%m-%d"), PRECO.abrir(v.get("preco") or "")
        if not isinstance(chave, str) or not chave or not _data_valida(inicio) or not _data_valida(fim):
            raise ValueError("sem chave ou sem data")
    except (TypeError, ValueError) as e:
        raise ErroCelular("Uma venda chegou incompleta. Nada foi importado. Envie de novo do celular.") from e
    if V.ja_recebida(banco, chave):
        return
    comprador = _limpo(v.get("comprador"))
    fazenda_id, _nome = _fazenda(banco, comprador or dia, v, "A venda")
    venda_id = banco.con.execute(
        "INSERT INTO vendas (chave, fazenda_id, comprador, documento, preco, data, observacao, inicio, fim) VALUES (?,?,?,?,?,?,?,?,?)",
        (chave, fazenda_id, comprador, _limpo(v.get("documento")), PRECO.guardar(preco), min(dia, agora()[:10]),
         _limpo(v.get("observacao")), inicio, fim)).lastrowid
    total["vendas"] += 1
    vistos = set()
    for item in v.get("animais") or ():
        animal_id = _animal_da_venda(banco, item, fazenda_id, total, trocas)
        if animal_id is None or animal_id in vistos:
            continue
        vistos.add(animal_id)
        banco.con.execute(
            "INSERT INTO venda_animais (venda_id, animal_id, tag, kg, da_balanca, passou_em) VALUES (?,?,?,?,?,?)",
            (venda_id, animal_id, item.get("chip") or "", V.ler_peso(item["kg"]) if item.get("kg") else "",
             int(bool(item.get("da_balanca"))), item["passou_em"]))
    total["sem_efeito"] += V.dar_baixa(banco, venda_id)


def _animal_da_venda(banco, item, fazenda_id, total, trocas):
    """O animal do item, cadastrado na hora se o celular o criou; None se a linha tem erro ou ele não pode entrar."""
    chip, visual, bruto = item.get("chip") or "", item.get("visual") or "", item.get("linha_do_bastao") or ""
    marca = _limpo(item.get("marca_fogo"))
    try:
        if (not _data_valida(item.get("passou_em")) or chip and extrair_tag(chip) != chip or visual and not ID.e_visual(visual)
                or bruto and (problema_da_linha(bruto) or extrair_tag(bruto) != chip)):
            raise ValueError("linha com erro")
        if item.get("kg"):
            V.ler_peso(item["kg"])
    except ValueError:
        total["ignoradas"] += 1
        log.warning("Venda do celular, animal ignorado: %r", item)
        return None
    animal_id = _achar_animal(banco, chip, visual, marca, item.get("animal"), trocas, item["passou_em"])
    if animal_id is not None:
        return animal_id
    try:
        animal_id = R.identificar_animal(banco, fazenda_id, chip=chip or None, visual=visual or None, marca_fogo=marca,
                                         quando=_ate_agora(item["passou_em"]))["animal_id"]
        total["animais"] += 1
        return animal_id
    except R.ErroRebanho as e:                      # por exemplo, um brinco que aqui consta como vendido
        total["sem_efeito"] += 1
        log.warning("Venda do celular, animal de fora (%s): %r", e, item)
        return None


def _importar_pontos(banco, pontos, total):
    for p in pontos:
        fazenda_id, nome = None, _limpo(p.get("fazenda")) if isinstance(p, dict) else ""
        if nome and P.confiavel(p) and not P.ja_recebido(banco, p["chave"]):
            linha = R.fazenda_chamada(banco, nome)
            if linha is not None:
                fazenda_id = linha["id"]
            elif p.get("fazenda_nova"):
                fazenda_id = R.salvar_fazenda(banco, nome)
        entrou = P.receber(banco, p, fazenda_id)
        if entrou is None:
            total["ignoradas"] += 1
            log.warning("Ponto do celular ignorado: %r", p)
        elif entrou:
            total["pontos"] += 1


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
