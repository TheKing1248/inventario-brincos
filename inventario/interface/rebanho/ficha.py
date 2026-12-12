"""Ficha do animal: dados (que podem ser corrigidos), linha do tempo, fazendas por onde passou e brincos."""

import tkinter as tk
from tkinter import ttk

from inventario import identificacao as ID
from inventario import rebanho as R
from inventario.interface import tema
from inventario.interface.util import data_br

CAMPOS = (("marca_fogo", "Marca de fogo"), ("nome", "Nome ou apelido"), ("sexo", "Sexo"), ("raca", "Raça"),
          ("categoria", "Categoria"), ("nascimento", "Nascimento"), ("pelagem", "Pelagem"), ("origem", "Origem"),
          ("pasto", "Pasto"), ("lote", "Lote"), ("observacao", "Observação"))


def abrir(app, animal_id):
    """Abre a ficha (uma janela por vez). Devolve a janela, com atributos usados nos testes."""
    if app.dialogo_aberto:
        return None
    a = R.animal(app.db, animal_id)
    if a is None:
        return None
    app.dialogo_aberto = True
    win = tk.Toplevel(app.root)
    win.title(f"Animal nº {animal_id}")
    win.transient(app.root)
    win.geometry("1040x640")
    win.minsize(860, 520)
    topo = ttk.Frame(win, padding=(14, 12, 14, 4))
    topo.pack(fill="x")
    lbl_titulo = ttk.Label(topo, font=("Helvetica", 18, "bold"))
    lbl_titulo.pack(anchor="w")
    lbl_onde = ttk.Label(topo, font=("Helvetica", 13))
    lbl_onde.pack(anchor="w")

    corpo = ttk.Frame(win, padding=(14, 6, 14, 12))
    corpo.pack(fill="both", expand=True)
    dados = ttk.LabelFrame(corpo, text=" Dados do animal ", padding=10)
    dados.pack(side="left", fill="y", padx=(0, 12))
    campos = {}
    for i, (chave, rotulo) in enumerate(CAMPOS):
        ttk.Label(dados, text=rotulo).grid(row=i, column=0, sticky="w", pady=3, padx=(0, 8))
        if chave == "sexo":
            w = ttk.Combobox(dados, width=20, state="readonly", values=["", *R.SEXOS.values()])
        elif chave == "categoria":
            w = ttk.Combobox(dados, width=20, values=R.CATEGORIAS)
        elif chave == "origem":
            w = ttk.Combobox(dados, width=20, values=R.ORIGENS)
        elif chave in ("raca", "pasto", "lote"):
            w = ttk.Combobox(dados, width=20, values=R.valores_usados(app.db, chave))
        else:
            w = ttk.Entry(dados, width=22)
        w.grid(row=i, column=1, pady=3, sticky="we")
        campos[chave] = w
    lbl_aviso = tk.Label(dados, text="", anchor="w", justify="left", wraplength=280)
    lbl_aviso.grid(row=len(CAMPOS), column=0, columnspan=2, sticky="we", pady=(6, 0))
    ttk.Label(dados, text="A fazenda só muda pela aba Transferir.\nCada correção fica anotada no histórico.",
              style="Discreto.TLabel", justify="left").grid(row=len(CAMPOS) + 2, column=0, columnspan=2, sticky="w",
                                                            pady=(6, 0))

    abas = ttk.Notebook(corpo)
    abas.pack(side="left", fill="both", expand=True)
    q_tempo, q_fazendas, q_brincos = (ttk.Frame(abas, padding=6) for _ in range(3))
    abas.add(q_tempo, text="Linha do tempo")
    abas.add(q_fazendas, text="Fazendas por onde passou")
    abas.add(q_brincos, text="Brincos")
    lbl_detalhe = ttk.Label(q_tempo, text="", wraplength=600, justify="left")
    lbl_detalhe.pack(side="bottom", fill="x", pady=(6, 0))      # o texto inteiro do evento selecionado
    tv_tempo = tema.criar_tabela(q_tempo, ("Data", "Evento", "Detalhes"), (125, 125, 400))

    def mostrar_detalhe(_=None):
        sel = tv_tempo.selection()
        valores = tv_tempo.item(sel[0], "values") if sel else None
        lbl_detalhe.config(text=f"{valores[1]} · {valores[0]}\n{valores[2]}" if valores
                           else "Clique num evento para ver o texto inteiro.")
    tv_tempo.bind("<<TreeviewSelect>>", mostrar_detalhe)
    mostrar_detalhe()
    tv_fazendas = tema.criar_tabela(q_fazendas, ("Fazenda", "Pasto", "Desde", "Até"), (220, 140, 130, 130))
    tv_brincos = tema.criar_tabela(q_brincos, ("Brinco", "Colocado em", "Retirado em", "Motivo"), (220, 130, 130, 150))

    def carregar():
        atual = R.animal(app.db, animal_id)
        lbl_titulo.config(text=f"Animal {R.resumo(atual)}")
        lbl_onde.config(text=f"Está em: {atual['fazenda'] or '(sem fazenda)'}"
                             + (f" · pasto {atual['pasto']}" if atual["pasto"] else "")
                             + f"   ·   situação: {atual['situacao']}")
        for chave, w in campos.items():
            valor = atual[chave] or ""
            if chave == "sexo":
                w.set(R.SEXOS.get(valor, ""))
            elif isinstance(w, ttk.Combobox):
                w.set(valor)
            else:
                w.delete(0, "end")
                w.insert(0, valor)
        tema.preencher(tv_tempo, [(str(e["id"]), (data_br(e["data"]), R.NOMES_EVENTOS.get(e["tipo"], e["tipo"]),
                                                  R.descrever_evento(e)), ())
                                  for e in R.linha_do_tempo(app.db, animal_id)])
        tema.preencher(tv_fazendas, [(str(i), (p["fazenda"], p["pasto"], data_br(p["desde"]),
                                               data_br(p["ate"]) if p["ate"] else "(está aqui)"),
                                      ("ok",) if p["ate"] is None else ())
                                     for i, p in enumerate(R.fazendas_por_onde_passou(app.db, animal_id))])
        tema.preencher(tv_brincos, [(str(b["id"]), (ID.formatar(b["tag"]), data_br(b["colocado_em"]),
                                                    data_br(b["retirado_em"]) if b["retirado_em"] else "(em uso)",
                                                    b["motivo"]), ("ok",) if b["retirado_em"] is None else ())
                                    for b in R.brincos_do_animal(app.db, animal_id)])

    def valores():
        novos = {chave: w.get() for chave, w in campos.items()}
        novos["sexo"] = next((k for k, v in R.SEXOS.items() if v == novos["sexo"]), "")
        return novos

    def salvar(_=None):
        try:
            mudou = R.corrigir_animal(app.db, animal_id, **valores())
        except R.ErroRebanho as e:
            lbl_aviso.config(text=str(e), fg=tema.COR_ERRO)
            return None
        lbl_aviso.config(text=f"{len(mudou)} dado(s) corrigido(s) e anotado(s) no histórico." if mudou
                         else "Nada foi alterado.", fg=tema.COR_OK if mudou else tema.COR_DISCRETA)
        carregar()
        return mudou

    def fechar(_=None):
        app.dialogo_aberto = False
        win.destroy()
        app.atualizar_tudo()

    botoes = ttk.Frame(dados)
    botoes.grid(row=len(CAMPOS) + 1, column=0, columnspan=2, sticky="e", pady=(8, 0))
    ttk.Button(botoes, text="Fechar (Esc)", command=fechar).pack(side="right")
    ttk.Button(botoes, text="Salvar correções", command=salvar).pack(side="right", padx=6)
    win.bind("<Escape>", fechar)
    win.protocol("WM_DELETE_WINDOW", fechar)
    win.campos, win.salvar, win.fechar = campos, salvar, fechar                         # para os testes
    win.tv_tempo, win.tv_fazendas, win.tv_brincos, win.lbl_onde = tv_tempo, tv_fazendas, tv_brincos, lbl_onde
    carregar()
    app.ativar_janela(win)
    return win
