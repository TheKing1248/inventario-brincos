"""Tela de carregamento: prepara tudo, mostra cada etapa e oferece as opções de início.

Etapas: pasta de dados, configuração, selo SHA-256, abertura do banco, verificação de integridade
e resumo. Depois, o usuário escolhe como começar (ou começa direto, se desligou esta tela).
"""

import logging
import sys
import tkinter as tk
from dataclasses import dataclass, field
from datetime import datetime
from tkinter import ttk

from inventario import VERSAO, caminhos, estoque, recuperacao, registro
from inventario.armazenamento import integridade
from inventario.armazenamento.banco import Banco
from inventario.configuracao import Configuracao
from inventario.interface import tema

log = logging.getLogger("inventario.app")


@dataclass
class Preparacao:
    """O que a tela inicial preparou e o que o usuário escolheu, entregue à janela principal."""
    config: Configuracao
    db: Banco
    situacao_selo: str = "sem_selo"
    verificacao: dict = field(default_factory=lambda: {"ok": True, "estrutura": [], "consistencia": []})
    continuar_sessao: bool = True
    fazer_backup: bool = False
    interrupcao: dict = None          # resumo da execução anterior, se ela foi interrompida
    acao_interrupcao: str = "retomar"   # retomar | finalizar


class TelaInicial(tk.Toplevel):
    ETAPAS = ("Preparando a pasta de dados", "Lendo as configurações", "Conferindo o selo SHA-256 do banco",
              "Abrindo o banco de dados", "Verificando a integridade do banco",
              "Conferindo se a última execução terminou bem", "Carregando o resumo")

    def __init__(self, root, ao_concluir):
        super().__init__(root)
        self.root = root
        self.ao_concluir = ao_concluir
        self.prep = None
        self.title("Inventário de Brincos")
        self.resizable(False, False)
        self.protocol("WM_DELETE_WINDOW", self.cancelar)
        frm = ttk.Frame(self, padding=24)
        frm.pack()
        self.frm = frm
        ttk.Label(frm, text="🐄  Inventário de Brincos", font=("Helvetica", 24, "bold")).pack(anchor="w")
        ttk.Label(frm, text=f"versão {VERSAO}", foreground=tema.COR_NEUTRA).pack(anchor="w", pady=(0, 12))
        self.barra = ttk.Progressbar(frm, length=520, maximum=len(self.ETAPAS))
        self.barra.pack(anchor="w")
        self.rotulos = []
        for etapa in self.ETAPAS:
            lbl = ttk.Label(frm, text=f"○  {etapa}", foreground=tema.COR_NEUTRA)
            lbl.pack(anchor="w", pady=1)
            self.rotulos.append(lbl)
        self._centralizar()
        self.after(150, lambda: self._etapa(0))

    def _centralizar(self):
        self.update_idletasks()
        x = (self.winfo_screenwidth() - self.winfo_reqwidth()) // 2
        y = (self.winfo_screenheight() - self.winfo_reqheight()) // 3
        self.geometry(f"+{x}+{y}")
        self.focus_force()          # sem lift(): ver App.ativar_janela

    # ---------- carregamento, uma etapa por vez (a janela continua respondendo) ----------
    def _etapa(self, i):
        try:
            detalhe = self._executar(i)
        except Exception as e:
            log.exception("Falha ao iniciar na etapa %r", self.ETAPAS[i])
            self.rotulos[i].config(text=f"✗  {self.ETAPAS[i]}: {e}", foreground=tema.COR_ERRO)
            self._mostrar_falha(banco_com_defeito=i in (3, 4))
            return
        ok = detalhe is None or not detalhe.startswith("!")
        texto = f"{'✓' if ok else '⚠'}  {self.ETAPAS[i]}" + (f": {detalhe.lstrip('!')}" if detalhe else "")
        self.rotulos[i].config(text=texto, foreground=tema.COR_OK if ok else tema.COR_REPETIDO)
        self.barra["value"] = i + 1
        if i + 1 < len(self.ETAPAS):
            self.after(80, lambda: self._etapa(i + 1))
        elif (self.prep.config.get("mostrar_inicio", True) or not self.prep.verificacao["ok"]
              or self.prep.interrupcao):
            self._mostrar_opcoes()
        else:
            self.after(300, self._comecar)

    def _executar(self, i):
        if i == 0:
            caminhos.garantir_pasta_dados()
            return None
        if i == 1:
            self._config = Configuracao(caminhos.ARQ_CONFIG)
            registro.configurar(self._config.get("debug", False))
            log.info("Inventário de Brincos %s iniciado (Python %s, Tk %s)", VERSAO, sys.version.split()[0],
                     self.tk.call("info", "patchlevel"))
            return None
        if i == 2:
            self._selo, _ = integridade.conferir_selo(caminhos.ARQ_BANCO)
            return {"ok": "confere", "sem_selo": "primeira verificação", "sem_banco": "banco novo",
                    "diferente": "!o arquivo mudou desde o último fechamento"}[self._selo]
        if i == 3:
            self.prep = Preparacao(self._config, Banco(caminhos.ARQ_BANCO), self._selo)
            return None
        if i == 4:
            self.prep.verificacao = self.prep.db.verificar_integridade()
            v = self.prep.verificacao
            return "íntegro" if v["ok"] else "!" + "; ".join(v["estrutura"] + v["consistencia"])[:120]
        if i == 5:
            self.prep.interrupcao = recuperacao.interrupcao_anterior(self.prep.db)
            if self.prep.interrupcao is None:
                return "sim"
            return "!o programa foi fechado inesperadamente em " + _data_curta(self.prep.interrupcao["quando"])
        n, _ = self.prep.db.contagens()
        return f"{n} brincos cadastrados, {self.prep.db.em_estoque()} em estoque"

    # ---------- opções de início ----------
    def _mostrar_opcoes(self):
        prep, cfg = self.prep, self.prep.config
        caixa = ttk.LabelFrame(self.frm, text=" Como começar ", padding=12)
        caixa.pack(fill="x", pady=(16, 0))
        self._caixa_opcoes = caixa

        ttk.Label(caixa, text="Modo de leitura:").grid(row=0, column=0, sticky="w")
        self.var_modo = tk.StringVar(value=cfg.get("modo", "conferencia"))
        linha = ttk.Frame(caixa)
        linha.grid(row=0, column=1, sticky="w")
        for modo in estoque.MODOS:
            ttk.Radiobutton(linha, text=tema.MODOS[modo][1], value=modo, variable=self.var_modo).pack(side="left", padx=4)

        aberta = prep.db.sessao_aberta()
        self.var_continuar = tk.BooleanVar(value=True)
        self.var_acao = tk.StringVar(value="retomar")
        interrupcao = prep.interrupcao
        if interrupcao and interrupcao["sessao"] is not None:
            self._caixa_recuperacao(interrupcao)
            self.var_modo.set(interrupcao["sessao"]["modo"] or "conferencia")
        elif aberta:
            n = len(prep.db.leituras_sessao(aberta["id"]))
            ttk.Checkbutton(caixa, variable=self.var_continuar,
                            text=f"Continuar a sessão aberta “{aberta['nome']}” ({n} brincos lidos)"
                            ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(6, 0))
            self.var_modo.set(aberta["modo"] or "conferencia")

        self.var_conectar = tk.BooleanVar(value=cfg.get("conectar_auto", True))
        ttk.Checkbutton(caixa, variable=self.var_conectar, text="Conectar ao bastão automaticamente"
                        ).grid(row=2, column=0, columnspan=2, sticky="w", pady=(6, 0))
        tem_pasta = bool(cfg.get("pasta_backup"))
        self.var_backup = tk.BooleanVar(value=False)
        ttk.Checkbutton(caixa, variable=self.var_backup, state="normal" if tem_pasta else "disabled",
                        text="Fazer backup antes de começar" + ("" if tem_pasta else " (escolha a pasta em 📁 Banco de dados)")
                        ).grid(row=3, column=0, columnspan=2, sticky="w", pady=(2, 0))
        self.var_debug = tk.BooleanVar(value=cfg.get("debug", False))
        ttk.Checkbutton(caixa, variable=self.var_debug, text="Abrir com o modo debug"
                        ).grid(row=4, column=0, columnspan=2, sticky="w", pady=(2, 0))

        ult = cfg.get("ultimo_backup")
        info = f"Último backup: {ult}" if ult else "Nenhum backup feito ainda."
        if aberta is None:
            ultima = (prep.db.listar_sessoes() or [None])[0]
            if ultima:
                info += f"\nÚltima sessão: {ultima['nome']} ({ultima['animais']} brincos)"
        ttk.Label(self.frm, text=info, foreground=tema.COR_NEUTRA, justify="left").pack(anchor="w", pady=(10, 0))
        if not prep.verificacao["ok"]:
            ttk.Label(self.frm, foreground=tema.COR_ERRO, wraplength=520,
                      text="⚠ O banco de dados tem problemas. Recomendado: restaurar o backup mais recente "
                           "antes de continuar (📁 Banco de dados).").pack(anchor="w", pady=(8, 0))

        base = ttk.Frame(self.frm)
        base.pack(fill="x", pady=(14, 0))
        self.var_mostrar = tk.BooleanVar(value=cfg.get("mostrar_inicio", True))
        ttk.Checkbutton(base, text="Mostrar estas opções ao iniciar", variable=self.var_mostrar).pack(side="left")
        ttk.Button(base, text="Começar (Enter)", command=self._comecar).pack(side="right")
        self.bind("<Return>", lambda e: self._comecar())
        self._centralizar()

    def _caixa_recuperacao(self, r):
        """Destaque no topo das opções: o que estava em andamento quando o programa caiu."""
        s = r["sessao"]
        caixa = tk.Frame(self.frm, bg="#fff4e5", highlightbackground=tema.COR_REPETIDO, highlightthickness=2,
                         padx=12, pady=10)
        caixa.pack(fill="x", pady=(16, 0), before=self._caixa_opcoes)
        tk.Label(caixa, text="⚠  O programa foi fechado inesperadamente", bg="#fff4e5",
                 font=("Helvetica", 15, "bold"), fg="#8a4b00").pack(anchor="w")
        modo = tema.MODOS.get(s["modo"] or "conferencia", ("", s["modo"]))[1]
        linhas = [f"Última atividade: {_data_curta(r['quando'])}",
                  f"Sessão “{s['nome']}” ({modo}): {r['brincos_lidos']} brinco(s) lido(s) e salvo(s)."]
        u = r["ultima_leitura"]
        if u is not None:
            from inventario.identificacao import formatar
            linhas.append(f"Última leitura gravada: {formatar(u['tag'])} às {u['ultima'][11:16]}")
        opcoes = [f"lote {r['lote']}" if r["lote"] else "", f"local {r['local']}" if r["local"] else "",
                  f"motivo {r['motivo_saida']}" if (s["modo"] == "saida" and r["motivo_saida"]) else ""]
        if any(opcoes):
            linhas.append("Opções em uso: " + ", ".join(o for o in opcoes if o))
        linhas.append("Nenhuma leitura gravada foi perdida. Se o último brinco que você leu não aparece acima, "
                      "leia-o de novo.")
        tk.Label(caixa, text="\n".join(linhas), bg="#fff4e5", justify="left", wraplength=500).pack(anchor="w", pady=(4, 6))
        for valor, texto in (("retomar", "Retomar a sessão de onde parou (mesmo modo e opções)"),
                             ("finalizar", "Finalizar essa sessão agora (gera o relatório e a conferência)")):
            tk.Radiobutton(caixa, text=texto, value=valor, variable=self.var_acao, bg="#fff4e5",
                           anchor="w").pack(anchor="w")

    def _comecar(self):
        prep, cfg = self.prep, self.prep.config
        if hasattr(self, "var_modo"):      # o usuário viu as opções
            prep.acao_interrupcao = self.var_acao.get()
            cfg["modo"] = self.var_modo.get()
            cfg["conectar_auto"] = self.var_conectar.get()
            cfg["debug"] = self.var_debug.get()
            cfg["mostrar_inicio"] = self.var_mostrar.get()
            prep.continuar_sessao = self.var_continuar.get()
            prep.fazer_backup = self.var_backup.get()
            registro.ativar_debug(cfg["debug"])
            cfg.salvar()
        log.info("Início: modo=%s continuar=%s conectar=%s backup=%s recuperação=%s", cfg.get("modo"),
                 prep.continuar_sessao, cfg.get("conectar_auto", True), prep.fazer_backup,
                 prep.acao_interrupcao if prep.interrupcao else "-")
        self.destroy()
        self.ao_concluir(prep)

    # ---------- quando o banco não abre ----------
    def _mostrar_falha(self, banco_com_defeito):
        self._caixa_falha = ttk.Frame(self.frm)
        self._caixa_falha.pack(fill="x", pady=(12, 0))
        if banco_com_defeito:
            ttk.Label(self._caixa_falha, wraplength=520, foreground=tema.COR_ERRO,
                      text="O banco de dados não pôde ser aberto. Você pode colocar um backup no lugar: "
                           "os arquivos atuais não são apagados, ficam guardados numa pasta à parte."
                      ).pack(anchor="w", pady=(0, 8))
            ttk.Button(self._caixa_falha, text="♻️ Restaurar um backup…",
                       command=self._restaurar_e_recomecar).pack(side="left")
        ttk.Button(self._caixa_falha, text="Fechar", command=self.cancelar).pack(side="right")
        self._centralizar()

    def _restaurar_e_recomecar(self):
        from tkinter import filedialog, messagebox
        from inventario.armazenamento.banco import substituir_por_backup
        origem = filedialog.askopenfilename(
            title="Escolha o backup para restaurar", parent=self,
            initialdir=self._config.get("pasta_backup") or caminhos.PASTA_DADOS,
            filetypes=[("Banco de dados", "*.db"), ("Todos os arquivos", "*")])
        if not origem:
            return
        if self.prep:
            self.prep.db.fechar()
            self.prep = None
        try:
            guardados = substituir_por_backup(caminhos.ARQ_BANCO, origem)
        except Exception as e:
            log.exception("Restauração na tela inicial falhou")
            messagebox.showerror("Restaurar backup", str(e), parent=self)
            return
        recuperacao.descartar_marcador()            # o que estava em andamento era do banco antigo
        messagebox.showinfo("Backup restaurado",
                            f"Backup colocado no lugar. Os arquivos anteriores estão em:\n{guardados}", parent=self)
        self._caixa_falha.destroy()
        for lbl, etapa in list(zip(self.rotulos, self.ETAPAS))[2:]:
            lbl.config(text=f"○  {etapa}", foreground=tema.COR_NEUTRA)
        self._etapa(2)

    def cancelar(self):
        if self.prep:
            self.prep.db.fechar()
        self.root.destroy()


def preparar_sem_tela():
    """Mesma preparação, sem janela (usada nos testes)."""
    caminhos.garantir_pasta_dados()
    config = Configuracao(caminhos.ARQ_CONFIG)
    registro.configurar(config.get("debug", False))
    selo, _ = integridade.conferir_selo(caminhos.ARQ_BANCO)
    db = Banco(caminhos.ARQ_BANCO)
    return Preparacao(config, db, selo, db.verificar_integridade(), interrupcao=recuperacao.interrupcao_anterior(db))


def _data_curta(texto):
    try:
        return datetime.strptime(texto, "%Y-%m-%d %H:%M:%S").strftime("%d/%m/%Y às %H:%M")
    except (TypeError, ValueError):
        return texto or "?"


