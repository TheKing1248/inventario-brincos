"""Janela "Banco de dados": onde fica o arquivo, verificação de integridade e backup."""

import json
import logging
import os
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox, ttk

from inventario.armazenamento import integridade
from inventario.interface.util import abrir_no_finder

log = logging.getLogger("inventario.app")

MANTER_BACKUPS_AUTOMATICOS = 30


def texto_verificacao(resultado):
    if resultado["ok"]:
        return "Íntegro ✓  (estrutura do SQLite e consistência dos dados conferidas)"
    problemas = resultado["estrutura"] + resultado["consistencia"]
    tipo = "CORROMPIDO" if resultado["estrutura"] else "INCONSISTENTE"
    return f"{tipo}: " + "; ".join(problemas[:5]) + (" …" if len(problemas) > 5 else "")


def fazer_backup(app, pasta, automatico=False):
    """Faz o backup, verifica a cópia e registra a data.

    Devolve (caminho_criado, avisos). Levanta erro se a cópia sair corrompida.
    Backups automáticos guardam os MANTER_BACKUPS_AUTOMATICOS mais recentes; manuais nunca são apagados.
    """
    destino, avisos = app.db.backup(pasta, manter=MANTER_BACKUPS_AUTOMATICOS if automatico else None,
                                    automatico=automatico)
    app.config["ultimo_backup"] = f"{datetime.now():%d/%m/%Y %H:%M}  →  {os.path.basename(destino)}"
    app.config.salvar()
    return destino, avisos


def restaurar_backup(app, pai):
    """Escolhe um backup, guarda uma cópia do banco atual e substitui o conteúdo. Devolve True se restaurou."""
    origem = filedialog.askopenfilename(
        title="Escolha o backup para restaurar", parent=pai,
        initialdir=app.config.get("pasta_backup") or os.path.expanduser("~"),
        filetypes=[("Banco de dados", "*.db"), ("Todos os arquivos", "*")])
    if not origem:
        return False
    if os.path.abspath(origem) == os.path.abspath(app.db.caminho):
        messagebox.showerror("Restaurar", "Esse é o próprio banco em uso. Escolha um arquivo de backup.", parent=pai)
        return False
    defeitos = integridade.verificar_arquivo(origem)["estrutura"]     # antes de mexer em qualquer coisa
    if defeitos:
        messagebox.showerror("Restaurar", "Esse arquivo não é um backup válido:\n" + "\n".join(defeitos)
                             + "\n\nNada foi alterado.", parent=pai)
        return False
    if not messagebox.askyesno(
            "Restaurar backup",
            f"Substituir TODO o conteúdo atual pelo backup\n{os.path.basename(origem)}?\n\n"
            "Antes disso, uma cópia do banco atual é guardada na pasta dados/antes_de_restaurar.",
            parent=pai, icon="warning"):
        return False
    if app.sessao_id:
        app.db.fechar_sessao(app.sessao_id)
        app.sessao_id = None
    try:
        copia, _ = app.db.backup(os.path.join(os.path.dirname(app.db.caminho), "antes_de_restaurar"))
        resultado = app.db.restaurar(origem)
    except Exception as e:
        log.exception("Restauração falhou")
        messagebox.showerror("Restauração falhou", f"{e}\n\nO banco atual não foi alterado.", parent=pai)
        return False
    # o que apontava para sessões e brincos do banco anterior deixa de valer
    app.sessoes_do_uso.clear()
    app.ultima_tag = None
    app.aba_conferencia.sessao_id = None
    aberta = app.db.sessao_aberta()
    if aberta:
        app.db.fechar_sessao(aberta["id"])
    app.db.selar()
    app.salvar_config()
    app.atualizar_tudo()
    app.painel.aguardando("Backup restaurado. A próxima leitura começa uma sessão nova.")
    log.warning("Banco restaurado de %s (cópia anterior em %s)", origem, copia)
    messagebox.showinfo("Backup restaurado",
                        f"Restaurado e verificado: {texto_verificacao(resultado)}\n\n"
                        f"O banco anterior foi guardado em:\n{copia}", parent=pai)
    return True


def abrir(app):
    caminho = app.db.caminho
    win = tk.Toplevel(app.root)
    win.title("Banco de dados")
    win.transient(app.root)
    win.resizable(False, False)
    frm = ttk.Frame(win, padding=16)
    frm.pack()

    # --- localização ---
    ttk.Label(frm, text="O banco de dados fica neste arquivo:", font=("Helvetica", 13, "bold")).pack(anchor="w")
    ent = ttk.Entry(frm, width=90, font=("Menlo", 11))
    ent.insert(0, caminho)
    ent.config(state="readonly")
    ent.pack(anchor="w", pady=6)
    tam = os.path.getsize(caminho) / 1024 if os.path.exists(caminho) else 0
    n_brincos, n_leituras = app.db.contagens()
    ttk.Label(frm, text=f"{tam:.0f} KB  ·  {n_brincos} brincos cadastrados  ·  "
                        f"{n_leituras} leituras gravadas").pack(anchor="w")

    def copiar():
        app.root.clipboard_clear()
        app.root.clipboard_append(caminho)
        btn_copiar.config(text="Copiado ✓")

    bt = ttk.Frame(frm)
    bt.pack(fill="x", pady=(10, 0))
    ttk.Button(bt, text="📂 Abrir localização no Finder", command=lambda: abrir_no_finder(caminho)).pack(side="left")
    btn_copiar = ttk.Button(bt, text="Copiar caminho", command=copiar)
    btn_copiar.pack(side="left", padx=6)

    # --- integridade ---
    ig = ttk.LabelFrame(frm, text=" Integridade ", padding=10)
    ig.pack(fill="x", pady=(16, 0))
    lbl_verif = ttk.Label(ig, wraplength=760)
    lbl_verif.pack(anchor="w")
    lbl_selo = ttk.Label(ig, font=("Menlo", 11))
    lbl_selo.pack(anchor="w", pady=(4, 0))

    def mostrar_selo():
        try:
            with open(integridade.caminho_selo(caminho), encoding="utf-8") as f:
                selo = json.load(f)
            lbl_selo.config(text=f"Selo SHA-256 ({selo['selado_em']}):\n{selo['sha256']}")
        except (OSError, ValueError, KeyError):
            lbl_selo.config(text="Selo SHA-256: ainda não gerado (é gerado ao fim de cada sessão).")

    def verificar_agora():
        resultado = app.db.verificar_integridade()
        lbl_verif.config(text="Resultado: " + texto_verificacao(resultado))
        if resultado["ok"]:
            app.db.selar()
            mostrar_selo()
        else:
            messagebox.showerror("Problema no banco", texto_verificacao(resultado) +
                                 "\n\nRecomendado: restaurar o backup mais recente "
                                 "(botão “Restaurar backup…”, logo abaixo).", parent=win)

    lbl_verif.config(text=app.ultima_verificacao or "Ainda não verificado nesta execução.")
    mostrar_selo()
    ttk.Button(ig, text="🔎 Verificar integridade agora", command=verificar_agora).pack(anchor="w", pady=(8, 0))

    # --- backup ---
    bk = ttk.LabelFrame(frm, text=" Backup ", padding=10)
    bk.pack(fill="x", pady=(16, 0))
    ttk.Label(bk, text="Pasta de backup (pode ser um pen drive, Google Drive, iCloud…):").pack(anchor="w")
    ent_pasta = ttk.Entry(bk, width=88, font=("Menlo", 11))
    ent_pasta.pack(anchor="w", pady=4)
    lbl_ultimo = ttk.Label(bk)
    lbl_ultimo.pack(anchor="w")
    var_auto = tk.BooleanVar(value=app.config.get("backup_auto", False))

    def mostrar():
        ent_pasta.config(state="normal")
        ent_pasta.delete(0, "end")
        ent_pasta.insert(0, app.config.get("pasta_backup") or "(nenhuma pasta escolhida)")
        ent_pasta.config(state="readonly")
        ult = app.config.get("ultimo_backup")
        lbl_ultimo.config(text=f"Último backup: {ult}" if ult else "Nenhum backup feito ainda.")

    def escolher():
        pasta = filedialog.askdirectory(title="Escolha a pasta de backup", parent=win,
                                        initialdir=app.config.get("pasta_backup") or os.path.expanduser("~"))
        if pasta:
            app.config["pasta_backup"] = pasta
            app.config.salvar()
            log.info("Pasta de backup escolhida: %s", pasta)
            mostrar()
        return bool(pasta)

    def backup_agora():
        if not app.config.get("pasta_backup") and not escolher():
            return
        try:
            destino, avisos = fazer_backup(app, app.config["pasta_backup"])
        except Exception as e:
            log.exception("Backup falhou")
            messagebox.showerror("Backup falhou", str(e), parent=win)
            return
        mostrar()
        texto = f"Backup salvo e verificado:\n{destino}"
        if avisos:
            texto += "\n\nAtenção, o banco tem inconsistências (o backup foi feito assim mesmo):\n" + "\n".join(avisos)
        messagebox.showinfo("Backup feito", texto, parent=win)

    def abrir_backup():
        pasta = app.config.get("pasta_backup")
        if pasta and os.path.isdir(pasta):
            abrir_no_finder(pasta, selecionar=False)

    def alternar_auto():
        if var_auto.get() and not app.config.get("pasta_backup") and not escolher():
            var_auto.set(False)
        app.config["backup_auto"] = var_auto.get()
        app.config.salvar()

    bbk = ttk.Frame(bk)
    bbk.pack(fill="x", pady=(6, 0))
    ttk.Button(bbk, text="Escolher pasta…", command=escolher).pack(side="left")
    ttk.Button(bbk, text="💾 Fazer backup agora", command=backup_agora).pack(side="left", padx=6)
    ttk.Button(bbk, text="Abrir pasta de backup", command=abrir_backup).pack(side="left")
    ttk.Button(bbk, text="♻️ Restaurar backup…",
               command=lambda: restaurar_backup(app, win) and mostrar_selo()).pack(side="left", padx=6)
    ttk.Checkbutton(bk, text=f"Fazer backup automático ao fechar o programa "
                             f"(guarda os {MANTER_BACKUPS_AUTOMATICOS} mais recentes)",
                    variable=var_auto, command=alternar_auto).pack(anchor="w", pady=(8, 0))
    mostrar()

    ttk.Button(frm, text="Fechar", command=win.destroy).pack(anchor="e", pady=(12, 0))
    win.bind("<Escape>", lambda e: win.destroy())
    app.ativar_janela(win)
