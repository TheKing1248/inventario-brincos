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
    if app.dialogo_aberto:
        messagebox.showinfo("Restaurar", "Feche antes a ficha que está aberta.", parent=pai)
        return False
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
    app.registros = []              # Cmd+Z não pode apagar, no banco restaurado, um registro do banco antigo
    app.finalizada = None
    app.area_rebanho.banco_trocado()
    app.aba_conferencia.sessao_id = None
    aberta = app.db.sessao_aberta()
    if aberta:
        app.db.fechar_sessao(aberta["id"])
    app.db.selar()
    app.salvar_config()
    app.atualizar_tudo()
    app.painel.aguardando("A próxima leitura começa uma sessão nova.", "Backup restaurado")
    log.warning("Banco restaurado de %s (cópia anterior em %s)", origem, copia)
    messagebox.showinfo("Backup restaurado",
                        f"Restaurado e verificado: {texto_verificacao(resultado)}\n\n"
                        f"O banco anterior foi guardado em:\n{copia}", parent=pai)
    return True


def abrir(app):
    caminho = app.db.caminho
    win = tk.Toplevel(app.root)
    win.title("Backup e banco de dados")
    win.transient(app.root)
    win.resizable(False, False)
    frm = ttk.Frame(win, padding=24)
    frm.pack()
    ttk.Label(frm, text="Backup", style="Titulo.TLabel").pack(anchor="w")
    ttk.Label(frm, text="Uma cópia dos seus dados em outro lugar: pen drive, iCloud, Google Drive…",
              style="Discreto.TLabel").pack(anchor="w", pady=(2, 14))
    bk = ttk.Frame(frm)                     # o que se usa: preenchido mais abaixo
    bk.pack(fill="x")
    bt_detalhes = ttk.Button(frm, text="Detalhes do banco de dados ▾", style="Link.TButton",
                             command=lambda: alternar_detalhes())
    bt_detalhes.pack(anchor="w", pady=(18, 0))
    detalhes = ttk.Frame(frm)               # o que quase nunca se usa: arquivo, verificação e selo

    def alternar_detalhes():
        if detalhes.winfo_manager():
            detalhes.pack_forget()
        else:
            detalhes.pack(fill="x", pady=(8, 0), after=bt_detalhes)

    # --- localização ---
    ent = ttk.Entry(detalhes, width=70, font=("Menlo", 11))
    ent.insert(0, caminho)
    ent.config(state="readonly")
    ent.pack(anchor="w", pady=(0, 6))
    tam = os.path.getsize(caminho) / 1024 if os.path.exists(caminho) else 0
    n_brincos, n_leituras = app.db.contagens()
    ttk.Label(detalhes, text=f"{tam:.0f} KB  ·  {n_brincos} brincos cadastrados  ·  {n_leituras} leituras gravadas",
              style="Discreto.TLabel").pack(anchor="w")

    def copiar():
        app.root.clipboard_clear()
        app.root.clipboard_append(caminho)
        btn_copiar.config(text="Copiado ✓")

    bt = ttk.Frame(detalhes)
    bt.pack(fill="x", pady=(10, 0))
    ttk.Button(bt, text="Mostrar no Finder", command=lambda: abrir_no_finder(caminho)).pack(side="left")
    btn_copiar = ttk.Button(bt, text="Copiar caminho", command=copiar)
    btn_copiar.pack(side="left", padx=6)

    # --- integridade ---
    ig = ttk.Frame(detalhes)
    ig.pack(fill="x", pady=(16, 0))
    lbl_verif = ttk.Label(ig, wraplength=560)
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
                                 "(botão “Restaurar um backup…”).", parent=win)

    lbl_verif.config(text=app.ultima_verificacao or "Ainda não verificado nesta execução.")
    mostrar_selo()
    ttk.Button(ig, text="Verificar agora", command=verificar_agora).pack(anchor="w", pady=(8, 0))

    # --- backup ---
    lbl_ultimo = ttk.Label(bk, style="Secao.TLabel", wraplength=560)
    lbl_ultimo.pack(anchor="w")
    lbl_pasta = ttk.Label(bk, style="Discreto.TLabel", wraplength=560)
    lbl_pasta.pack(anchor="w", pady=(4, 0))
    var_auto = tk.BooleanVar(value=app.config.get("backup_auto", False))

    def mostrar():
        lbl_pasta.config(text=f"Pasta: {app.config['pasta_backup']}" if app.config.get("pasta_backup")
                         else "Nenhuma pasta escolhida: o programa pergunta no primeiro backup.")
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

    linha = ttk.Frame(bk)
    linha.pack(fill="x", pady=(14, 0))
    ttk.Button(linha, text="Fazer backup agora", command=backup_agora, style="Principal.TButton").pack(side="left")
    ttk.Button(linha, text="Restaurar um backup…",
               command=lambda: restaurar_backup(app, win) and mostrar_selo()).pack(side="left", padx=8)
    ttk.Checkbutton(bk, text=f"Fazer backup sozinho ao fechar o programa (guarda os {MANTER_BACKUPS_AUTOMATICOS} "
                             "mais recentes)", variable=var_auto, command=alternar_auto).pack(anchor="w", pady=(14, 0))
    pastas = ttk.Frame(bk)
    pastas.pack(fill="x", pady=(4, 0))
    ttk.Button(pastas, text="Mudar pasta…", command=escolher, style="Link.TButton").pack(side="left")
    ttk.Button(pastas, text="Abrir pasta", command=abrir_backup, style="Link.TButton").pack(side="left", padx=8)
    mostrar()

    ttk.Button(frm, text="Fechar", command=win.destroy).pack(anchor="e", side="bottom", pady=(16, 0))
    win.bind("<Escape>", lambda e: win.destroy())
    app.ativar_janela(win)
