"""Relatórios em HTML (abrem no navegador; dá para imprimir ou salvar em PDF).

    relatorio_sessao   o que foi feito numa sessão (gerado ao finalizar a sessão)
    relatorio_geral    situação do sistema (gerado ao fechar o programa): totais e todos os brincos

Este módulo só monta os relatórios a partir do banco; não depende da interface.
Todo texto vindo do banco passa por html.escape antes de entrar no relatório.
"""

import html
import logging
import os
from collections import Counter
from datetime import datetime

from inventario import VERSAO, estoque, rebanho
from inventario.identificacao import formatar

log = logging.getLogger("inventario.app")

ESTILO = """
body{font-family:-apple-system,Helvetica,Arial,sans-serif;margin:32px;color:#202124}
h1{font-size:24px;margin-bottom:4px} h2{font-size:18px;margin-top:28px;border-bottom:2px solid #dadce0;padding-bottom:4px}
.sub{color:#5f6368;margin-top:0} table{border-collapse:collapse;width:100%;margin-top:8px;font-size:13px}
th,td{border:1px solid #dadce0;padding:5px 8px;text-align:left} th{background:#f1f3f4}
.cards{display:flex;gap:12px;flex-wrap:wrap} .card{border:1px solid #dadce0;border-radius:8px;padding:10px 16px;min-width:120px}
.card b{display:block;font-size:26px} .ok{color:#1e8e3e} .erro{color:#c5221f} .aviso{color:#b26a00}
td.num{text-align:right} footer{margin-top:32px;color:#80868b;font-size:12px}
@media print{body{margin:12mm}}
"""


def _e(valor):
    return html.escape("" if valor is None else str(valor))


def _data(texto):
    try:
        return datetime.strptime(texto, "%Y-%m-%d %H:%M:%S").strftime("%d/%m/%Y %H:%M")
    except (TypeError, ValueError):
        return texto or ""


def _tabela(cabecalho, linhas, numericas=()):
    if not linhas:
        return "<p class='sub'>Nenhum.</p>"
    cab = "".join(f"<th>{_e(c)}</th>" for c in cabecalho)
    corpo = "".join(
        "<tr>" + "".join(f"<td class='num'>{_e(v)}</td>" if i in numericas else f"<td>{_e(v)}</td>"
                         for i, v in enumerate(linha)) + "</tr>"
        for linha in linhas)
    return f"<table><tr>{cab}</tr>{corpo}</table>"


def _cards(itens):
    return "<div class='cards'>" + "".join(
        f"<div class='card'><b class='{classe}'>{_e(valor)}</b>{_e(rotulo)}</div>"
        for rotulo, valor, classe in itens) + "</div>"


def _verificacao(resultado):
    if resultado is None:
        return ""
    if resultado["ok"]:
        return "<p class='ok'>✓ Banco de dados íntegro (estrutura do SQLite e consistência dos dados).</p>"
    problemas = "".join(f"<li>{_e(p)}</li>" for p in resultado["estrutura"] + resultado["consistencia"])
    return f"<p class='erro'>✗ Problemas encontrados no banco de dados:</p><ul>{problemas}</ul>"


def _documento(titulo, subtitulo, corpo):
    gerado = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    return (f"<!DOCTYPE html><html lang='pt-BR'><head><meta charset='utf-8'><title>{_e(titulo)}</title>"
            f"<style>{ESTILO}</style></head><body><h1>{_e(titulo)}</h1><p class='sub'>{_e(subtitulo)}</p>"
            f"{corpo}<footer>Inventário de Brincos {VERSAO} · gerado em {gerado}</footer></body></html>")


def relatorio_sessao(banco, sessao_id, verificacao=None):
    s = banco.sessao(sessao_id)
    modo = s["modo"] or "conferencia"
    leituras = banco.leituras_sessao(sessao_id)
    total_leituras = sum(l["vezes"] for l in leituras)
    contagem = Counter(l["resultado"] for l in leituras)
    duracao = ""
    if s["fim"]:
        delta = datetime.strptime(s["fim"], "%Y-%m-%d %H:%M:%S") - datetime.strptime(s["inicio"], "%Y-%m-%d %H:%M:%S")
        duracao = f" · duração {int(delta.total_seconds() // 60)} min"
    subtitulo = (f"{estoque.NOMES_MODOS.get(modo, modo)} · início {_data(s['inicio'])} · "
                 f"fim {_data(s['fim']) or '(aberta)'}{duracao}" + (f" · local {s['local']}" if s["local"] else ""))
    interrupcoes = s["interrupcoes"] if "interrupcoes" in s.keys() else 0
    if interrupcoes:
        subtitulo += (f" · retomada {interrupcoes} vez(es) após o programa fechar inesperadamente "
                      f"(nenhuma leitura perdida)")

    corpo = _cards([("brincos lidos", len(leituras), ""), ("leituras no total", total_leituras, ""),
                    ("em estoque agora", banco.em_estoque(), "ok")])
    corpo += "<h2>Resumo dos resultados</h2>" + _tabela(
        ("Resultado", "Brincos"),
        [(estoque.DESCRICOES.get(r, r or "-"), n) for r, n in contagem.most_common()], numericas=(1,))

    if modo == "conferencia":
        enc, falt, novos, fora = banco.conciliacao(sessao_id)
        corpo += "<h2>Conferência</h2>" + _cards([
            ("encontrados", len(enc), "ok"), ("faltando", len(falt), "erro" if falt else "ok"),
            ("não cadastrados", len(novos), "aviso" if novos else "ok"), ("lidos fora do estoque", len(fora), "aviso" if fora else "ok")])
        corpo += "<h2>Faltando (no estoque, mas não lidos)</h2>" + _tabela(
            ("Brinco", "Nº visual", "Descrição", "Lote", "Local", "Última leitura"),
            [(formatar(b["tag"]), b["numero_visual"], b["descricao"], b["lote"], b["local"],
              _data(b["ultima_leitura"])) for b in falt])
        corpo += "<h2>Lidos, mas não cadastrados</h2>" + _tabela(
            ("Brinco", "Lido em"), [(formatar(n["tag"]), _data(n["primeira"])) for n in novos])

    corpo += "<h2>Todos os brincos lidos na sessão</h2>" + _tabela(
        ("Brinco", "Resultado", "Nº visual", "Descrição", "Lote", "Local", "Vezes", "Primeira", "Última"),
        [(formatar(l["tag"]), estoque.DESCRICOES.get(l["resultado"], l["resultado"] or ""), l["numero_visual"],
          l["descricao"], l["lote"], l["local"], l["vezes"], _data(l["primeira"]), _data(l["ultima"]))
         for l in leituras], numericas=(6,))
    corpo += "<h2>Integridade</h2>" + (_verificacao(verificacao) or "<p class='sub'>Não verificada.</p>")
    return _documento(f"Relatório da sessão {sessao_id}: {s['nome']}", subtitulo, corpo)


def relatorio_geral(banco, inicio_uso=None, sessoes_do_uso=(), verificacao=None, selo=None, ultimo_backup=None):
    n_brincos, n_leituras = banco.contagens()
    agora = datetime.now()
    subtitulo = f"Situação em {agora:%d/%m/%Y %H:%M}"
    if inicio_uso:
        subtitulo += f" · programa aberto às {inicio_uso:%H:%M} ({int((agora - inicio_uso).total_seconds() // 60)} min de uso)"
    corpo = _cards([("brincos cadastrados", n_brincos, ""), ("em estoque", banco.em_estoque(), "ok"),
                    ("leituras gravadas", n_leituras, ""), ("sessões neste uso", len(sessoes_do_uso), "")])

    sessoes = [banco.sessao(sid) for sid in sessoes_do_uso]
    corpo += "<h2>Sessões feitas neste uso do programa</h2>" + _tabela(
        ("Nº", "Tipo", "Nome", "Início", "Fim", "Brincos lidos"),
        [(s["id"], estoque.NOMES_MODOS.get(s["modo"], s["modo"]), s["nome"], _data(s["inicio"]),
          _data(s["fim"]) or "(aberta)", len(banco.leituras_sessao(s["id"]))) for s in sessoes if s],
        numericas=(0, 5))

    corpo += "<h2>Quantidades</h2>"
    for titulo, coluna, so_estoque in (("Por situação", "status", False), ("Por tipo (em estoque)", "tipo", True),
                                       ("Por lote (em estoque)", "lote", True), ("Por local (em estoque)", "local", True),
                                       ("Por cor dos brincos visuais (em estoque)", "cor", True)):
        linhas = banco.agrupar_brincos(coluna, so_estoque)
        if coluna == "cor":
            linhas = [l for l in linhas if l["valor"] != "(sem)"]
        if coluna == "tipo":
            linhas = [("Visual (laser)" if l["valor"] == "visual" else "Eletrônico (chip)", l["n"]) for l in linhas]
        corpo += f"<h3>{_e(titulo)}</h3>" + _tabela(("Valor", "Brincos"), [tuple(l) for l in linhas], numericas=(1,))

    no_rebanho, total_animais = rebanho.contar(banco)
    fazendas = rebanho.listar_fazendas(banco)
    if total_animais or fazendas:
        corpo += "<h2>Rebanho</h2>" + _cards([("animais no rebanho", no_rebanho, "ok"),
                                              ("animais cadastrados", total_animais, ""),
                                              ("fazendas", len(fazendas), "")])
        corpo += "<h3>Animais por fazenda</h3>" + _tabela(
            ("Fazenda", "Município", "Animais no rebanho"),
            [(f["nome"], f["municipio"], f["animais"]) for f in fazendas], numericas=(2,))
        corpo += "<h3>Todos os animais</h3>" + _tabela(
            ("Animal", "Chip", "Brinco numerado", "Marca de fogo", "Sexo", "Raça", "Categoria", "Fazenda", "Pasto",
             "Situação"),
            [(a["id"], formatar(a["chip"]) if a["chip"] else "", formatar(a["visual"]) if a["visual"] else "",
              a["marca_fogo"], rebanho.SEXOS.get(a["sexo"], ""), a["raca"], a["categoria"], a["fazenda"] or "",
              a["pasto"], a["situacao"]) for a in rebanho.buscar_animais(banco, situacao=None)], numericas=(0,))

    corpo += "<h2>Todos os brincos cadastrados</h2>" + _tabela(
        ("Brinco", "Tipo", "Cor", "Nº visual", "Descrição", "Lote", "Local", "Situação", "Última leitura"),
        [(formatar(b["tag"]), "Visual" if b["tipo"] == "visual" else "Chip", b["cor"], b["numero_visual"],
          b["descricao"], b["lote"], b["local"], b["status"], _data(b["ultima_leitura"]))
         for b in banco.listar_brincos()])

    corpo += "<h2>Integridade e segurança dos dados</h2>" + (_verificacao(verificacao) or "")
    if selo:
        corpo += f"<p>Selo SHA-256 do banco: <code>{_e(selo)}</code></p>"
    corpo += f"<p>Último backup: {_e(ultimo_backup or 'nenhum')}</p>"
    return _documento("Relatório da situação do inventário", subtitulo, corpo)


def relatorio_contagem(banco, contagem_id):
    """Relatório de uma contagem do rebanho (balanço)."""
    from inventario import contagem as C      # aqui dentro: contagem.py não depende deste módulo
    c = C.contagem(banco, contagem_id)
    r = C.resumo(banco, contagem_id)
    subtitulo = (f"Fazenda {c['fazenda']} · {'lote ' + c['lote'] if c['lote'] else 'fazenda inteira'} · "
                 f"início {_data(c['inicio'])} · fim {_data(c['fim']) or '(em andamento)'}"
                 + (f" · responsável: {c['responsavel']}" if c["responsavel"] else ""))
    corpo = _cards([("esperados", r["esperados"], ""), ("contados", r["contados"], "ok"),
                    ("faltando", r["faltando"], "erro" if r["faltando"] else "ok"),
                    ("de outro lote ou fazenda", r["de_fora"], "aviso" if r["de_fora"] else "ok"),
                    ("chips sem animal", r["sem_animal"], "aviso" if r["sem_animal"] else "ok")])
    if c["observacao"]:
        corpo += f"<h2>Observações</h2><p>{_e(c['observacao'])}</p>"
    colunas = ("Animal", "Chip", "Brinco numerado", "Marca de fogo", "Sexo", "Raça", "Categoria", "Lote", "Pasto")
    linha = lambda a: (a["id"], formatar(a["chip"]) if a["chip"] else "", formatar(a["visual"]) if a["visual"] else "",
                       a["marca_fogo"], rebanho.SEXOS.get(a["sexo"], ""), a["raca"], a["categoria"], a["lote"], a["pasto"])
    corpo += "<h2>Faltando (deveriam estar ali e não foram lidos)</h2>" + _tabela(
        colunas, [linha(a) for a in C.faltando(banco, contagem_id)], numericas=(0,))
    lidos = C.itens(banco, contagem_id)
    corpo += "<h2>Lidos fora do esperado</h2>" + _tabela(
        ("Animal ou chip", "Situação", "Detalhe", "Lido em"),
        [(C.texto_do_item(i), C.DESCRICOES[i["resultado"]], i["detalhe"], _data(i["lido_em"]))
         for i in lidos if i["resultado"] != C.CONTADO])
    corpo += "<h2>Contados</h2>" + _tabela(
        ("Animal", "Sexo", "Raça", "Categoria", "Lote", "Observação", "Lido em"),
        [(C.texto_do_item(i), rebanho.SEXOS.get(i["sexo"], ""), i["raca"], i["categoria"], i["lote"], i["detalhe"],
          _data(i["lido_em"])) for i in lidos if i["resultado"] == C.CONTADO])
    return _documento(f"Contagem do rebanho nº {contagem_id}: {c['nome']}", subtitulo, corpo)


def relatorio_venda(banco, venda_id):
    """O romaneio de uma venda: um animal por linha, com o peso e o valor, e os totais."""
    from inventario import preco as P
    from inventario import venda as V
    from inventario.interface import textos
    v, r = V.venda(banco, venda_id), V.resumo(banco, venda_id)
    preco = P.abrir(v["preco"])
    dia = f"{v['data'][8:]}/{v['data'][5:7]}/{v['data'][:4]}"
    subtitulo = " · ".join(p for p in (dia, f"Fazenda {v['fazenda']}", v["comprador"] and f"comprador: {v['comprador']}",
                                       v["documento"] and f"documento: {v['documento']}", P.descrever(preco),
                                       "" if v["fim"] else "(em andamento)") if p)
    cartoes = [("animais", r["animais"], "ok"), ("kg no total", textos.em_kg(r["kg"]), "")]
    if r["media"]:
        cartoes.append(("kg de média", textos.em_kg(r["media"]), ""))
    if r["arrobas"]:
        cartoes.append(("arrobas", textos.em_kg(r["arrobas"]), ""))
    if r["valor"] is not None:
        cartoes.append(("valor total", P.reais(r["valor"]), "ok"))
    if r["sem_peso"]:
        cartoes.append(("sem peso", r["sem_peso"], "aviso"))
    corpo = _cards(cartoes)
    if v["observacao"]:
        corpo += f"<h2>Observações</h2><p>{_e(v['observacao'])}</p>"
    linhas = []
    for n, i in enumerate(reversed(V.itens(banco, venda_id)), 1):
        valor = V.valor_do_item(preco, i)
        linhas.append((n, formatar(i["visual"]) if i["visual"] else "", formatar(i["chip"]) if i["chip"] else "", i["marca_fogo"],
                       i["categoria"], i["kg"] or "sem peso", "balança" if i["da_balanca"] else "digitado" if i["kg"] else "",
                       P.reais(valor) if valor is not None else "", _data(i["passou_em"])))
    corpo += "<h2>Animais</h2>" + _tabela(("Nº", "Brinco numerado", "Chip", "Marca de fogo", "Categoria", "Peso (kg)", "Peso da",
                                           "Valor", "Hora"), linhas, numericas=(0, 5, 7))
    return _documento(f"Venda de gado nº {venda_id}", subtitulo, corpo)


def salvar(conteudo, pasta, nome):
    """Grava o relatório e devolve o caminho. O nome recebe data e hora para não sobrescrever."""
    os.makedirs(pasta, exist_ok=True)
    seguro = "".join(c if c.isalnum() or c in "-_" else "_" for c in nome)
    base = os.path.join(pasta, f"{datetime.now():%Y-%m-%d_%H%M%S}_{seguro}")
    caminho, n = base + ".html", 2
    while os.path.exists(caminho):              # dois relatórios no mesmo segundo
        caminho, n = f"{base}_{n}.html", n + 1
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(conteudo)
    log.info("Relatório gerado: %s", caminho)
    return caminho
