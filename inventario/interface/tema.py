"""Aparência: cores, sons, textos dos modos e dos resultados, estilos e tabela padrão."""

import sys
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from inventario import estoque as E

# cores com significado: o resultado de uma leitura
COR_OK = "#1e8e3e"
COR_REPETIDO = "#b26a00"
COR_NOVO = "#1a5fb4"
COR_NEUTRA = "#5f6368"
COR_SAIDA = "#6a1b9a"
COR_ERRO = "#c5221f"

# cores da janela
FUNDO = "#ffffff"
PAPEL = "#ffffff"            # tabelas e campos
TEXTO = "#1c2521"
COR_DISCRETA = "#66716b"     # texto de apoio
LINHA = "#dfe4e1"
COR_SUAVE = "#eff2f0"        # botões secundários e o que está sob o ponteiro
COR_FORTE = "#1f2d27"        # o botão principal de cada tela
COR_FORTE_ATIVA = "#3a5147"
COR_LATERAL = "#f6f8f7"
COR_LATERAL_ATIVA = "#e2e9e5"
COR_LATERAL_TEXTO = "#4c5852"
COR_SELECAO = "#cfe0d7"      # linha selecionada

# sons do macOS (/System/Library/Sounds)
SONS = {"ok": "Glass", "repetido": "Tink", "novo": "Hero", "erro": "Basso"}

MODOS = {  # modo: (rótulo do botão, nome da sessão, palavra do contador)
    "entrada": ("Entrada", "Entrada", "adicionados"),
    "saida": ("Saída", "Saída", "removidos"),
    "conferencia": ("Conferência", "Conferência", "conferidos"),
}

ESPACO = 32          # margem entre a borda da área de trabalho e o conteúdo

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


FAMILIA = "Helvetica Neue" if sys.platform == "darwin" else "TkDefaultFont"


def fonte(tamanho=13, peso="normal"):
    return (FAMILIA, tamanho, peso)


def _caixinhas(root, st):
    """Caixa de marcar com ✓ (a do tema mostra um X, que parece "desligado")."""
    if "Caixinha.indicator" in st.element_names():
        return                                  # já criada pela tela inicial: vale para a janela toda
    lado, imagens = 18, []
    for marcada in (False, True):
        img = tk.PhotoImage(master=root, width=lado + 6, height=lado)
        img.put(COR_FORTE_ATIVA if marcada else "#9aa39e", to=(0, 0, lado, lado))
        if marcada:
            for x, y in ((4, 8), (5, 9), (6, 10), (7, 11), (8, 10), (9, 9), (10, 8), (11, 7), (12, 6), (13, 5)):
                img.put("white", to=(x, y, x + 1, y + 3))
        else:
            img.put(PAPEL, to=(1, 1, lado - 1, lado - 1))
        imagens.append(img)
    root._imagens_da_caixinha = imagens         # sem esta referência o Tk perde as imagens
    st.element_create("Caixinha.indicator", "image", imagens[0], ("selected", imagens[1]))
    st.layout("TCheckbutton", [("Checkbutton.padding", {"sticky": "nswe", "children": [
        ("Caixinha.indicator", {"side": "left", "sticky": ""}), ("Checkbutton.label", {"side": "left"})]})])


def aplicar_estilos(root):
    """Um visual só, igual em qualquer computador: tema "clam" com as cores daqui, sempre claro.

    O tema nativo do macOS ignora as cores dos botões e muda sozinho para o modo escuro, o que
    deixaria as faixas coloridas e os textos sem contraste."""
    global FAMILIA
    if FAMILIA == "TkDefaultFont":
        FAMILIA = tkfont.nametofont("TkDefaultFont", root).actual("family")
    if root.tk.call("tk", "windowingsystem") == "aqua":
        try:                            # barra de título clara também com o macOS no modo escuro
            root.tk.call("::tk::unsupported::MacWindowStyle", "appearance", root._w, "aqua")
        except tk.TclError:
            pass
    root.tk_setPalette(background=FUNDO, foreground=TEXTO, activeBackground=COR_SUAVE, activeForeground=TEXTO,
                       highlightBackground=FUNDO, highlightColor=TEXTO, selectBackground=COR_SELECAO,
                       selectForeground=TEXTO, insertBackground=TEXTO, disabledForeground="#9aa39e")
    root.option_add("*Label.font", fonte())
    for parte, valor in (("background", PAPEL), ("foreground", TEXTO), ("selectBackground", COR_SELECAO),
                         ("selectForeground", TEXTO), ("font", fonte())):
        root.option_add(f"*TCombobox*Listbox.{parte}", valor)
    for classe in ("TEntry", "TCombobox"):
        root.option_add(f"*{classe}.font", fonte())
    st = ttk.Style(root)
    st.theme_use("clam")
    st.configure(".", background=FUNDO, foreground=TEXTO, font=fonte(), bordercolor=LINHA, lightcolor=FUNDO,
                 darkcolor=FUNDO, troughcolor=FUNDO, focuscolor=COR_FORTE_ATIVA, selectbackground=COR_SELECAO,
                 selectforeground=TEXTO, insertcolor=TEXTO, fieldbackground=PAPEL)
    st.configure("TButton", background=COR_SUAVE, bordercolor=COR_SUAVE, padding=(12, 6), relief="flat",
                 lightcolor=COR_SUAVE, darkcolor=COR_SUAVE, anchor="center")
    st.map("TButton", background=[("disabled", FUNDO), ("pressed", COR_SELECAO), ("active", LINHA)],
           foreground=[("disabled", "#9aa39e")], lightcolor=[("active", LINHA)], darkcolor=[("active", LINHA)])
    st.configure("Principal.TButton", background=COR_FORTE, foreground="white", bordercolor=COR_FORTE,
                 lightcolor=COR_FORTE, darkcolor=COR_FORTE, font=fonte(14, "bold"), padding=(18, 8))
    st.map("Principal.TButton", background=[("disabled", "#a9b3ae"), ("active", COR_FORTE_ATIVA)],
           foreground=[("disabled", "white")], bordercolor=[("disabled", "#a9b3ae")],
           lightcolor=[("disabled", "#a9b3ae"), ("active", COR_FORTE_ATIVA)],
           darkcolor=[("disabled", "#a9b3ae"), ("active", COR_FORTE_ATIVA)])
    st.configure("Link.TButton", background=FUNDO, bordercolor=FUNDO, lightcolor=FUNDO, darkcolor=FUNDO,
                 foreground=COR_DISCRETA, padding=(2, 4))
    st.map("Link.TButton", background=[("active", COR_SUAVE)], bordercolor=[("active", COR_SUAVE)])
    st.configure("Segmento.Toolbutton", background=FUNDO, bordercolor=FUNDO, foreground=COR_DISCRETA,
                 padding=(12, 6), relief="flat", anchor="center")
    st.map("Segmento.Toolbutton", background=[("selected", COR_LATERAL_ATIVA), ("active", COR_SUAVE)],
           foreground=[("selected", TEXTO)], bordercolor=[("selected", COR_LATERAL_ATIVA)],
           lightcolor=[("selected", COR_LATERAL_ATIVA)], darkcolor=[("selected", COR_LATERAL_ATIVA)])
    st.configure("Mais.TMenubutton", background=FUNDO, foreground=COR_DISCRETA, bordercolor=FUNDO, padding=(8, 6),
                 width=3, anchor="center", relief="flat", font=fonte(15, "bold"))
    st.map("Mais.TMenubutton", background=[("active", COR_SUAVE)])
    st.layout("Mais.TMenubutton", [("Menubutton.border", {"sticky": "nswe", "children": [
        ("Menubutton.padding", {"sticky": "nswe", "children": [("Menubutton.label", {"sticky": ""})]})]})])
    st.configure("TMenubutton", background=PAPEL, padding=(12, 6), relief="flat", arrowcolor=COR_DISCRETA)
    st.configure("TEntry", padding=6)
    st.configure("TCombobox", padding=5, arrowcolor=COR_DISCRETA, background=PAPEL)
    st.map("TCombobox", fieldbackground=[("disabled", FUNDO), ("readonly", PAPEL)],
           background=[("active", COR_SUAVE)], foreground=[("disabled", COR_DISCRETA)],
           selectbackground=[("readonly", PAPEL)], selectforeground=[("readonly", TEXTO)])
    for nome in ("TCheckbutton", "TRadiobutton"):
        st.configure(nome, indicatorbackground=PAPEL, indicatorforeground=COR_FORTE, padding=(2, 3))
        st.map(nome, background=[("active", FUNDO)])
    _caixinhas(root, st)
    st.configure("Titulo.TLabel", font=fonte(26, "bold"))
    st.configure("Secao.TLabel", font=fonte(14, "bold"))
    st.configure("Discreto.TLabel", foreground=COR_DISCRETA)
    st.configure("TNotebook", borderwidth=0)
    st.configure("TNotebook.Tab", padding=(12, 6), background=FUNDO)
    st.map("TNotebook.Tab", background=[("selected", PAPEL)])
    st.configure("Treeview", rowheight=32, background=PAPEL, fieldbackground=PAPEL, borderwidth=0, relief="flat")
    st.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])      # sem moldura em volta
    st.configure("Treeview.Heading", background=FUNDO, foreground=COR_DISCRETA, font=fonte(12), relief="flat",
                 padding=(4, 6))
    st.map("Treeview.Heading", background=[("active", COR_SUAVE)])
    # linha selecionada bem visível, com a tabela em foco ou não
    st.map("Treeview", background=[("selected", COR_SELECAO)], foreground=[("selected", TEXTO)])
    st.configure("Vertical.TScrollbar", background=LINHA, troughcolor=FUNDO, bordercolor=FUNDO, lightcolor=LINHA,
                 darkcolor=LINHA, arrowcolor=COR_DISCRETA)


def criar_tabela(pai, colunas, larguras, selecao="browse", titulos=True, so_com_linhas=False):
    """Tabela (Treeview) com barra de rolagem e os estilos de linha padrão.

    Clicar no título de uma coluna ordena por ela (clicar de novo inverte).
    selecao="extended" permite marcar várias linhas (Shift+clique, Cmd+clique, Cmd+A).
    titulos=False esconde os títulos; so_com_linhas=True só põe a tabela na tela quando há o que mostrar.
    Coluna sem nenhum valor não aparece (ver arrumar), nem as que estiverem em tv.ocultas.
    """
    quadro = ttk.Frame(pai)
    quadro.pack(fill="both", expand=True)
    tv = ttk.Treeview(quadro, columns=colunas, show="headings" if titulos else "", selectmode=selecao)
    tv.ocultas = ()
    tv._so_com_linhas = so_com_linhas
    tv._ordem = None                     # (coluna, invertido) escolhida pelo usuário
    for c, w in zip(colunas, larguras):
        tv.heading(c, text=c, anchor="w", command=lambda c=c: ordenar(tv, c))
        tv.column(c, width=w, minwidth=40, anchor="w", stretch=True)
    if selecao == "extended":
        for tecla in ("<Command-a>", "<Control-a>"):
            tv.bind(tecla, lambda e: (tv.selection_set(tv.get_children()), "break")[1])
    sb = ttk.Scrollbar(quadro, orient="vertical", command=tv.yview)

    def rolagem(inicio, fim):
        """A barra só aparece quando há o que rolar."""
        sb.set(inicio, fim)
        if float(inicio) <= 0 and float(fim) >= 1:
            sb.grid_remove()
        else:
            sb.grid()
    tv.configure(yscrollcommand=rolagem)
    quadro.columnconfigure(0, weight=1)
    quadro.rowconfigure(0, weight=1)
    tv.grid(row=0, column=0, sticky="nsew")
    sb.grid(row=0, column=1, sticky="ns")
    for estilo, cor in (("novo", COR_NOVO), ("falta", COR_ERRO), ("ok", TEXTO),
                        ("aviso", COR_REPETIDO), ("saida", COR_SAIDA), ("apagado", COR_DISCRETA)):
        tv.tag_configure(estilo, foreground=cor)
    arrumar(tv)
    return tv


def arrumar(tv):
    """Tira da tela o que não diz nada: colunas em que todas as linhas estão vazias e a tabela sem linhas."""
    itens = tv.get_children()
    colunas = tv["columns"]
    if itens:
        cheias = [any(v) for v in zip(*(map(str, tv.item(i, "values")) for i in itens))]
        visiveis = tuple(c for n, (c, cheia) in enumerate(zip(colunas, cheias))
                         if n == 0 or (cheia and c not in tv.ocultas))
        if tuple(tv["displaycolumns"]) != visiveis:
            tv["displaycolumns"] = visiveis
    if tv._so_com_linhas:
        if itens and not tv.master.winfo_manager():
            tv.master.pack(fill="both", expand=True)
        elif not itens:
            tv.master.pack_forget()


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
    arrumar(tv)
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


