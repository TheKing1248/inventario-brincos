"""Aba "Identificar animais": a tela de campo.

Feita para o curral: letras grandes, só bastão e teclado. O ciclo de cada animal é
    ler o chip com o bastão  →  digitar o número do brinco (setas trocam a cor)  →  Enter
    →  marca de fogo (se usada)  →  Enter grava e a tela fica pronta para o próximo.
Gravar o animal já dá saída nos brincos dele no estoque. Fazenda, pasto, lote, sexo, raça,
categoria, origem e nascimento valem para todos os próximos animais até serem trocados.
"""

import logging
import tkinter as tk
from tkinter import ttk

from inventario import identificacao as ID
from inventario import rebanho as R
from inventario.interface import tema
from inventario.interface.dialogos.cadastro_rapido import COR_DESTAQUE, CORES_TELA, em_maiusculas
from inventario.interface.rebanho import ficha
from inventario.interface.rebanho.fazendas import editar_fazenda, nomes_e_ids

log = logging.getLogger("inventario.app")

FONTE_CAMPO = ("Helvetica", 24, "bold")
SEM_SEXO = "Não informar"


class AbaIdentificar(ttk.Frame):
    titulo = "Identificar animais"

    def __init__(self, pai, app):
        super().__init__(pai, padding=10)
        self.app = app
        cfg = app.config
        self.feitos = []                    # [{iid, feito}] dos animais gravados agora, o mais novo primeiro
        self.cor = cfg.get("rebanho_cor") if cfg.get("rebanho_cor") in ID.CORES_BRINCO else ID.CORES_BRINCO[0]
        self._ids_fazendas = {}

        # ---- o que vale para todos os próximos animais ----
        fixos = ttk.LabelFrame(self, text=" Valem para todos os próximos animais ", padding=(10, 6))
        fixos.pack(fill="x")
        l1 = ttk.Frame(fixos)
        l1.pack(fill="x")
        ttk.Label(l1, text="Fazenda:", font=("Helvetica", 13, "bold")).pack(side="left")
        self.cb_fazenda = ttk.Combobox(l1, width=20, state="readonly")
        self.cb_fazenda.pack(side="left", padx=(4, 4))
        ttk.Button(l1, text="➕ Nova", width=7, command=self.nova_fazenda).pack(side="left", padx=(0, 14))
        self.cb_pasto = self._combo(l1, "Pasto:", "rebanho_pasto", 12)
        self.cb_lote = self._combo(l1, "Lote:", "rebanho_lote", 10)
        self.cb_nascimento = self._combo(l1, "Nascimento:", "rebanho_nascimento", 9)
        l2 = ttk.Frame(fixos)
        l2.pack(fill="x", pady=(6, 0))
        ttk.Label(l2, text="Sexo:").pack(side="left")
        self.var_sexo = tk.StringVar(value=cfg.get("rebanho_sexo", ""))
        for texto, valor in (("Macho", "M"), ("Fêmea", "F"), (SEM_SEXO, "")):
            ttk.Radiobutton(l2, text=texto, value=valor, variable=self.var_sexo).pack(side="left", padx=(4, 4))
        self.cb_raca = self._combo(l2, "   Raça:", "rebanho_raca", 12)
        self.cb_categoria = self._combo(l2, "Categoria:", "rebanho_categoria", 9, R.CATEGORIAS)
        self.cb_origem = self._combo(l2, "Origem:", "rebanho_origem", 16, R.ORIGENS)

        # ---- a identificação de cada animal ----
        ident = ttk.Frame(self)
        ident.pack(fill="x", pady=(12, 0))
        for coluna in range(3):
            ident.columnconfigure(coluna, weight=1, uniform="ident")
        self.var_chip, self.var_numero, self.var_marca = tk.StringVar(), tk.StringVar(), tk.StringVar()
        em_maiusculas(self.var_numero)
        em_maiusculas(self.var_marca)
        self.lbl_chip = ttk.Label(ident, text="1 · Brinco com chip  (leia com o bastão)")
        self.lbl_chip.grid(row=0, column=0, sticky="w")
        self.lbl_numero = ttk.Label(ident)
        self.lbl_numero.grid(row=0, column=1, sticky="w", padx=(12, 0))
        ttk.Label(ident, text="3 · Marca de fogo").grid(row=0, column=2, sticky="w", padx=(12, 0))
        self.ent_chip = ttk.Entry(ident, textvariable=self.var_chip, font=FONTE_CAMPO, width=10)
        self.ent_chip.grid(row=1, column=0, sticky="we")
        self.ent_numero = ttk.Entry(ident, textvariable=self.var_numero, font=FONTE_CAMPO, width=10)
        self.ent_numero.grid(row=1, column=1, sticky="we", padx=(12, 0))
        self.ent_marca = ttk.Entry(ident, textvariable=self.var_marca, font=FONTE_CAMPO, width=10)
        self.ent_marca.grid(row=1, column=2, sticky="we", padx=(12, 0))
        self.lbl_estado_chip = ttk.Label(ident, text="", style="Discreto.TLabel")
        self.lbl_estado_chip.grid(row=2, column=0, sticky="w")
        self.var_pedir_marca = tk.BooleanVar(value=cfg.get("rebanho_pedir_marca", True))
        ttk.Checkbutton(ident, text="usar marca de fogo", variable=self.var_pedir_marca
                        ).grid(row=2, column=2, sticky="w", padx=(12, 0))
        ttk.Label(ident, text="Enter segue para a marca de fogo, ou grava",
                  style="Discreto.TLabel").grid(row=2, column=1, sticky="w", padx=(12, 0))

        cores = ttk.Frame(self)
        cores.pack(fill="x", pady=(6, 0))
        ttk.Label(cores, text="Cor do brinco numerado (setas trocam):").pack(side="left", padx=(0, 8))
        self.amostras = {}
        for cor in ID.CORES_BRINCO:
            a = tk.Label(cores, text=cor, padx=7, pady=3, highlightthickness=2, cursor="hand2")
            a.pack(side="left", padx=2)
            a.bind("<Button-1>", lambda e, c=cor: self.definir_cor(c))
            self.amostras[cor] = a

        self.lbl_resultado = tk.Label(self, anchor="w", padx=12, pady=8, fg="white", bg=tema.COR_NEUTRA,
                                      font=("Helvetica", 15, "bold"))
        self.lbl_resultado.pack(fill="x", pady=(10, 6))

        # ---- os animais gravados agora ----
        rodape = ttk.Frame(self)
        rodape.pack(fill="x", side="bottom", pady=(6, 0))
        self.bt_apagar = ttk.Button(rodape, text="Apagar último (Cmd+Z)", command=lambda: self.apagar(ultimo=True))
        self.bt_apagar.pack(side="left")
        ttk.Button(rodape, text="Apagar selecionado", command=self.apagar).pack(side="left", padx=6)
        ttk.Button(rodape, text="Abrir ficha", command=self.abrir_ficha).pack(side="left")
        ttk.Button(rodape, text="Gravar (Enter)", command=self.gravar).pack(side="right")
        ttk.Button(rodape, text="Limpar (Esc)", command=self.limpar_campos).pack(side="right", padx=6)
        self.lbl_contador = ttk.Label(rodape, font=("Helvetica", 13, "bold"))
        self.lbl_contador.pack(side="right", padx=12)
        self.tv = tema.criar_tabela(self, ("Animal", "Chip", "Brinco numerado", "Marca de fogo", "Sexo", "Raça",
                                           "Categoria", "Fazenda"), (55, 150, 140, 100, 60, 100, 90, 150))
        self.tv.bind("<Double-1>", lambda e: self.abrir_ficha())

        # ---- teclas ----
        for tecla in ("<Return>", "<KP_Enter>"):
            self.ent_chip.bind(tecla, lambda e: self._enter("chip"))
            self.ent_numero.bind(tecla, lambda e: self._enter("numero"))
            self.ent_marca.bind(tecla, lambda e: self._enter("marca"))
        for tecla, passo in (("<Down>", 1), ("<Right>", 1), ("<Up>", -1), ("<Left>", -1)):
            self.ent_numero.bind(tecla, lambda e, p=passo: self._seta(p))
        for campo in (self.ent_chip, self.ent_numero, self.ent_marca, self.tv):
            campo.bind("<Escape>", lambda e: self.limpar_campos())
            for tecla in ("<Command-z>", "<Control-z>"):
                campo.bind(tecla, lambda e: (self.apagar(ultimo=True), "break")[1])
        for tecla in ("<Delete>", "<BackSpace>"):
            self.tv.bind(tecla, lambda e: self.apagar())
        self._pintar_cores()
        self._aguardando()

    def _combo(self, pai, rotulo, chave, largura, valores=()):
        ttk.Label(pai, text=rotulo).pack(side="left")
        cb = ttk.Combobox(pai, width=largura, values=list(valores))
        cb.set(self.app.config.get(chave, ""))
        cb.pack(side="left", padx=(4, 12))
        cb._chave = chave
        return cb

    # ------------------------- estado da tela -------------------------
    def atualizar(self):
        self._ids_fazendas, nomes = nomes_e_ids(self.app)
        self.cb_fazenda["values"] = nomes
        if self.cb_fazenda.get() not in self._ids_fazendas:
            guardada = next((n for n, i in self._ids_fazendas.items()
                             if i == self.app.config.get("rebanho_fazenda")), "")
            self.cb_fazenda.set(guardada or (nomes[0] if len(nomes) == 1 else ""))
        for cb, coluna in ((self.cb_pasto, "pasto"), (self.cb_lote, "lote"), (self.cb_raca, "raca"),
                           (self.cb_nascimento, "nascimento")):
            cb["values"] = R.valores_usados(self.app.db, coluna)
        self._contar()

    def focar(self):
        self.ent_numero.focus_set()

    def _contar(self):
        no_rebanho, _total = R.contar(self.app.db)
        self.lbl_contador.config(text=f"{len(self.feitos)} agora  ·  {no_rebanho} no rebanho")
        self.bt_apagar.state(["!disabled"] if self.feitos else ["disabled"])

    def _mostrar(self, cor, texto, som=None):
        self.lbl_resultado.config(bg=cor, text=texto)
        if som:
            self.app.som(som)

    def _aguardando(self):
        self._mostrar(tema.COR_NEUTRA, "Leia o chip com o bastão ou digite o número do brinco. Enter grava o animal.")

    def definir_cor(self, cor):
        self.cor = cor
        self._pintar_cores()
        self.ent_numero.focus_set()

    def _seta(self, passo):
        cores = ID.CORES_BRINCO
        self.definir_cor(cores[(cores.index(self.cor) + passo) % len(cores)])
        return "break"                  # a seta não mexe no cursor do campo

    def _pintar_cores(self):
        self.lbl_numero.config(text=f"2 · Brinco numerado  ·  cor: {self.cor}")
        fundo_janela = self.winfo_toplevel().cget("bg")
        for cor, a in self.amostras.items():
            fundo, texto = CORES_TELA[cor]
            escolhida = cor == self.cor
            a.config(bg=fundo, fg=texto, text=f"▶ {cor}" if escolhida else cor,
                     highlightbackground=COR_DESTAQUE if escolhida else fundo_janela,
                     highlightcolor=COR_DESTAQUE if escolhida else fundo_janela,
                     font=("Helvetica", 12, "bold" if escolhida else "normal"))

    def limpar_campos(self):
        for var in (self.var_chip, self.var_numero, self.var_marca):
            var.set("")
        self.lbl_estado_chip.config(text="")
        self._aguardando()
        self.ent_numero.focus_set()
        return "break"

    def nova_fazenda(self):
        def criada(fazenda_id):
            self.app.config["rebanho_fazenda"] = fazenda_id
            self.cb_fazenda.set("")
            self.app.atualizar_tudo()
            self.focar()
        editar_fazenda(self.app, ao_salvar=criada)

    # ------------------------- bastão -------------------------
    def chip_lido(self, tag):
        """Chip lido pelo bastão: vai para o campo do chip, e o cursor fica no número do brinco."""
        dono = R.animal_do_brinco(self.app.db, tag)
        if dono is not None:
            self._mostrar(tema.COR_REPETIDO, f"Esse chip já está no animal {R.resumo(dono)}. "
                                             "Abra a ficha dele na aba Animais.", "repetido")
            return
        try:
            origem = R.conferir_brinco(self.app.db, tag)
        except R.ErroRebanho as e:
            self._mostrar(tema.COR_ERRO, str(e), "erro")
            return
        self.var_chip.set(ID.formatar(tag))
        self.lbl_estado_chip.config(text="está no estoque" if origem == "estoque"
                                    else "não está no estoque: será cadastrado ao gravar")
        self._mostrar(tema.COR_NOVO, f"Chip {ID.formatar(tag)} lido. Digite o número do brinco, ou Enter para gravar.",
                      "novo")
        self.ent_numero.focus_set()

    # ------------------------- gravar e apagar -------------------------
    def _enter(self, campo):
        if campo == "chip":
            self.ent_numero.focus_set()
        elif campo == "numero" and self.var_pedir_marca.get():
            self.ent_marca.focus_set()
        else:
            self.gravar()
        return "break"

    def dados_fixos(self):
        return {"pasto": self.cb_pasto.get(), "lote": self.cb_lote.get(), "sexo": self.var_sexo.get(),
                "raca": self.cb_raca.get(), "categoria": self.cb_categoria.get(), "origem": self.cb_origem.get(),
                "nascimento": self.cb_nascimento.get()}

    def gravar(self, _=None):
        chip = "".join(self.var_chip.get().split())
        numero = self.var_numero.get().strip()
        marca = self.var_marca.get().strip()
        if chip and not (chip.isdigit() and len(chip) == 15):
            self._mostrar(tema.COR_ERRO, "O chip tem de ter 15 dígitos.", "erro")
            self.ent_chip.focus_set()
            return None
        visual = None
        if numero:
            visual = ID.chave_visual(self.cor, numero)
            if not visual:
                self._mostrar(tema.COR_ERRO, "Número do brinco inválido: use só letras e algarismos (até 20).", "erro")
                self.ent_numero.focus_set()
                return None
        fazenda_id = self._ids_fazendas.get(self.cb_fazenda.get())
        try:
            feito = R.identificar_animal(self.app.db, fazenda_id, chip=chip or None, visual=visual,
                                         marca_fogo=marca, **self.dados_fixos())
        except R.ErroRebanho as e:
            self._mostrar(tema.COR_ERRO, str(e), "erro")
            (self.ent_numero if numero or not chip else self.ent_chip).focus_set()
            return None
        a = R.animal(self.app.db, feito["animal_id"])
        iid = self.tv.insert("", 0, values=(a["id"], ID.formatar(a["chip"]) if a["chip"] else "",
                                            ID.formatar(a["visual"]) if a["visual"] else "", a["marca_fogo"],
                                            R.SEXOS.get(a["sexo"], ""), a["raca"], a["categoria"], a["fazenda"]),
                             tags=("ok",))
        self.feitos.insert(0, {"iid": iid, "feito": feito})
        novos = sum(1 for _t, origem in feito["brincos"] if origem == "novo")
        extra = f"  ({novos} brinco(s) que não estavam no estoque foram cadastrados)" if novos else ""
        for var in (self.var_chip, self.var_numero, self.var_marca):
            var.set("")
        self.lbl_estado_chip.config(text="")
        self._mostrar(tema.COR_OK, f"GRAVADO: animal {R.resumo(a)}{extra}", "ok")
        self._guardar_escolhas(fazenda_id)
        self._contar()
        self.ent_numero.focus_set()
        return feito

    def _guardar_escolhas(self, fazenda_id):
        cfg = self.app.config
        cfg.update(rebanho_fazenda=fazenda_id, rebanho_cor=self.cor, rebanho_sexo=self.var_sexo.get(),
                   rebanho_pedir_marca=self.var_pedir_marca.get())
        for cb in (self.cb_pasto, self.cb_lote, self.cb_raca, self.cb_categoria, self.cb_origem, self.cb_nascimento):
            cfg[cb._chave] = cb.get().strip()
        cfg.salvar()

    def apagar(self, ultimo=False):
        """Desfaz um animal gravado agora (o selecionado, ou o último) e devolve os brincos dele."""
        if not self.feitos:
            return "break"
        selecionado = None if ultimo else next(iter(self.tv.selection()), None)
        registro = next((r for r in self.feitos if r["iid"] == selecionado), None) if selecionado else self.feitos[0]
        if registro is None:
            return "break"
        try:
            R.desfazer_identificacao(self.app.db, registro["feito"])
        except R.ErroRebanho as e:
            self._mostrar(tema.COR_ERRO, str(e), "erro")
            return "break"
        self.feitos.remove(registro)
        self.tv.delete(registro["iid"])
        self._mostrar(tema.COR_SAIDA, f"Animal nº {registro['feito']['animal_id']} apagado. "
                                      "Os brincos dele voltaram ao que eram.", "ok")
        self._contar()
        self.ent_numero.focus_set()
        return "break"

    def abrir_ficha(self):
        sel = self.tv.selection()
        registro = next((r for r in self.feitos if sel and r["iid"] == sel[0]), None)
        if registro:
            ficha.abrir(self.app, registro["feito"]["animal_id"])
