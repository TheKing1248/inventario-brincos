"""Janela para digitar vários brincos em sequência, só com o teclado.

Abre de dois lugares, com a mesma tela e as mesmas teclas:
    tela principal, "Digitar brincos" (F3)   cada Enter vale como uma leitura no modo atual
                                             (Entrada adiciona, Saída remove, Conferência confere)
    aba Cadastro, "Inserir brincos"          cada Enter só cadastra o brinco, sem leitura nem sessão

    digitar o número  ->  Enter grava e já deixa o campo pronto para o próximo
    setas             ->  trocam a cor (brinco visual)
    F2                ->  alterna entre brinco visual e brinco com chip
    Cmd/Ctrl+Z        ->  apaga o último inserido
    clicar numa linha da lista e "Apagar"  ->  apaga aquele brinco

As leituras do bastão também aparecem aqui (a janela abre sozinha na primeira leitura).
    Esc               ->  fecha

Nenhum aviso em janela separada: o resultado de cada inserção aparece na própria janela,
para não ser preciso tirar a mão do teclado numérico.
"""

import logging
import tkinter as tk
from tkinter import ttk

from inventario import identificacao as ID
from inventario.bastao.protocolo import extrair_tag
from inventario.interface import tema

log = logging.getLogger("inventario.app")

# cor de fundo e cor do texto de cada cor de brinco
CORES_TELA = {
    "Amarelo": ("#f4c20d", "black"), "Azul": ("#1a5fb4", "white"), "Vermelho": ("#c5221f", "white"),
    "Verde": ("#1e8e3e", "white"), "Laranja": ("#e8710a", "black"), "Branco": ("#f5f5f5", "black"),
    "Preto": ("#202124", "white"), "Rosa": ("#f28cb1", "black"), "Roxo": ("#6a1b9a", "white"),
}

COR_DESTAQUE = "#00b7ff"      # contorno da cor escolhida: aparece no modo claro e no escuro


O_QUE_O_ENTER_FAZ = {
    "entrada": "Cada brinco digitado ENTRA no estoque.",
    "saida": "Cada brinco digitado SAI do estoque.",
    "conferencia": "Cada brinco digitado é marcado como CONFERIDO.",
}


def abrir(app, pai=None, sessao=False):
    """Abre a janela (uma por vez) e devolve o objeto que a controla."""
    if app.dialogo_aberto:
        return None
    app.dialogo_aberto = True
    try:
        return CadastroRapido(app, pai, sessao)
    except Exception:
        app.dialogo_aberto = False
        raise


class CadastroRapido:
    def __init__(self, app, pai=None, sessao=False):
        self.app = app
        self.sessao = sessao                    # True: cada Enter é uma leitura no modo atual
        self.aberta = True
        self.registros = []                     # o que foi inserido nesta janela, na ordem: ver _anotar
        self._seq = 0
        cfg = app.config
        self.tipo = cfg.get("rapido_tipo") if cfg.get("rapido_tipo") in ID.TIPOS else ID.VISUAL
        self.cor = cfg.get("rapido_cor") if cfg.get("rapido_cor") in ID.CORES_BRINCO else ID.CORES_BRINCO[0]

        self.win = win = tk.Toplevel(pai or app.root)
        win.title("Digitar brincos" if sessao else "Cadastro rápido de brincos")
        win.transient(pai or app.root)
        win.resizable(False, False)
        frm = ttk.Frame(win, padding=16)
        frm.pack(fill="both", expand=True)

        self.lbl_modo = ttk.Label(frm, font=("Helvetica", 14, "bold"))
        if sessao:
            self.lbl_modo.pack(anchor="w", pady=(0, 10))

        # --- tipo ---
        topo = ttk.Frame(frm)
        topo.pack(fill="x")
        self.var_tipo = tk.StringVar(value=self.tipo)
        for chave, rotulo in ((ID.VISUAL, "Visual (número + cor)"), (ID.ELETRONICO, "Com chip (15 dígitos)")):
            ttk.Radiobutton(topo, text=rotulo, value=chave, variable=self.var_tipo, takefocus=0,
                            command=lambda: self.definir_tipo(self.var_tipo.get())).pack(side="left", padx=(0, 14))
        ttk.Label(topo, text="F2 troca o tipo", style="Discreto.TLabel").pack(side="right")

        # --- cor: uma faixa com todas as cores; a escolhida fica destacada ---
        self.caixa_cores = ttk.Frame(frm)
        self.caixa_cores.pack(fill="x", pady=(12, 0))
        self.amostras = {}
        for cor in ID.CORES_BRINCO:
            fundo, texto = CORES_TELA[cor]
            a = tk.Label(self.caixa_cores, text=cor, bg=fundo, fg=texto, width=10, pady=6, bd=0,
                         highlightthickness=4, font=("Helvetica", 12))
            a.pack(side="left", padx=2)
            a.bind("<Button-1>", lambda e, c=cor: self.definir_cor(c))
            self.amostras[cor] = a

        # --- número ---
        self.lbl_numero = ttk.Label(frm, font=("Helvetica", 12))
        self.lbl_numero.pack(anchor="w", pady=(14, 2))
        self.var_numero = tk.StringVar()
        self.ent = tk.Entry(frm, textvariable=self.var_numero, font=("Menlo", 34), justify="center", width=18)
        self.ent.pack(fill="x")

        # --- resultado da última inserção ---
        self.lbl_resultado = tk.Label(frm, text="Digite o número e aperte Enter" + (", ou leia com o bastão." if sessao else "."),
                                      fg="white", bg=tema.COR_NEUTRA, font=("Helvetica", 18, "bold"), pady=10)
        self.lbl_resultado.pack(fill="x", pady=(10, 0))

        # --- o que vale para todos os inseridos ---
        extra = ttk.Frame(frm)
        if not sessao:                          # na sessão, lote e local vêm das opções do modo Entrada
            extra.pack(fill="x", pady=(12, 0))
        lotes, locais = app.db.lotes_e_locais()
        ttk.Label(extra, text="Lote:").pack(side="left")
        self.cb_lote = ttk.Combobox(extra, width=14, values=lotes, takefocus=0)
        self.cb_lote.pack(side="left", padx=(4, 14))
        ttk.Label(extra, text="Local:").pack(side="left")
        self.cb_local = ttk.Combobox(extra, width=14, values=locais, takefocus=0)
        self.cb_local.pack(side="left", padx=4)
        self.cb_lote.set(cfg.get("rapido_lote", ""))
        self.cb_local.set(cfg.get("rapido_local", ""))
        ttk.Label(extra, text="(opcionais; valem para todos)", style="Discreto.TLabel").pack(side="left", padx=8)

        # --- inseridos nesta janela ---
        cab = ttk.Frame(frm)
        cab.pack(fill="x", pady=(14, 4))
        self.lbl_contador = ttk.Label(cab, font=("Helvetica", 13, "bold"))
        self.lbl_contador.pack(side="left")
        ttk.Button(cab, text="Fechar (Esc)", command=self.fechar, takefocus=0).pack(side="right")
        self.bt_apagar = ttk.Button(cab, text="Apagar último", command=self.apagar, takefocus=0, width=18)
        self.bt_apagar.pack(side="right", padx=6)
        caixa = ttk.Frame(frm, height=150)
        caixa.pack(fill="both", expand=True)
        caixa.pack_propagate(False)
        self.tv = tema.criar_tabela(caixa, *((("Brinco", "Resultado"), (230, 310)) if sessao
                                             else (("Brinco", "Lote", "Local"), (300, 120, 120))))
        self.tv.configure(takefocus=0)
        self.tv.bind("<<TreeviewSelect>>", lambda e: self._contar())
        for tecla in ("<Delete>", "<BackSpace>"):
            self.tv.bind(tecla, self.apagar)
        self.tv.bind("<Key>", self._tecla_na_lista)

        ttk.Label(frm, text="Enter grava e passa para o próximo  ·  setas trocam a cor  ·  "
                            "Cmd+Z apaga o último  ·  Esc fecha",
                  style="Discreto.TLabel").pack(anchor="w", pady=(8, 0))

        # --- teclado ---
        for tecla in ("<Return>", "<KP_Enter>"):
            win.bind(tecla, self.inserir)
        for tecla, passo in (("<Down>", 1), ("<Right>", 1), ("<Up>", -1), ("<Left>", -1)):
            self.ent.bind(tecla, lambda e, p=passo: self._seta(p))
        win.bind("<F2>", lambda e: self.alternar_tipo())
        for tecla in ("<Command-z>", "<Control-z>"):
            win.bind(tecla, lambda e: self.desfazer())
        win.bind("<F3>", lambda e: "break")      # já está aberta
        win.bind("<Escape>", self.fechar)
        win.protocol("WM_DELETE_WINDOW", self.fechar)

        self.definir_tipo(self.tipo)
        self._contar()
        app.ativar_janela(win)
        self.ent.focus_set()

    # ------------------------- tipo e cor -------------------------
    def definir_tipo(self, tipo):
        self.tipo = tipo
        self.var_tipo.set(tipo)
        visual = tipo == ID.VISUAL
        self._pintar_cores()
        self.ent.focus_set()

    def alternar_tipo(self):
        self.definir_tipo(ID.ELETRONICO if self.tipo == ID.VISUAL else ID.VISUAL)
        return "break"

    def definir_cor(self, cor):
        if self.tipo != ID.VISUAL:
            return
        self.cor = cor
        self._pintar_cores()
        self.ent.focus_set()

    def mudar_cor(self, passo):
        """Passa para a cor seguinte (passo=1) ou anterior (passo=-1), dando a volta na lista."""
        i = ID.CORES_BRINCO.index(self.cor)
        self.definir_cor(ID.CORES_BRINCO[(i + passo) % len(ID.CORES_BRINCO)])

    def _seta(self, passo):
        self.mudar_cor(passo)
        return "break"          # a seta não mexe no cursor do campo

    def _pintar_cores(self):
        visual = self.tipo == ID.VISUAL
        self.lbl_numero.config(text=f"Número gravado no brinco  ·  cor: {self.cor}" if visual
                               else "Número do chip (15 dígitos)")
        for cor, a in self.amostras.items():
            fundo, texto = CORES_TELA[cor]
            escolhida = visual and cor == self.cor
            a.config(bg=fundo if visual else "#9aa0a6", fg=texto if visual else "#e8eaed",
                     highlightbackground=COR_DESTAQUE if escolhida else self.win.cget("bg"),
                     highlightcolor=COR_DESTAQUE if escolhida else self.win.cget("bg"),
                     font=("Helvetica", 12, "bold" if escolhida else "normal"),
                     text=f"▶ {cor}" if escolhida else cor)

    # ------------------------- inserir e desfazer -------------------------
    def inserir(self, _=None):
        texto = self.var_numero.get().strip()
        if not texto:
            return "break"
        if self.tipo == ID.VISUAL:
            chave = ID.chave_visual(self.cor, texto)
            problema = "Número inválido: use só letras e números (até 20)."
        else:
            chave = extrair_tag(texto) if len(ID.normalizar_numero(texto)) == 15 else None
            problema = "O chip precisa ter exatamente 15 dígitos."
        if not chave:
            return self._recusar(problema)
        if self.sessao:
            return self._registrar_leitura(chave, texto)
        if self.app.db.brinco(chave):
            return self._recusar(f"{ID.formatar(chave)} já está cadastrado. Nada foi gravado.")
        lote, local = self.cb_lote.get().strip(), self.cb_local.get().strip()
        self.app.db.salvar_brinco(chave, lote=lote, local=local, status="ativo")
        log.info("Cadastro rápido: %s (lote=%r, local=%r)", chave, lote, local)
        self._anotar(chave, (ID.formatar(chave), lote, local))
        self.var_numero.set("")
        self._avisar(tema.COR_OK, f"✓ {ID.formatar(chave)} cadastrado")
        self._contar()
        self.app.som("ok")
        self.app.atualizar_tudo()
        self.ent.focus_set()
        return "break"

    def _registrar_leitura(self, chave, texto):
        """Modo sessão: o brinco digitado passa pelo mesmo caminho de uma leitura do bastão."""
        cor, titulo = self.app.registrar_digitado(chave, texto)     # já toca o som e atualiza a tela
        self.var_numero.set("")
        self.mostrar_leitura(chave, cor, titulo)
        self.ent.focus_set()
        return "break"

    def mostrar_leitura(self, chave, cor, titulo):
        """Uma leitura da sessão (digitada aqui ou vinda do bastão) entra na lista e na faixa de resultado."""
        feito = self.app.ultimo_registro or {}
        self._anotar(chave, (ID.formatar(chave), titulo), feito.get("leitura_id"), feito.get("anterior"))
        self._avisar(cor, f"{ID.formatar(chave)}  ·  {titulo}")
        self._contar()

    def _anotar(self, chave, valores, leitura_id=None, anterior=None):
        self._seq += 1
        iid = f"r{self._seq}"
        self.registros.append({"iid": iid, "tag": chave, "leitura_id": leitura_id, "anterior": anterior})
        self.tv.selection_set(())
        self.tv.insert("", 0, iid=iid, values=valores)

    @property
    def inseridos(self):
        return [r["tag"] for r in self.registros]

    def _recusar(self, motivo):
        self._avisar(tema.COR_ERRO, motivo)
        self.ent.focus_set()
        self.ent.selection_range(0, "end")      # o próximo dígito já substitui o número recusado
        self.ent.icursor("end")
        self.app.som("erro")
        return "break"

    # ------------------------- apagar -------------------------
    def _alvo(self):
        """O registro a apagar: a linha selecionada na lista, ou o último inserido."""
        sel = self.tv.selection()
        if sel:
            return next((r for r in self.registros if r["iid"] == sel[0]), None)
        return self.registros[-1] if self.registros else None

    def apagar(self, _=None, ultimo=False):
        """Apaga um brinco inserido nesta janela (o selecionado, ou o último) e desfaz o que ele mudou.

        Na sessão: a leitura sai do histórico e o brinco volta a ser o que era antes dela (some do
        cadastro se foi criado por ela). Leituras posteriores do mesmo brinco, feitas nesta janela,
        saem junto, porque dependiam da que foi apagada."""
        alvo = (self.registros[-1] if self.registros else None) if ultimo else self._alvo()
        if alvo is None:
            return "break"
        posicao = self.registros.index(alvo)
        juntos = [alvo] + [r for r in self.registros[posicao + 1:] if r["tag"] == alvo["tag"]]
        if self.sessao:
            self.app.desfazer_leituras(alvo["tag"], [r["leitura_id"] for r in juntos], alvo["anterior"])
        else:
            self.app.db.excluir_brinco(alvo["tag"])
            log.info("Cadastro rápido: %s apagado", alvo["tag"])
            self.app.atualizar_tudo()
        for r in juntos:
            self.registros.remove(r)
            if self.tv.exists(r["iid"]):
                self.tv.delete(r["iid"])
        self._avisar(tema.COR_REPETIDO, f"Apagado: {ID.formatar(alvo['tag'])}")
        self._contar()
        self.ent.focus_set()
        return "break"

    def desfazer(self):
        """Cmd+Z: apaga o último inserido, mesmo que haja outra linha selecionada."""
        return self.apagar(ultimo=True)

    def _tecla_na_lista(self, evento):
        """Com a lista em foco (depois de um clique), o que for digitado vai para o campo do número."""
        if evento.char and evento.char.isalnum():
            self.ent.focus_set()
            self.ent.insert("end", evento.char)
            return "break"
        return None

    def _avisar(self, cor, texto):
        self.lbl_resultado.config(text=texto, bg=cor)

    def _contar(self):
        n = len(self.registros)
        self.lbl_contador.config(text=f"{n} nesta janela  ·  Em estoque: {self.app.db.em_estoque()}")
        self.bt_apagar.config(text="Apagar selecionado" if self.tv.selection() else "Apagar último")
        self.bt_apagar.state(["!disabled"] if n else ["disabled"])
        if self.sessao:                         # o modo pode ser trocado na tela principal com a janela aberta
            modo = self.app.var_modo.get()
            self.lbl_modo.config(text=f"{tema.MODOS[modo][0]}   {O_QUE_O_ENTER_FAZ[modo]}")

    # ------------------------- fechar -------------------------
    def fechar(self, _=None):
        cfg = self.app.config
        cfg.update(rapido_tipo=self.tipo, rapido_cor=self.cor)
        if not self.sessao:
            cfg.update(rapido_lote=self.cb_lote.get().strip(), rapido_local=self.cb_local.get().strip())
        cfg.salvar()
        self.app.dialogo_aberto = False
        self.aberta = False
        self.win.destroy()
        self.app.atualizar_tudo()
        self.app.focar_entrada()
