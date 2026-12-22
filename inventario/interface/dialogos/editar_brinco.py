"""Janela para cadastrar ou editar um brinco (com chip ou visual)."""

import logging
import tkinter as tk
from tkinter import messagebox, ttk

from inventario import identificacao as ID
from inventario.bastao.protocolo import extrair_tag
from inventario.estoque import APLICADO_NO_ANIMAL, STATUS

log = logging.getLogger("inventario.app")


def abrir(app, tag, pai=None, ao_salvar=None):
    """tag=None abre em branco para cadastrar; aí o usuário escolhe o tipo e digita a identificação."""
    if app.dialogo_aberto:
        return
    app.dialogo_aberto = True
    try:
        _montar(app, tag, pai, ao_salvar)
    except Exception:
        app.dialogo_aberto = False      # sem isso, nenhum outro cadastro abriria mais
        raise


def _montar(app, tag, pai, ao_salvar):
    b = app.db.brinco(tag) if tag else None
    win = tk.Toplevel(pai or app.root)
    win.title("Editar brinco" if b else "Cadastrar brinco")
    win.transient(pai or app.root)
    win.resizable(False, False)
    frm = ttk.Frame(win, padding=24)
    frm.pack()
    lotes, locais = app.db.lotes_e_locais()
    tipo_atual = (b["tipo"] if b else None) or (ID.tipo_da_chave(tag) if tag else ID.ELETRONICO)

    # --- identificação ---
    if not tag:
        ttk.Label(frm, text="Tipo").grid(row=0, column=0, sticky="w", pady=5, padx=(0, 14))
    var_tipo = tk.StringVar(value=tipo_atual)
    caixa_tipo = ttk.Frame(frm)
    if not tag:                             # o tipo de um brinco lido já é sabido e não muda
        caixa_tipo.grid(row=0, column=1, sticky="w", pady=5, padx=(0, 14))
    for chave, rotulo in ID.TIPOS.items():
        ttk.Radiobutton(caixa_tipo, text=rotulo, value=chave, variable=var_tipo,
                        command=lambda: mostrar_tipo()).pack(side="left", padx=(0, 10))

    lbl_chip = ttk.Label(frm, text="Nº do chip (15 dígitos)")
    ent_chip = ttk.Entry(frm, width=34, font=("Menlo", 13))
    lbl_cor = ttk.Label(frm, text="Cor do brinco")
    cb_cor = ttk.Combobox(frm, width=32, values=ID.CORES_BRINCO, state="readonly")
    if tag:
        ent_chip.insert(0, ID.formatar(tag))
        ent_chip.config(state="readonly")
    cb_cor.set((b["cor"] if b and b["cor"] else None) or (ID.decompor_visual(tag) or ("",))[0]
               or ID.CORES_BRINCO[0])
    if tag and ID.e_visual(tag):
        cb_cor.config(state="disabled")

    campos = {}

    def linha(i, rotulo, chave, widget):
        ttk.Label(frm, text=rotulo).grid(row=i, column=0, sticky="w", pady=5, padx=(0, 14))
        widget.grid(row=i, column=1, pady=5, sticky="we")
        if b:
            widget.insert(0, b[chave] or "")
        campos[chave] = widget
    ent_numero = ttk.Entry(frm, width=34)
    linha(3, "Nº visual / gravado", "numero_visual", ent_numero)
    if tag and ID.e_visual(tag):
        ent_numero.config(state="readonly")    # número e cor formam a identificação: não mudam
    linha(4, "Descrição / nome", "descricao", ttk.Entry(frm, width=34))
    linha(5, "Lote", "lote", ttk.Combobox(frm, width=32, values=lotes))
    linha(6, "Local", "local", ttk.Combobox(frm, width=32, values=locais))
    cb_status = ttk.Combobox(frm, width=32, values=[s for s in STATUS if s != APLICADO_NO_ANIMAL], state="readonly")
    ttk.Label(frm, text="Situação").grid(row=7, column=0, sticky="w", pady=5, padx=(0, 14))
    cb_status.grid(row=7, column=1, pady=5, sticky="we")
    cb_status.set(b["status"] if b else "ativo")
    if b and b["status"] == APLICADO_NO_ANIMAL:
        cb_status.config(state="disabled")     # está num animal: só o módulo Rebanho muda a situação
    linha(8, "Observação", "observacao", ttk.Entry(frm, width=34))

    def mostrar_tipo():
        """Brinco com chip: mostra o nº do chip. Visual: mostra a cor (o número fica na linha de baixo)."""
        for w in (lbl_chip, ent_chip, lbl_cor, cb_cor):
            w.grid_remove()
        if var_tipo.get() == ID.ELETRONICO:
            lbl_chip.grid(row=1, column=0, sticky="w", pady=5, padx=(0, 14))
            ent_chip.grid(row=1, column=1, pady=5, sticky="we")
        else:
            lbl_cor.grid(row=2, column=0, sticky="w", pady=5, padx=(0, 14))
            cb_cor.grid(row=2, column=1, pady=5, sticky="we")

    def fechar(_=None):
        app.dialogo_aberto = False
        win.destroy()
        app.focar_entrada()

    def salvar(_=None):
        if tag:
            t = tag
        elif var_tipo.get() == ID.ELETRONICO:
            t = extrair_tag(ent_chip.get())
            if not t:
                messagebox.showwarning("Chip inválido", "Informe os 15 dígitos do chip.", parent=win)
                return
        else:
            t = ID.chave_visual(cb_cor.get(), ent_numero.get())
            if not t:
                messagebox.showwarning("Número inválido",
                                       "Informe o número gravado no brinco (letras e números, até 20).",
                                       parent=win)
                return
        if not tag and app.db.brinco(t):
            # sem isto, "Novo" com um número já existente apagaria os dados do brinco cadastrado
            messagebox.showwarning("Já cadastrado",
                                   f"O brinco {ID.formatar(t)} já está cadastrado.\n"
                                   "Para alterar, procure por ele em Brincos e use Editar.", parent=win)
            return
        dados = {k: w.get() for k, w in campos.items()}
        dados["status"] = cb_status.get()
        if ID.e_visual(t):
            dados.update(ID.campos_do_tipo(t))    # cor e número vêm da identificação
        app.db.salvar_brinco(t, **dados)
        log.info("Cadastro salvo: %s %s", t, dados)
        fechar()
        app.atualizar_tudo()
        if t == app.ultima_tag:
            app.painel.mostrar(app.painel.cor_ok, ID.formatar(t), "Cadastro salvo.")
        if ao_salvar:
            ao_salvar()

    mostrar_tipo()
    bt = ttk.Frame(frm)
    bt.grid(row=9, column=0, columnspan=2, sticky="e", pady=(18, 0))
    ttk.Button(bt, text="Cancelar", command=fechar).pack(side="left", padx=(0, 8))
    ttk.Button(bt, text="Salvar", command=salvar, style="Principal.TButton").pack(side="left")
    win.bind("<Return>", salvar)
    win.bind("<Escape>", fechar)
    win.protocol("WM_DELETE_WINDOW", fechar)
    app.ativar_janela(win, campos["descricao"] if tag else ent_chip)
