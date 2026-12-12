"""Aparência: cores, sons, textos dos modos e dos resultados, estilos e tabela padrão."""

import tkinter as tk
from tkinter import ttk

from inventario import estoque as E

COR_OK = "#1e8e3e"
COR_REPETIDO = "#b26a00"
COR_NOVO = "#1a5fb4"
COR_NEUTRA = "#5f6368"
COR_SAIDA = "#6a1b9a"
COR_ERRO = "#c5221f"
COR_DISCRETA = "#8a9099"     # texto de apoio: legível no modo claro e no escuro
COR_SELECAO = "#2a62c9"
COR_BARRA_MODULOS = "#263445"   # faixa dos módulos, no alto da janela
COR_MODULO_ATIVO = "#2a62c9"

# sons do macOS (/System/Library/Sounds)
SONS = {"ok": "Glass", "repetido": "Tink", "novo": "Hero", "erro": "Basso"}

MODOS = {  # modo: (rótulo do botão, nome da sessão, palavra do contador)
    "entrada": ("➕ Entrada", "Entrada", "adicionados"),
    "saida": ("➖ Saída", "Saída", "removidos"),
    "conferencia": ("🔍 Conferência", "Conferência", "conferidos"),
}

ESPACO = 12          # margem padrão entre a borda da janela e o conteúdo

# resultado da leitura: (cor do painel, som, texto, estilo da linha na tabela)
RESULTADOS = {
    E.ADICIONADO: (COR_OK, "ok", "ADICIONADO ao estoque", "ok"),
    E.READICIONADO: (COR_OK, "ok", "VOLTOU ao estoque", "ok"),
    E.JA_NO_ESTOQUE: (COR_REPETIDO, "repetido", "Já estava no estoque", "aviso"),
    E.REMOVIDO: (COR_SAIDA, "ok", "REMOVIDO do estoque", "saida"),
    E.JA_FORA: (COR_REPETIDO, "repetido", "Já estava fora do estoque", "aviso"),
    E.ENCONTRADO: (COR_OK, "ok", "Encontrado no estoque", "ok"),
    E.INATIVO: (COR_ERRO, "erro", "Consta como FORA do estoque", "falta"),
    E.NAO_CADASTRADO: (COR_NOVO, "novo", "NÃO CADASTRADO", "novo"),
    E.JA_LIDO: (COR_REPETIDO, "repetido", "Já lido nesta sessão", "aviso"),
    E.NO_ANIMAL: (COR_ERRO, "erro", "ESTÁ NUM ANIMAL do rebanho  –  nada mudou", "falta"),
}


def aplicar_estilos():
    st = ttk.Style()
    st.configure("Treeview", rowheight=24)
    st.configure("Modo.TRadiobutton", font=("Helvetica", 15, "bold"), padding=(2, 4))
    st.configure("Discreto.TLabel", foreground=COR_DISCRETA)
    # linha selecionada bem visível, com a tabela em foco ou não, no modo claro e no escuro
    st.map("Treeview", background=[("selected", COR_SELECAO)], foreground=[("selected", "white")])


def criar_tabela(pai, colunas, larguras, selecao="browse"):
    """Tabela (Treeview) com barra de rolagem e os estilos de linha padrão.

    Clicar no título de uma coluna ordena por ela (clicar de novo inverte).
    selecao="extended" permite marcar várias linhas (Shift+clique, Cmd+clique, Cmd+A).
    """
    quadro = ttk.Frame(pai)
    quadro.pack(fill="both", expand=True)
    tv = ttk.Treeview(quadro, columns=colunas, show="headings", selectmode=selecao)
    tv._ordem = None                     # (coluna, invertido) escolhida pelo usuário
    for c, w in zip(colunas, larguras):
        tv.heading(c, text=c, command=lambda c=c: ordenar(tv, c))
        tv.column(c, width=w, minwidth=40, anchor="w", stretch=True)
    if selecao == "extended":
        for tecla in ("<Command-a>", "<Control-a>"):
            tv.bind(tecla, lambda e: (tv.selection_set(tv.get_children()), "break")[1])
    sb = ttk.Scrollbar(quadro, orient="vertical", command=tv.yview)
    tv.configure(yscrollcommand=sb.set)
    sb.pack(side="right", fill="y")          # primeiro a barra: assim ela nunca é empurrada para fora
    tv.pack(side="left", fill="both", expand=True)
    for estilo, cor in (("novo", COR_NOVO), ("falta", COR_ERRO), ("ok", COR_OK),
                        ("aviso", COR_REPETIDO), ("saida", COR_SAIDA)):
        tv.tag_configure(estilo, foreground=cor)
    return tv


def cabecalhos(tv):
    return list(tv["columns"])


def linhas(tv):
    return [tv.item(i, "values") for i in tv.get_children()]


def limpar(tv):
    tv.delete(*tv.get_children())


def preencher(tv, linhas):
    """Troca o conteúdo da tabela por linhas = [(identificador, valores, estilos), ...].

    Diferente de limpar + inserir, mantém o que o usuário tinha: as linhas selecionadas, a posição
    da rolagem e a ordenação escolhida. Sem isso, cada leitura do bastão desmarcava tudo.
    """
    selecionadas = set(tv.selection())
    foco = tv.focus()
    topo = tv.yview()[0]
    tv.delete(*tv.get_children())
    for iid, valores, estilos in linhas:
        tv.insert("", "end", iid=iid, values=valores, tags=estilos)
    if tv._ordem:
        _aplicar_ordem(tv)
    manter = [i for i in tv.get_children() if i in selecionadas]
    if manter:
        tv.selection_set(manter)
    if foco and tv.exists(foco):
        tv.focus(foco)
    tv.yview_moveto(topo)


def _chave_de_ordem(texto):
    """Ordena números como números e datas dd/mm/aaaa como datas; o resto, como texto."""
    texto = str(texto).strip()
    try:
        return (0, float(texto.replace(" ", "")), "")
    except ValueError:
        pass
    try:
        from datetime import datetime
        return (1, datetime.strptime(texto[:16], "%d/%m/%Y %H:%M").timestamp(), "")
    except ValueError:
        return (2, 0, texto.casefold())


def _aplicar_ordem(tv):
    coluna, invertido = tv._ordem
    itens = sorted(tv.get_children(), key=lambda i: _chave_de_ordem(tv.set(i, coluna)), reverse=invertido)
    for posicao, item in enumerate(itens):
        tv.move(item, "", posicao)
    for c in tv["columns"]:
        tv.heading(c, text=c + ((" ▼" if invertido else " ▲") if c == coluna else ""))


def ordenar(tv, coluna):
    tv._ordem = (coluna, bool(tv._ordem and tv._ordem[0] == coluna and not tv._ordem[1]))
    _aplicar_ordem(tv)


