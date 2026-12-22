"""Tela de trabalho do Estoque: a mesma para Entrada, Saída e Conferência.

Tudo acontece aqui, sem abrir outra janela: a leitura do bastão, o número digitado, o resultado, a
lista do que foi lido e o apagar. O que muda de um modo para o outro é o título, a opção do modo
(lote e local na Entrada, motivo na Saída) e o que cada leitura faz (ver inventario/estoque.py).

    digitar o número + Enter   vale como uma leitura
    15 dígitos                 é um chip; qualquer outro número é um brinco visual, na cor escolhida
    setas                      trocam a cor
    F4                         vários em sequência (do número tal ao número tal)
    Cmd/Ctrl+Z                 apaga a última leitura
"""

import tkinter as tk
from tkinter import ttk

from inventario import estoque
from inventario import identificacao as ID
from inventario.interface import tema
from inventario.interface.componentes import (Cabecalho, PainelLeitura, Segmentos, SeletorDeCor, Acoes, dica,
                                              em_maiusculas, ligar_desfazer, ligar_enter)
from inventario.interface.dialogos.lote import JanelaLote

# resultados de leitura que contam como "feito" no resumo de um lote
COM_EFEITO = (estoque.ADICIONADO, estoque.READICIONADO, estoque.REMOVIDO, estoque.ENCONTRADO)


class TelaEstoque(ttk.Frame):
    titulo = "Estoque"

    def __init__(self, pai, app):
        super().__init__(pai, padding=(tema.ESPACO, 20))
        self.app = app
        cfg = app.config
        self.janela_lote = None

        self.cab = Cabecalho(self, "")
        self.bt_lote = self.cab.mais.item("Inserir vários em sequência…  (F4)", self.abrir_lote)
        self.bt_retomar = self.cab.mais.item("", app.retomar_ultima_sessao, visivel=False)
        self.bt_relatorio = self.cab.acoes.botao("Ver relatório", app.relatorio_da_finalizada, visivel=False)
        self.bt_finalizar = self.cab.acoes.botao("Finalizar", app.finalizar_sessao, "Principal.TButton", visivel=False)

        # ---- a opção do modo ----
        self.opcoes = ttk.Frame(self)
        self.opcoes.pack(fill="x")
        lotes, locais = app.db.lotes_e_locais()
        self.op_entrada = ttk.Frame(self.opcoes)
        self.bt_opcoes = ttk.Button(self.op_entrada, style="Link.TButton", takefocus=0, command=self.alternar_opcoes)
        self.bt_opcoes.pack(side="left")
        campos = self.campos_entrada = ttk.Frame(self.op_entrada)       # só aparecem ao clicar no resumo
        ttk.Label(campos, text="Lote").pack(side="left", padx=(0, 6))
        self.cb_ent_lote = ttk.Combobox(campos, width=16, values=lotes)
        self.cb_ent_lote.set(cfg.get("entrada_lote", ""))
        self.cb_ent_lote.pack(side="left", padx=(0, 18))
        ttk.Label(campos, text="Local").pack(side="left", padx=(0, 6))
        self.cb_ent_local = ttk.Combobox(campos, width=16, values=locais)
        self.cb_ent_local.set(cfg.get("entrada_local", ""))
        self.cb_ent_local.pack(side="left", padx=(0, 10))
        for cb in (self.cb_ent_lote, self.cb_ent_local):
            cb.bind("<<ComboboxSelected>>", lambda e: app.salvar_config())
            cb.bind("<FocusOut>", lambda e: app.salvar_config())
        self.op_saida = ttk.Frame(self.opcoes)
        self.cb_motivo = Segmentos(self.op_saida, [(m, m.capitalize()) for m in estoque.MOTIVOS_SAIDA],
                                   cfg.get("motivo_saida", "removido"), app.salvar_config)
        self.cb_motivo.pack(side="left")

        # ---- a última leitura e o contador ----
        self.painel = PainelLeitura(self)
        self.painel.pack(fill="x", pady=(14, 14))

        # ---- sem bastão: digitar ----
        linha = ttk.Frame(self)
        linha.pack(fill="x")
        self.var_numero = tk.StringVar()
        em_maiusculas(self.var_numero)
        self.ent = ttk.Entry(linha, textvariable=self.var_numero, font=tema.fonte(18, "bold"), width=18)
        dica(self.ent, self.var_numero, "Digitar número")
        self.ent.pack(side="left", padx=(0, 14))
        self.cores = SeletorDeCor(linha, cfg.get("rapido_cor"), self._cor_mudou)
        self.cores.pack(side="left")

        # ---- o que foi lido ----
        cab = ttk.Frame(self)
        cab.pack(fill="x", pady=(18, 6))
        self.acoes = Acoes(cab)
        self.acoes.pack(side="right")
        self.bt_abrir = self.acoes.botao("Editar cadastro", lambda: app.editar_selecionado(self.tv), estilo="Link.TButton",
                                          visivel=False)
        self.bt_apagar = self.acoes.botao("Apagar último", self.apagar, "Link.TButton", visivel=False)
        self.tv = tema.criar_tabela(self, ("Brinco", "Resultado"), (300, 520), titulos=False, so_com_linhas=True)
        self.tv.bind("<<TreeviewSelect>>", lambda e: self._botoes_da_lista())
        self.tv.bind("<Double-1>", lambda e: app.editar_selecionado(self.tv))
        self.tv.bind("<Escape>", lambda e: self.limpar_selecao())
        self.tv.bind("<Key>", self._tecla_na_lista)
        for tecla in ("<Delete>", "<BackSpace>"):
            self.tv.bind(tecla, lambda e: self.apagar())

        # ---- teclado ----
        ligar_enter(self.ent, self.inserir)
        self.cores.ligar_setas(self.ent)
        for w in (self.ent, self.tv):
            ligar_desfazer(w, lambda: self.apagar(ultimo=True))
            w.bind("<F4>", lambda e: self.abrir_lote())

    # ------------------------- estado da tela -------------------------
    @property
    def cor(self):
        return self.cores.cor

    def _cor_mudou(self):
        self.app.config["rapido_cor"] = self.cor
        self.app.config.salvar()
        self.ent.focus_set()

    def focar(self):
        self.ent.focus_set()

    def modo_mudou(self):
        """Troca título, frase e opção conforme o modo escolhido na barra lateral."""
        modo = self.app.var_modo.get()
        self.cab.mudar(tema.MODOS[modo][0], "")
        self.alternar_opcoes(False)
        for f in (self.op_entrada, self.op_saida):
            f.pack_forget()
        opcao = {"entrada": self.op_entrada, "saida": self.op_saida}.get(modo)
        if opcao:
            self.opcoes.pack(fill="x", before=self.painel)
            opcao.pack(side="left")
        else:
            self.opcoes.pack_forget()       # sem isto, a faixa vazia guardaria a altura da opção anterior

    def alternar_opcoes(self, abrir=None):
        """Lote e local da Entrada: recolhidos num resumo de uma linha, que sempre diz o que está valendo."""
        abrir = not self.campos_entrada.winfo_manager() if abrir is None else abrir
        if abrir:
            self.campos_entrada.pack(side="left", before=self.bt_opcoes)
            self.bt_opcoes.config(text="Pronto")
            return
        if self.campos_entrada.winfo_manager():
            self.app.salvar_config()
        self.campos_entrada.pack_forget()
        lote, local = self.cb_ent_lote.get().strip(), self.cb_ent_local.get().strip()
        self.bt_opcoes.config(text="  ·  ".join(p for p in (lote and f"Lote {lote}", local) if p)
                              or "Pôr lote e local")

    def atualizar(self):
        app = self.app
        modo = app.var_modo.get()
        sid = app.sessao_da_tela()
        linhas = app.db.leituras_sessao(sid) if sid else []
        conteudo = []
        for l in linhas:
            res = tema.RESULTADOS.get(l["resultado"] or "")
            texto = res[2] if res else ("" if l["cadastrado"] else "NÃO CADASTRADO")
            estilo = res[3] if res else ("" if l["cadastrado"] else "novo")
            if l["resultado"] in COM_EFEITO:
                texto = estilo = ""             # deu certo: só o que saiu do normal leva texto e cor
            conteudo.append((l["tag"], (ID.formatar(l["tag"]), texto),
                             (estilo,) if estilo else ()))
        tema.preencher(self.tv, conteudo)

        feitos = sum(1 for l in linhas if l["resultado"] in estoque.EFEITO_DO_MODO[modo])
        self.painel.contador(feitos, f"de {app.db.em_estoque()}" if modo == "conferencia" else tema.MODOS[modo][2])
        lotes, locais = app.db.lotes_e_locais()
        self.cb_ent_lote["values"], self.cb_ent_local["values"] = lotes, locais

        ultima = None if app.sessao_id else app.ultima_sessao(modo)
        self.bt_retomar.mudar(f"Continuar a anterior ({ultima['animais']} brincos)" if ultima else "",
                              visivel=ultima is not None)
        self.cab.acoes.mostrar(self.bt_relatorio, app.finalizada is not None and sid is None)
        self.cab.acoes.mostrar(self.bt_finalizar, sid is not None)
        self._botoes_da_lista()

    def _botoes_da_lista(self):
        sel = self.tv.selection()
        self.acoes.mostrar(self.bt_abrir, bool(sel))
        self.bt_apagar.config(text="Apagar selecionado" if sel else "Apagar último")
        registros = self._apagaveis()
        self.acoes.mostrar(self.bt_apagar, any(r["tag"] == sel[0] for r in registros) if sel else bool(registros))

    def _apagaveis(self):
        """As leituras feitas agora, se a sessão delas é a que está na tela (e não a de outro modo)."""
        return self.app.registros if self.app.sessao_da_tela() else []

    def limpar_selecao(self):
        self.tv.selection_set(())
        self.ent.focus_set()
        return "break"

    def _tecla_na_lista(self, evento):
        """Com a lista em foco (depois de um clique), o que for digitado vai para o campo do número."""
        if evento.char and evento.char.isalnum() and not evento.state & 0x0C:
            self.ent.focus_set()
            self.ent.insert("end", evento.char)
            return "break"
        return None

    # ------------------------- digitar -------------------------
    def inserir(self, _=None):
        texto = self.var_numero.get().strip()
        if not texto:
            return "break"
        limpo = "".join(texto.split())
        if limpo.isdigit() and len(limpo) == 15:
            chave = limpo
        else:
            chave = ID.chave_visual(self.cor, texto)
        if not chave:
            self.painel.mostrar(tema.COR_ERRO, texto, "Número inválido: use só letras e números (até 20).")
            self.app.som("erro")
            self.ent.selection_range(0, "end")      # o próximo dígito já substitui o número recusado
            return "break"
        self.app.registrar_digitado(chave, texto)
        self.var_numero.set("")
        self.ent.focus_set()
        return "break"

    # ------------------------- vários em sequência -------------------------
    def abrir_lote(self):
        if self.janela_lote is not None and self.janela_lote.aberta:
            self.janela_lote.ent_inicial.focus_set()
        else:
            self.var_numero.set("")
            self.janela_lote = JanelaLote(self)
        return "break"

    def inserir_lote(self, inicial, final, cor):
        """Uma leitura para cada brinco visual da faixa, no modo atual, numa transação só.

        Devolve (quantos tiveram efeito, quantos não). Levanta ValueError se a faixa for inválida."""
        chaves = [ID.chave_visual(cor, n) for n in ID.faixa_de_numeros(inicial, final)]
        if not chaves or None in chaves:
            raise ValueError("Escolha uma cor da lista.")
        feitos = self.app.registrar_lote(chaves)
        com_efeito = sum(1 for f in feitos if f["resultado"] in COM_EFEITO)
        fora = len(feitos) - com_efeito
        self.cores.definir(next(c for c in ID.CORES_BRINCO if c.lower() == cor.lower()))
        self.painel.mostrar(tema.COR_OK if com_efeito else tema.COR_REPETIDO,
                            f"{ID.formatar(chaves[0])} a {ID.decompor_visual(chaves[-1])[1]}",
                            f"{com_efeito} {tema.MODOS[self.app.var_modo.get()][2]}"
                            + (f"  ·  {fora} sem efeito (veja a lista)" if fora else ""))
        return com_efeito, fora

    # ------------------------- apagar -------------------------
    def apagar(self, ultimo=False):
        """Apaga a última leitura, ou todas as do brinco selecionado feitas agora, e desfaz o que mudaram.

        O brinco volta a ser o que era antes da leitura (some do cadastro se foi criado por ela).
        Leituras feitas antes de o programa abrir não podem ser apagadas: não se sabe o estado anterior."""
        registros = self._apagaveis()
        sel = () if ultimo else self.tv.selection()
        if sel:
            juntos = [r for r in registros if r["tag"] == sel[0]]
        else:
            juntos = registros[-1:]
        if juntos:
            self.app.desfazer_leituras(juntos[0]["tag"], [r["leitura_id"] for r in juntos], juntos[0]["anterior"])
            self.ent.focus_set()
        return "break"
