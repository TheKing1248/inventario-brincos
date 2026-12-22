"""Página "Identificar": a tela de campo.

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
from inventario.interface.componentes import (Acoes, Cabecalho, Resultado, SeletorDeCor, em_maiusculas,
                                              ligar_desfazer, ligar_enter)
from inventario.interface.rebanho import ficha
from inventario.interface.rebanho.fazendas import editar_fazenda, nomes_e_ids

log = logging.getLogger("inventario.app")


class AbaIdentificar(ttk.Frame):
    titulo = "Identificar"

    def __init__(self, pai, app):
        super().__init__(pai, padding=(tema.ESPACO, 20))
        self.app = app
        cfg = app.config
        self.feitos = []                    # [{iid, feito}] dos animais gravados agora, o mais novo primeiro
        self._ids_fazendas = {}
        cab = Cabecalho(self, "Identificar")
        cab.mais.item("Limpar os campos  (Esc)", self.limpar_campos)
        cab.acoes.botao("Gravar", self.gravar, "Principal.TButton")

        # ---- o que se repete de um animal para o outro: uma linha de resumo; os campos só aparecem ao alterar ----
        linha = ttk.Frame(self)
        linha.pack(fill="x")
        self.lbl_fixos = ttk.Label(linha, wraplength=640, justify="left")
        self.lbl_fixos.pack(side="left")
        self.bt_fixos = ttk.Button(linha, text="Alterar", style="Link.TButton", takefocus=0,
                                   command=self.alternar_fixos)
        self.bt_fixos.pack(side="left", padx=(10, 0))
        fixos = self.quadro_fixos = ttk.Frame(self)
        self._extras = []                   # os campos que não são obrigatórios: tudo menos a fazenda
        self.cb_fazenda = self._campo(fixos, 0, 0, "Fazenda", ttk.Combobox(fixos, width=18, state="readonly"))
        ttk.Button(fixos, text="Nova fazenda…", style="Link.TButton", command=self.nova_fazenda, takefocus=0
                   ).grid(row=4, column=0, sticky="w")
        self.bt_extras = ttk.Button(fixos, text="Pôr também pasto, lote, raça…", style="Link.TButton", takefocus=0,
                                    command=self._mostrar_extras)
        self.cb_pasto = self._combo(fixos, 0, 1, "Pasto", "rebanho_pasto")
        self.cb_lote = self._combo(fixos, 0, 2, "Lote", "rebanho_lote")
        self.cb_nascimento = self._combo(fixos, 0, 3, "Nascimento", "rebanho_nascimento")
        self.cb_raca = self._combo(fixos, 2, 0, "Raça", "rebanho_raca")
        self.cb_categoria = self._combo(fixos, 2, 1, "Categoria", "rebanho_categoria", R.CATEGORIAS)
        self.cb_origem = self._combo(fixos, 2, 2, "Origem", "rebanho_origem", R.ORIGENS)
        self.var_sexo = tk.StringVar(value=cfg.get("rebanho_sexo", ""))
        sexo = ttk.Frame(fixos)
        for texto, valor in (("Macho", "M"), ("Fêmea", "F"), ("–", "")):
            ttk.Radiobutton(sexo, text=texto, value=valor, variable=self.var_sexo, style="Segmento.Toolbutton",
                            takefocus=0).pack(side="left")
        self._campo(fixos, 2, 3, "Sexo", sexo)
        self.var_pedir_marca = tk.BooleanVar(value=cfg.get("rebanho_pedir_marca", True))
        marca = ttk.Checkbutton(fixos, text="Os animais têm marca de fogo", variable=self.var_pedir_marca,
                                command=self._mostrar_marca)
        marca.grid(row=4, column=1, columnspan=3, sticky="w", pady=(6, 0))
        self._extras = [w for w in fixos.grid_slaves() if int(w.grid_info()["column"]) or int(w.grid_info()["row"]) in (2, 3)]

        # ---- a identificação de cada animal ----
        self.lbl_resultado = Resultado(self)
        self.lbl_resultado.pack(fill="x", pady=(14, 16))
        ident = self.quadro_ident = ttk.Frame(self)
        ident.pack(fill="x")
        for coluna in range(3):
            ident.columnconfigure(coluna, weight=1, uniform="ident")
        self.var_chip, self.var_numero, self.var_marca = tk.StringVar(), tk.StringVar(), tk.StringVar()
        em_maiusculas(self.var_numero)
        em_maiusculas(self.var_marca)
        self.ent_chip = self._campo_grande(0, "Chip", self.var_chip)
        self.ent_numero = self._campo_grande(1, "Número do brinco", self.var_numero)
        self.ent_marca = self._campo_grande(2, "Marca de fogo", self.var_marca)
        self.lbl_estado_chip = ttk.Label(ident, text="", style="Discreto.TLabel")
        self.lbl_estado_chip.grid(row=2, column=0, sticky="nw", pady=(6, 0))
        self.cores = SeletorDeCor(ident, cfg.get("rebanho_cor"), lambda: self.ent_numero.focus_set())
        self.cores.grid(row=2, column=1, columnspan=2, sticky="w", padx=(12, 0), pady=(6, 0))

        # ---- os animais gravados agora ----
        cab = ttk.Frame(self)
        cab.pack(fill="x", pady=(18, 6))
        self.lbl_contador = ttk.Label(cab, style="Discreto.TLabel")
        self.lbl_contador.pack(side="left")
        self.acoes = Acoes(cab)
        self.acoes.pack(side="right")
        self.bt_ficha = self.acoes.botao("Abrir ficha", self.abrir_ficha, "Link.TButton", visivel=False)
        self.bt_apagar = self.acoes.botao("Apagar último", self.apagar, "Link.TButton", visivel=False)
        self.tv = tema.criar_tabela(self, ("Nº", "Chip", "Brinco numerado", "Marca de fogo"), (60, 260, 260, 200),
                                    so_com_linhas=True)
        self.tv.bind("<<TreeviewSelect>>", lambda e: self._contar())
        self.tv.bind("<Double-1>", lambda e: self.abrir_ficha())

        # ---- teclas ----
        ligar_enter(self.ent_chip, lambda e: self._enter("chip"))
        ligar_enter(self.ent_numero, lambda e: self._enter("numero"))
        ligar_enter(self.ent_marca, lambda e: self._enter("marca"))
        self.cores.ligar_setas(self.ent_numero)
        for campo in (self.ent_chip, self.ent_numero, self.ent_marca, self.tv):
            campo.bind("<Escape>", lambda e: self.limpar_campos())
            ligar_desfazer(campo, lambda: self.apagar(ultimo=True))
        for tecla in ("<Delete>", "<BackSpace>"):
            self.tv.bind(tecla, lambda e: self.apagar())
        self._mostrar_marca()
        self._aguardando()

    @property
    def cor(self):
        return self.cores.cor

    @staticmethod
    def _campo(pai, linha, coluna, rotulo, widget):
        """Rótulo em cima, campo embaixo."""
        ttk.Label(pai, text=rotulo, style="Discreto.TLabel").grid(row=linha, column=coluna, sticky="w", pady=(10, 2))
        widget.grid(row=linha + 1, column=coluna, sticky="w", padx=(0, 16))
        return widget

    def _campo_grande(self, coluna, rotulo, var):
        margem = (0 if coluna == 0 else 12, 0)
        lbl = ttk.Label(self.quadro_ident, text=rotulo)
        lbl.grid(row=0, column=coluna, sticky="w", padx=margem)
        ent = ttk.Entry(self.quadro_ident, textvariable=var, font=tema.fonte(24, "bold"), width=10)
        ent.grid(row=1, column=coluna, sticky="we", padx=margem, pady=(2, 0))
        ent._rotulo = lbl
        return ent

    def _mostrar_marca(self):
        """Sem marca de fogo, o campo nem aparece."""
        for w in (self.ent_marca, self.ent_marca._rotulo):
            w.grid() if self.var_pedir_marca.get() else w.grid_remove()

    def alternar_fixos(self, abrir=None):
        """Mostra ou recolhe os campos que valem para todos os próximos animais."""
        abrir = not self.quadro_fixos.winfo_manager() if abrir is None else abrir
        if abrir:
            self.quadro_fixos.pack(fill="x", before=self.lbl_resultado)
            self._mostrar_extras(bool(self.cb_fazenda.get()))       # na primeira vez, só a fazenda
        else:
            self.quadro_fixos.pack_forget()
            self.ent_numero.focus_set()
        self.bt_fixos.config(text="Pronto" if abrir else "Alterar")
        self._resumir_fixos()

    def _mostrar_extras(self, mostrar=True):
        for w in self._extras:
            w.grid() if mostrar else w.grid_remove()
        if mostrar:
            self.bt_extras.grid_remove()
        else:
            self.bt_extras.grid(row=1, column=1, sticky="w")

    def _resumir_fixos(self):
        d = self.dados_fixos()
        fazenda = self.cb_fazenda.get()
        partes = [fazenda, d["pasto"] and f"pasto {d['pasto']}", d["lote"] and f"lote {d['lote']}",
                  R.SEXOS.get(d["sexo"], ""), d["raca"], d["categoria"], d["origem"],
                  d["nascimento"] and f"nascimento {d['nascimento']}"]
        aberto = bool(self.quadro_fixos.winfo_manager())
        self.lbl_fixos.config(text="Valem para todos os próximos animais" if aberto and fazenda
                              else "  ·  ".join(p for p in partes if p) if fazenda else "Escolha a fazenda para começar")
        if fazenda or not aberto:
            self.bt_fixos.pack(side="left", padx=(10, 0))
        else:
            self.bt_fixos.pack_forget()

    def _combo(self, pai, linha, coluna, rotulo, chave, valores=()):
        cb = self._campo(pai, linha, coluna, rotulo, ttk.Combobox(pai, width=16, values=list(valores)))
        cb.set(self.app.config.get(chave, ""))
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
        if not self.cb_fazenda.get() and not self.quadro_fixos.winfo_manager():
            self.alternar_fixos(True)           # sem fazenda não dá para gravar: já mostra onde escolher
        self._resumir_fixos()
        self._contar()

    def focar(self):
        self.ent_numero.focus_set()

    def _contar(self):
        sel = self.tv.selection()
        self.lbl_contador.config(text=f"{len(self.feitos)} gravado(s) agora" if self.feitos else "")
        tema.arrumar(self.tv)
        self.bt_apagar.config(text="Apagar selecionado" if sel else "Apagar último")
        self.acoes.mostrar(self.bt_ficha, bool(sel))
        self.acoes.mostrar(self.bt_apagar, bool(self.feitos))

    def _mostrar(self, cor, texto, som=None):
        self.lbl_resultado.mostrar(cor, texto)
        if som:
            self.app.som(som)

    def _aguardando(self):
        self._mostrar(tema.COR_NEUTRA, "Pode ler o chip do primeiro animal." if not self.feitos
                      else "Pronto para o próximo animal.")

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
            self.cb_fazenda.set(R.fazenda(self.app.db, fazenda_id)["nome"])
            self.app.atualizar_tudo()
            self.focar()
        editar_fazenda(self.app, ao_salvar=criada)

    # ------------------------- bastão -------------------------
    def chip_lido(self, tag):
        """Chip lido pelo bastão: vai para o campo do chip, e o cursor fica no número do brinco."""
        dono = R.animal_do_brinco(self.app.db, tag)
        if dono is not None:
            self._mostrar(tema.COR_REPETIDO, f"Esse chip já está no animal {R.resumo(dono)}. "
                                             "Para abrir a ficha dele, vá em Animais.", "repetido")
            return
        try:
            origem = R.conferir_brinco(self.app.db, tag)
        except R.ErroRebanho as e:
            self._mostrar(tema.COR_ERRO, str(e), "erro")
            return
        self.var_chip.set(ID.formatar(tag))
        self.lbl_estado_chip.config(text="" if origem == "estoque"
                                    else "não está no estoque: será cadastrado ao gravar")
        self._mostrar(tema.COR_NOVO, "Chip lido. Digite o número do brinco.",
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
            if fazenda_id is None:
                self.alternar_fixos(True)
            return None
        a = R.animal(self.app.db, feito["animal_id"])
        iid = self.tv.insert("", 0, values=(a["id"], ID.formatar(a["chip"]) if a["chip"] else "",
                                            ID.formatar(a["visual"]) if a["visual"] else "", a["marca_fogo"]))
        self.feitos.insert(0, {"iid": iid, "feito": feito})
        novos = sum(1 for _t, origem in feito["brincos"] if origem == "novo")
        extra = f"  ({novos} brinco(s) que não estavam no estoque foram cadastrados)" if novos else ""
        for var in (self.var_chip, self.var_numero, self.var_marca):
            var.set("")
        self.lbl_estado_chip.config(text="")
        self._mostrar(tema.COR_OK, f"GRAVADO: animal {R.resumo(a)}{extra}", "ok")
        self._guardar_escolhas(fazenda_id)
        self.alternar_fixos(False)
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
