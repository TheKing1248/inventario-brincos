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

# sons do macOS (/System/Library/Sounds)
SONS = {"ok": "Glass", "repetido": "Tink", "novo": "Hero", "erro": "Basso"}

MODOS = {  # modo: (rótulo do botão, nome da sessão, palavra do contador)
    "entrada": ("➕  Entrada (adicionar ao estoque)", "Entrada", "adicionados"),
    "saida": ("➖  Saída (remover do estoque)", "Saída", "removidos"),
    "conferencia": ("🔍  Conferência de estoque", "Conferência", "conferidos"),
}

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
}


def aplicar_estilos():
    st = ttk.Style()
    st.configure("Treeview", rowheight=24)
    st.configure("Modo.TRadiobutton", font=("Helvetica", 15, "bold"), padding=(4, 6))


def criar_tabela(pai, colunas, larguras, selecao="browse"):
    """Tabela (Treeview) com barra de rolagem e os estilos de linha padrão."""
    quadro = ttk.Frame(pai)
    quadro.pack(fill="both", expand=True)
    tv = ttk.Treeview(quadro, columns=colunas, show="headings", selectmode=selecao)
    for c, w in zip(colunas, larguras):
        tv.heading(c, text=c)
        tv.column(c, width=w, anchor="w", stretch=True)
    sb = ttk.Scrollbar(quadro, orient="vertical", command=tv.yview)
    tv.configure(yscrollcommand=sb.set)
    tv.pack(side="left", fill="both", expand=True)
    sb.pack(side="right", fill="y")
    for estilo, cor in (("novo", COR_NOVO), ("falta", COR_ERRO), ("ok", COR_OK),
                        ("aviso", COR_REPETIDO), ("saida", COR_SAIDA)):
        tv.tag_configure(estilo, foreground=cor)
    return tv


def cabecalhos(tv):
    return [tv.heading(c)["text"] for c in tv["columns"]]


def linhas(tv):
    return [tv.item(i, "values") for i in tv.get_children()]


def limpar(tv):
    tv.delete(*tv.get_children())


