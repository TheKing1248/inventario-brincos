"""Tela de carregamento: prepara tudo e abre direto, ou pergunta o que fazer se algo deu errado.

Etapas: pasta de dados, configuração, selo SHA-256, abertura do banco, verificação de integridade
e resumo. Terminadas, o programa abre direto, a menos que haja algo a decidir.
"""

import logging
import sys
import tkinter as tk
from dataclasses import dataclass, field
from datetime import datetime
from tkinter import ttk

from inventario import VERSAO, caminhos, recuperacao, registro
from inventario.armazenamento import integridade
from inventario.armazenamento.banco import Banco
from inventario.configuracao import Configuracao
from inventario.identificacao import formatar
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
    """Aparece por um instante e some sozinha. Só para e pergunta quando há algo a decidir: o programa
    caiu no meio de uma sessão, ou o banco tem problema. As preferências ficam em "Mais opções"."""
    ETAPAS = ("Preparando a pasta de dados", "Lendo as configurações", "Conferindo o selo SHA-256 do banco",
              "Abrindo o banco de dados", "Verificando a integridade do banco",
              "Conferindo se a última execução terminou bem", "Carregando o resumo")

    def __init__(self, root, ao_concluir):
        super().__init__(root)
        tema.aplicar_estilos(root)
        self.configure(bg=tema.FUNDO)
        self.root = root
        self.ao_concluir = ao_concluir
        self.prep = None
        self.title("Inventário de Brincos")
        self.resizable(False, False)
        self.protocol("WM_DELETE_WINDOW", self.cancelar)
        frm = ttk.Frame(self, padding=32)
        frm.pack()
        self.frm = frm
        ttk.Label(frm, text="Inventário de Brincos", style="Titulo.TLabel").pack(anchor="w")
        ttk.Label(frm, text=f"versão {VERSAO}", style="Discreto.TLabel").pack(anchor="w", pady=(0, 16))
        self.barra = ttk.Progressbar(frm, length=480, maximum=len(self.ETAPAS))
        self.barra.pack(anchor="w")
        self.lbl_etapa = ttk.Label(frm, style="Discreto.TLabel", wraplength=480)
        self.lbl_etapa.pack(anchor="w", pady=(8, 0))
        self._centralizar()
        self.after(50, lambda: self._etapa(0))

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
            self.lbl_etapa.config(text=f"✗  {self.ETAPAS[i]}: {e}", foreground=tema.COR_ERRO)
            # um defeito no meio do arquivo pode só aparecer depois de o banco abrir
            self._mostrar_falha(banco_com_defeito=i >= 3)
            return
        self.lbl_etapa.config(text=self.ETAPAS[i] + (f": {detalhe.lstrip('!')}" if detalhe else ""))
        self.barra["value"] = i + 1
        if i + 1 < len(self.ETAPAS):
            self.after(20, lambda: self._etapa(i + 1))
        elif not self.prep.verificacao["ok"] or (self.prep.interrupcao and self.prep.interrupcao["sessao"] is not None):
            self._mostrar_opcoes()
        else:
            self.after(150, self._comecar)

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

    # ---------- quando há algo a decidir ----------
    def _mostrar_opcoes(self):
        self.barra.pack_forget()
        self.lbl_etapa.pack_forget()
        r = self.prep.interrupcao
        if r and r["sessao"] is not None:
            self._pergunta_da_interrupcao(r)
        if not self.prep.verificacao["ok"]:
            self._caixa_falha = ttk.Frame(self.frm)
            self._caixa_falha.pack(fill="x")
            ttk.Label(self._caixa_falha, foreground=tema.COR_ERRO, wraplength=480, justify="left",
                      text="O banco de dados tem problemas. O melhor é colocar no lugar o backup mais recente. Os "
                           "arquivos atuais não são apagados.").pack(anchor="w", pady=(16, 8))
            ttk.Button(self._caixa_falha, text="Restaurar um backup…", style="Principal.TButton",
                       command=self._restaurar_e_recomecar).pack(side="left")
            if not r or r["sessao"] is None:
                ttk.Button(self._caixa_falha, text="Abrir assim mesmo", command=self._comecar).pack(side="left", padx=8)
        self._centralizar()

    def _pergunta_da_interrupcao(self, r):
        """O que estava em andamento quando o programa caiu, com um botão para cada saída."""
        s = r["sessao"]
        caixa = self._caixa_interrupcao = ttk.Frame(self.frm)
        caixa.pack(fill="x")
        ttk.Label(caixa, text="O programa foi fechado inesperadamente", style="Secao.TLabel").pack(anchor="w")
        modo = tema.MODOS.get(s["modo"] or "conferencia", ("", s["modo"]))[1]
        linhas = [f"“{s['nome']}” ({modo}) estava em andamento, com {r['brincos_lidos']} brinco(s) lido(s). "
                  "Todos estão salvos."]
        u = r["ultima_leitura"]
        if u is not None:
            linhas.append(f"O último gravado foi {formatar(u['tag'])}, às {u['ultima'][11:16]}. Se você leu outro "
                          "depois dele, leia de novo.")
        ttk.Label(caixa, text="\n".join(linhas), wraplength=480, justify="left").pack(anchor="w", pady=(6, 16))
        self.bt_retomar = ttk.Button(caixa, text="Retomar a sessão de onde parou", style="Principal.TButton",
                                     command=lambda: self._comecar("retomar"))
        self.bt_retomar.pack(fill="x")
        ttk.Button(caixa, text="Finalizar essa sessão", command=lambda: self._comecar("finalizar")
                   ).pack(fill="x", pady=(8, 0))
        self.bind("<Return>", lambda e: self._comecar("retomar"))

    def _comecar(self, acao="retomar"):
        prep = self.prep
        prep.acao_interrupcao = acao
        log.info("Início: modo=%s recuperação=%s", prep.config.get("modo"), acao if prep.interrupcao else "-")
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
            ttk.Button(self._caixa_falha, text="Restaurar um backup…", style="Principal.TButton",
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
        if hasattr(self, "_caixa_interrupcao"):
            self._caixa_interrupcao.destroy()
        self.barra.pack(anchor="w")
        self.lbl_etapa.config(foreground=tema.COR_DISCRETA)
        self.lbl_etapa.pack(anchor="w", pady=(8, 0))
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


