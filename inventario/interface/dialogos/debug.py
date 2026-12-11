"""Janela do modo debug: estado interno e todos os registros (log) em tempo real."""

import logging
import threading
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, ttk

from inventario import registro
from inventario.identificacao import formatar
from inventario.interface.util import abrir_no_finder

CATEGORIAS = ("Bluetooth", "Banco (SQL)", "Programa")


def abrir(app, ao_fechar):
    win = tk.Toplevel(app.root)
    win.title("Modo debug: tudo o que o programa está fazendo")
    win.geometry("1150x650")
    frm = ttk.Frame(win, padding=8)
    frm.pack(fill="both", expand=True)

    lbl_estado = ttk.Label(frm, font=("Menlo", 11), justify="left")
    lbl_estado.pack(anchor="w", pady=(0, 6))

    barra = ttk.Frame(frm)
    barra.pack(fill="x", pady=(0, 6))
    ttk.Label(barra, text="Nível:").pack(side="left")
    cb_nivel = ttk.Combobox(barra, width=9, state="readonly", values=("DEBUG", "INFO", "WARNING", "ERROR"))
    cb_nivel.set("DEBUG")
    cb_nivel.pack(side="left", padx=(2, 10))
    vars_cat = {}
    for nome in CATEGORIAS:
        vars_cat[nome] = tk.BooleanVar(value=True)
        ttk.Checkbutton(barra, text=nome, variable=vars_cat[nome],
                        command=lambda: redesenhar()).pack(side="left", padx=4)
    ttk.Label(barra, text="  Filtrar:").pack(side="left")
    var_filtro = tk.StringVar()
    ttk.Entry(barra, textvariable=var_filtro, width=18).pack(side="left", padx=2)
    var_pausa = tk.BooleanVar(value=False)
    ttk.Checkbutton(barra, text="Pausar", variable=var_pausa).pack(side="left", padx=8)
    ttk.Button(barra, text="Abrir arquivo de log",
               command=lambda: abrir_no_finder(registro.ARQ_LOG)).pack(side="right")
    ttk.Button(barra, text="Salvar cópia…", command=lambda: salvar()).pack(side="right", padx=4)
    ttk.Button(barra, text="Limpar", command=lambda: (registro.memoria.limpar(), redesenhar())).pack(side="right")

    quadro = ttk.Frame(frm)
    quadro.pack(fill="both", expand=True)
    txt = tk.Text(quadro, font=("Menlo", 11), wrap="none", state="disabled")
    sy = ttk.Scrollbar(quadro, orient="vertical", command=txt.yview)
    sx = ttk.Scrollbar(quadro, orient="horizontal", command=txt.xview)
    txt.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
    sy.pack(side="right", fill="y")
    sx.pack(side="bottom", fill="x")
    txt.pack(side="left", fill="both", expand=True)
    for nivel, cor in (("DEBUG", "#80868b"), ("WARNING", "#b26a00"), ("ERROR", "#c5221f"), ("CRITICAL", "#c5221f")):
        txt.tag_configure(nivel, foreground=cor)
    estado = {"ultimo": 0}

    def passa(reg):
        _, nivel, nome, texto = reg
        if nivel < logging.getLevelName(cb_nivel.get()):
            return False
        if not vars_cat[registro.categoria(nome)].get():
            return False
        filtro = var_filtro.get().strip().lower()
        return not filtro or filtro in texto.lower()

    def escrever(regs):
        linhas = [r for r in regs if passa(r)]
        if not linhas:
            return
        no_fim = txt.yview()[1] > 0.98
        txt.config(state="normal")
        for _, nivel, _, texto in linhas:
            txt.insert("end", texto + "\n", logging.getLevelName(nivel))
        excesso = int(txt.index("end-1c").split(".")[0]) - 5000
        if excesso > 0:
            txt.delete("1.0", f"{excesso + 1}.0")
        txt.config(state="disabled")
        if no_fim:
            txt.see("end")

    def redesenhar(*_):
        txt.config(state="normal")
        txt.delete("1.0", "end")
        txt.config(state="disabled")
        regs = registro.memoria.desde(0)
        if regs:
            estado["ultimo"] = regs[-1][0]
        escrever(regs)
        txt.see("end")

    def salvar():
        caminho = filedialog.asksaveasfilename(parent=win, defaultextension=".log",
                                               initialfile=f"debug {datetime.now():%Y-%m-%d %H%M}.log")
        if caminho:
            with open(caminho, "w", encoding="utf-8") as f:
                f.write(txt.get("1.0", "end"))

    def atualizar_estado():
        s = app.db.sessao(app.sessao_id) if app.sessao_id else None
        sessao = f"{s['id']} – {s['nome']} ({s['modo']})" if s else "(nenhuma)"
        lbl_estado.config(text=(
            f"Bastão:   {app.config.get('nome', '?')}  {app.config.get('endereco', '(nenhum)')}\n"
            f"Conexão:  {app.estado_conexao}\n"
            f"Sessão:   {sessao}    Modo atual: {app.var_modo.get()}    "
            f"Última tag: {formatar(app.ultima_tag) or '-'}\n"
            f"Eventos:  fila do Bluetooth={app.fila.qsize()}  registros de log={registro.memoria.contador}"
            f"  threads ativas={threading.active_count()}\n"
            f"Banco:    {app.db.caminho}\n"
            f"Log:      {registro.ARQ_LOG}"))

    def laco():
        if not win.winfo_exists():
            return
        regs = registro.memoria.desde(estado["ultimo"])
        if regs:
            estado["ultimo"] = regs[-1][0]
            if not var_pausa.get():
                escrever(regs)
        atualizar_estado()
        win.after(300, laco)

    def fechar():
        win.destroy()
        ao_fechar()

    cb_nivel.bind("<<ComboboxSelected>>", redesenhar)
    var_filtro.trace_add("write", redesenhar)
    win.protocol("WM_DELETE_WINDOW", fechar)
    redesenhar()
    laco()
    return win
