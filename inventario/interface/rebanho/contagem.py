"""Página "Contagem": o balanço do rebanho.

Escolhe-se a fazenda, o lote e as informações da contagem uma vez; depois é só passar o bastão nos
animais. A tela mostra ao vivo quantos foram contados, quantos faltam e quem apareceu sem ser
esperado. As regras ficam em inventario/contagem.py. Uma contagem em andamento sobrevive ao
fechamento do programa: ao voltar a esta página, ela continua de onde parou.
"""

import logging
import tkinter as tk
from tkinter import messagebox, ttk

from inventario import contagem as C
from inventario import identificacao as ID
from inventario import rebanho as R
from inventario.interface import tema
from inventario.interface.componentes import (Acoes, Cabecalho, Resultado, Segmentos, dica, em_maiusculas, ligar_desfazer,
                                              ligar_enter)
from inventario.interface.dialogos import relatorios
from inventario.interface.rebanho import ficha
from inventario.interface.rebanho.fazendas import nomes_e_ids
from inventario.interface.util import data_br

log = logging.getLogger("inventario.app")

FAZENDA_INTEIRA = "(fazenda inteira)"
LISTAS = (("contados", "Contados"), ("faltando", "Faltando"), ("fora", "De fora"))
# resultado: (cor da faixa, som, estilo da linha, texto)
RESULTADOS = {
    C.CONTADO: (tema.COR_OK, "ok", "ok", "CONTADO"),
    C.OUTRO_LOTE: (tema.COR_REPETIDO, "novo", "aviso", "DE OUTRO LOTE"),
    C.OUTRA_FAZENDA: (tema.COR_REPETIDO, "novo", "aviso", "DE OUTRA FAZENDA"),
    C.SEM_ANIMAL: (tema.COR_ERRO, "erro", "falta", "CHIP SEM ANIMAL"),
    C.JA_CONTADO: (tema.COR_NEUTRA, "repetido", "", "Já contado"),
}


class AbaContagem(ttk.Frame):
    titulo = "Contagem"

    def __init__(self, pai, app):
        super().__init__(pai, padding=(tema.ESPACO, 20))
        self.app = app
        self.contagem_id = None
        self.feitos = []                    # ids dos itens gravados agora, o mais novo primeiro (para o Cmd+Z)
        self.finalizada = None              # contagem que acabou de ser finalizada (para "Ver relatório")
        self._ids_fazendas = {}
        self.cab = Cabecalho(self, "Contagem")
        self.bt_relatorio = self.cab.acoes.botao("Ver relatório", lambda: relatorios.gerar_contagem(
            self.app, self.finalizada, abrir_depois=True), visivel=False)
        self.bt_anteriores = self.cab.mais.item("Contagens anteriores", self.abrir_anteriores)
        self.bt_obs = self.cab.mais.item("Observações…", self._mostrar_obs, visivel=False)
        self.bt_principal = self.cab.acoes.botao("Finalizar contagem", self.iniciar_ou_finalizar, "Principal.TButton")

        # ---- antes de começar: o que vai ser contado ----
        q = self.quadro_inicio = ttk.Frame(self)
        campos = {}
        for linha, (nome, rotulo) in enumerate((("fazenda", "Fazenda"), ("lote", "Lote"), ("nome", "Nome da contagem"),
                                                ("responsavel", "Responsável"), ("obs", "Observações"))):
            lbl = ttk.Label(q, text=rotulo)
            lbl.grid(row=linha, column=0, sticky="w", pady=6, padx=(0, 20))
            w = (ttk.Combobox(q, width=30, font=tema.fonte(15)) if nome in ("fazenda", "lote") else ttk.Entry(q, width=44))
            w.grid(row=linha, column=1, sticky="w", pady=6)
            campos[nome] = (lbl, w)
        self.cb_fazenda, self.cb_lote, self.ent_nome, self.ent_responsavel, self.ent_obs = (w for _l, w in campos.values())
        self.var_obs = tk.StringVar()           # as observações podem mudar durante a contagem: mesmo texto, dois campos
        self.ent_obs.config(textvariable=self.var_obs)
        self.cb_fazenda.config(state="readonly")
        self.cb_fazenda.bind("<<ComboboxSelected>>", lambda e: self._fazenda_mudou())
        self._opcionais = [w for nome in ("nome", "responsavel", "obs") for w in campos[nome]]
        self.bt_opcionais = ttk.Button(q, text="Pôr nome e responsável", style="Link.TButton",
                                       command=self._mostrar_opcionais, takefocus=0)
        self.bt_opcionais.grid(row=5, column=1, sticky="w")
        self.bt_iniciar = ttk.Button(q, text="Iniciar contagem", style="Principal.TButton", command=self.iniciar)
        self.bt_iniciar.grid(row=6, column=1, sticky="w", pady=(16, 0))
        for w in self._opcionais:
            w.grid_remove()

        self.lbl_resultado = Resultado(self)
        # ---- durante a contagem: o placar, o campo e as listas ----
        q = self.quadro_andamento = ttk.Frame(self)
        self.lbl_placar = ttk.Label(q, anchor="w", font=tema.fonte(30, "bold"))
        self.lbl_placar.pack(fill="x", pady=(0, 12))
        linha = ttk.Frame(q)
        linha.pack(fill="x")
        self.var_texto = tk.StringVar()
        em_maiusculas(self.var_texto)
        self.ent = ttk.Entry(linha, textvariable=self.var_texto, font=tema.fonte(18, "bold"), width=24)
        dica(self.ent, self.var_texto, "Digitar brinco, chip ou marca")
        self.ent.pack(side="left")

        cab = ttk.Frame(q)
        cab.pack(fill="x", pady=(18, 8))
        self.listas = Segmentos(cab, LISTAS, ao_mudar=self._mostrar_lista)
        self.listas.pack(side="left")
        self.acoes = Acoes(cab)
        self.acoes.pack(side="right")
        self.bt_trazer = self.acoes.botao("Trazer os de fora para cá…", self.trazer_de_fora, visivel=False)
        self.bt_ficha = self.acoes.botao("Abrir ficha", self.abrir_ficha, "Link.TButton", visivel=False)
        self.bt_apagar = self.acoes.botao("Apagar última", self.apagar, "Link.TButton", visivel=False)
        rodape = self.rodape = ttk.Frame(q)              # só aparece por "•••"
        ttk.Label(rodape, text="Observações", style="Discreto.TLabel").pack(side="left", padx=(0, 8))
        obs = self.ent_obs_andamento = ttk.Entry(rodape, textvariable=self.var_obs)
        obs.pack(side="left", fill="x", expand=True)
        obs.bind("<FocusOut>", lambda e: self._guardar_observacao())
        self.quadros = {chave: ttk.Frame(q) for chave, _r in LISTAS}
        self.tv_lidos = tema.criar_tabela(self.quadros["contados"], ("Animal", "Categoria", "Lote"),
                                          (460, 150, 150), so_com_linhas=True)
        self.tv_faltando = tema.criar_tabela(self.quadros["faltando"], ("Animal", "Categoria", "Lote", "Pasto"),
                                             (420, 120, 120, 150), so_com_linhas=True)
        self.tv_fora = tema.criar_tabela(self.quadros["fora"], ("Animal ou chip", "Situação", "Detalhe"),
                                         (360, 160, 280), so_com_linhas=True)
        self.tabelas = {"contados": self.tv_lidos, "faltando": self.tv_faltando, "fora": self.tv_fora}
        for tv in self.tabelas.values():
            tv.bind("<Double-1>", lambda e: self.abrir_ficha())
            tv.bind("<<TreeviewSelect>>", lambda e: self._botoes_da_lista())

        ligar_enter(self.ent, self.digitado)
        for campo in (self.ent, self.tv_lidos, self.tv_fora):
            ligar_desfazer(campo, lambda: self.apagar(ultimo=True))
        self.ent_nome.insert(0, C.nome_sugerido())
        self._mostrar_lista()
        self._mostrar(tema.COR_NEUTRA, "")
        self._montar_estado()

    def _mostrar_opcionais(self):
        self.bt_opcionais.grid_remove()
        for w in self._opcionais:
            w.grid()

    def _mostrar_obs(self):
        self.rodape.pack(fill="x", side="bottom", pady=(10, 0), before=self.quadros[self.listas.get()])
        self.ent_obs_andamento.focus_set()

    def _mostrar_lista(self):
        for chave, quadro in self.quadros.items():
            quadro.pack_forget()
        self.quadros[self.listas.get()].pack(fill="both", expand=True)
        self._botoes_da_lista()

    # ------------------------- estado da tela -------------------------
    def atualizar(self):
        self._ids_fazendas, nomes = nomes_e_ids(self.app)
        self.cb_fazenda["values"] = nomes
        aberta = C.aberta(self.app.db)
        if aberta is not None and aberta["id"] != self.contagem_id:      # contagem que ficou em andamento
            self.contagem_id = aberta["id"]
            self.feitos = []
            self._preencher_campos(aberta)
            self._mostrar(tema.COR_NOVO, f"Contagem “{aberta['nome']}” em andamento, iniciada em "
                                         f"{data_br(aberta['inicio'])}. Continue passando o bastão.")
        elif aberta is None and self.contagem_id is not None:
            self.contagem_id = None
        if self.contagem_id is None and self.cb_fazenda.get() not in self._ids_fazendas:
            self.cb_fazenda.set(nomes[0] if len(nomes) == 1 else "")
        self._fazenda_mudou(manter=True)
        self._montar_estado()
        self._redesenhar()

    def focar(self):
        (self.ent if self.contagem_id else self.cb_fazenda).focus_set()

    def _preencher_campos(self, c):
        self.finalizada = None
        self.cb_fazenda.set(c["fazenda"] or "")
        self.cb_lote.set(c["lote"] or FAZENDA_INTEIRA)
        for campo, valor in ((self.ent_nome, c["nome"]), (self.ent_responsavel, c["responsavel"]),
                             (self.ent_obs, c["observacao"])):
            campo.config(state="normal")
            campo.delete(0, "end")
            campo.insert(0, valor or "")

    def _fazenda_mudou(self, manter=False):
        fazenda_id = self._ids_fazendas.get(self.cb_fazenda.get())
        lotes = C.lotes_da_fazenda(self.app.db, fazenda_id) if fazenda_id else []
        self.cb_lote["values"] = [FAZENDA_INTEIRA] + lotes
        if not manter or not self.cb_lote.get():
            self.cb_lote.set(FAZENDA_INTEIRA)

    def _montar_estado(self):
        """Antes: só a escolha do que contar. Durante: só o placar, o campo e as listas."""
        andando = self.contagem_id is not None
        c = C.contagem(self.app.db, self.contagem_id) if andando else None
        self.cab.mudar("Contagem", f"{c['fazenda']}{', lote ' + c['lote'] if c['lote'] else ' (fazenda inteira)'}  ·  "
                                   f"{c['nome']}" if andando else "")
        for quadro in (self.quadro_inicio, self.quadro_andamento, self.lbl_resultado):
            quadro.pack_forget()
        if andando:
            self.lbl_resultado.pack(fill="x", pady=(0, 16))
            self.quadro_andamento.pack(fill="both", expand=True)
        else:
            if self.lbl_resultado.cget("text"):
                self.lbl_resultado.pack(fill="x", pady=(0, 16))
            self.quadro_inicio.pack(fill="x", pady=(8, 0))
        self.cab.acoes.mostrar(self.bt_principal, andando)
        self.bt_anteriores.mudar(visivel=not andando)
        self.bt_obs.mudar(visivel=andando)
        self.rodape.pack_forget()
        self.cab.acoes.mostrar(self.bt_relatorio, not andando and self.finalizada is not None)

    def _botoes_da_lista(self):
        """Só os botões que servem para a lista aberta e a linha marcada."""
        chave = self.listas.get()
        sel = self.tabelas[chave].selection()
        apagavel = bool(sel) and chave != "faltando"
        self.bt_apagar.config(text="Apagar selecionada" if apagavel else "Apagar última")
        self.acoes.mostrar(self.bt_apagar, apagavel or bool(self.feitos))
        self.acoes.mostrar(self.bt_ficha, bool(sel))
        self.acoes.mostrar(self.bt_trazer, chave == "fora" and self.contagem_id is not None
                           and C.resumo(self.app.db, self.contagem_id)["de_fora"] > 0)

    def _mostrar(self, cor, texto, som=None):
        self.lbl_resultado.mostrar(cor, texto)
        if texto and not self.lbl_resultado.winfo_manager():
            self.lbl_resultado.pack(fill="x", pady=(0, 16), after=self.cab)
        if som:
            self.app.som(som)

    def _redesenhar(self):
        db, cid = self.app.db, self.contagem_id
        if cid is None:
            for tv in self.tabelas.values():
                tema.preencher(tv, [])
            return
        r = C.resumo(db, cid)
        self.lbl_placar.config(
            foreground=tema.COR_OK if r["esperados"] and not r["faltando"] else tema.TEXTO,
            text=f"{r['contados']} de {r['esperados']}")
        lidos = C.itens(db, cid)
        tema.preencher(self.tv_lidos, [
            (f"i{i['id']}", (C.texto_do_item(i), i["categoria"], i["lote"]),
             ("ok",)) for i in lidos if i["resultado"] == C.CONTADO])
        tema.preencher(self.tv_fora, [
            (f"i{i['id']}", (C.texto_do_item(i), C.DESCRICOES[i["resultado"]], i["detalhe"]),
             (RESULTADOS[i["resultado"]][2],)) for i in lidos if i["resultado"] != C.CONTADO])
        tema.preencher(self.tv_faltando, [
            (f"a{a['id']}", (R.resumo(a), a["categoria"], a["lote"], a["pasto"]), ())
            for a in C.faltando(db, cid)])
        for chave, n in (("contados", r["contados"]), ("faltando", r["faltando"]), ("fora", r["de_fora"] + r["sem_animal"])):
            self.listas.rotulo(chave, f"{dict(LISTAS)[chave]} ({n})")
        self._botoes_da_lista()

    def _guardar_observacao(self):
        if self.contagem_id is not None:
            C.alterar_observacao(self.app.db, self.contagem_id, self.ent_obs.get())

    # ------------------------- iniciar e finalizar -------------------------
    def iniciar_ou_finalizar(self):
        return self.finalizar() if self.contagem_id is not None else self.iniciar()

    def iniciar(self):
        lote = self.cb_lote.get().strip()
        try:
            self.contagem_id = C.iniciar(self.app.db, self._ids_fazendas.get(self.cb_fazenda.get()),
                                         "" if lote == FAZENDA_INTEIRA else lote, self.ent_nome.get(),
                                         self.ent_responsavel.get(), self.ent_obs.get())
        except C.ErroContagem as e:
            self._mostrar(tema.COR_ERRO, str(e), "erro")
            return None
        self.feitos = []
        self.finalizada = None
        self.listas.set("contados")
        self._mostrar_lista()
        c = C.contagem(self.app.db, self.contagem_id)
        esperados = C.resumo(self.app.db, self.contagem_id)["esperados"]
        self._mostrar(tema.COR_NOVO, f"Contagem iniciada: {c['fazenda']}"
                                     + (f", lote {c['lote']}" if c["lote"] else " (fazenda inteira)")
                                     + f". {esperados} animal(is) esperado(s). Passe o bastão.", "novo")
        self._montar_estado()
        self._redesenhar()
        self.ent.focus_set()
        return self.contagem_id

    def finalizar(self):
        cid = self.contagem_id
        r = C.resumo(self.app.db, cid)
        if r["faltando"] and not messagebox.askyesno(
                "Finalizar contagem", f"Ainda faltam {r['faltando']} animal(is) dos {r['esperados']} esperados.\n\n"
                                      "Finalizar assim mesmo? Eles ficam registrados como faltando.",
                parent=self, icon="warning"):
            return None
        self._guardar_observacao()
        totais = C.finalizar(self.app.db, cid)
        c = C.contagem(self.app.db, cid)
        self.contagem_id = None
        self.feitos = []
        self._montar_estado()
        self._redesenhar()
        self._mostrar(tema.COR_SAIDA, f"Contagem “{c['nome']}” finalizada: {totais['contados']} contados de "
                                      f"{totais['esperados']}, {totais['faltando']} faltando.", "ok")
        self.finalizada = cid
        self._montar_estado()
        if not relatorios.opcao(self.app, "confirmar_relatorio"):       # sem perguntar: emite sozinho
            try:
                relatorios.gerar_contagem(self.app, cid)
            except Exception:
                log.exception("Falha ao gerar o relatório da contagem %s", cid)
        return totais

    # ------------------------- leituras -------------------------
    def chip_lido(self, tag):
        if self.contagem_id is None:
            self._mostrar(tema.COR_ERRO, "Nenhuma contagem em andamento. Escolha a fazenda e clique em Iniciar.",
                          "erro")
            return None
        try:
            resultado, item_id = C.registrar_chip(self.app.db, self.contagem_id, tag)
        except C.ErroContagem as e:
            self._mostrar(tema.COR_ERRO, str(e), "erro")
            return None
        animal = R.animal_do_brinco(self.app.db, tag)
        return self._registrado(resultado, item_id, R.resumo(animal) if animal else ID.formatar(tag))

    def digitado(self, _=None):
        texto = self.var_texto.get().strip()
        if not texto or self.contagem_id is None:
            return "break"
        limpo = "".join(texto.split())
        if limpo.isdigit() and len(limpo) == 15:
            self.var_texto.set("")
            self.chip_lido(limpo)
            return "break"
        achados = R.achar_animais(self.app.db, texto)
        self.ent.selection_range(0, "end")
        if not achados:
            self._mostrar(tema.COR_ERRO, f"Nenhum animal do rebanho com chip, brinco ou marca “{texto}”.", "erro")
        elif len(achados) > 1:
            self._mostrar(tema.COR_ERRO, f"{len(achados)} animais combinam com “{texto}” (cores diferentes?). "
                                         "Leia o chip desse animal.", "erro")
        else:
            self.var_texto.set("")
            try:
                resultado, item_id = C.registrar_animal(self.app.db, self.contagem_id, achados[0])
            except C.ErroContagem as e:
                self._mostrar(tema.COR_ERRO, str(e), "erro")
                return "break"
            self._registrado(resultado, item_id, R.resumo(achados[0]))
        return "break"

    def _registrado(self, resultado, item_id, quem):
        cor, som, _estilo, texto = RESULTADOS[resultado]
        if item_id is not None:
            self.feitos.insert(0, item_id)
        self._redesenhar()
        r = C.resumo(self.app.db, self.contagem_id)
        self._mostrar(cor, f"{texto}: {quem}   ·   faltam {r['faltando']}", som)
        if resultado != C.JA_CONTADO and r["esperados"] and not r["faltando"] and resultado == C.CONTADO:
            self._mostrar(tema.COR_OK, f"CONTADO: {quem}   ·   TODOS OS {r['esperados']} ESPERADOS FORAM CONTADOS", som)
        return resultado

    def _item_selecionado(self):
        sel = self.tabelas[self.listas.get()].selection()
        return int(sel[0][1:]) if sel and sel[0].startswith("i") else None

    def apagar(self, ultimo=False):
        if self.contagem_id is None:
            return
        item_id = None if ultimo else self._item_selecionado()
        if item_id is None and self.feitos:
            item_id = self.feitos[0]
        if item_id is None:
            return
        C.desfazer_item(self.app.db, item_id)
        if item_id in self.feitos:
            self.feitos.remove(item_id)
        self._redesenhar()
        self._mostrar(tema.COR_SAIDA, "Leitura apagada: esse animal volta a constar como não contado.", "ok")
        self.ent.focus_set()

    def trazer_de_fora(self):
        r = C.resumo(self.app.db, self.contagem_id)
        c = C.contagem(self.app.db, self.contagem_id)
        destino = c["fazenda"] + (f", lote {c['lote']}" if c["lote"] else "")
        if not messagebox.askyesno(
                "Trazer os de fora", f"{r['de_fora']} animal(is) lido(s) constam em outra fazenda ou outro lote.\n\n"
                                     f"Passar todos para {destino}?\nOs de outra fazenda são transferidos, e a "
                                     "mudança fica no histórico de cada um.", parent=self):
            return 0
        trazidos = C.trazer_de_fora(self.app.db, self.contagem_id)
        self._redesenhar()
        self._mostrar(tema.COR_OK, f"{trazidos} animal(is) passaram a constar em {destino} e contam como contados.", "ok")
        return trazidos

    def abrir_ficha(self):
        atual = self.tabelas[self.listas.get()]
        sel = atual.selection()
        if not sel:
            return
        if sel[0].startswith("a"):
            ficha.abrir(self.app, int(sel[0][1:]))
        else:
            linha = self.app.db.con.execute("SELECT animal_id FROM contagem_itens WHERE id=?", (int(sel[0][1:]),)).fetchone()
            if linha and linha["animal_id"]:
                ficha.abrir(self.app, linha["animal_id"])

    def abrir_anteriores(self):
        return contagens_anteriores(self.app)


def contagens_anteriores(app):
    """Janela com as contagens já feitas; dá para emitir de novo o relatório de qualquer uma."""
    if app.dialogo_aberto:
        return None
    app.dialogo_aberto = True
    win = tk.Toplevel(app.root)
    win.title("Contagens anteriores")
    win.transient(app.root)
    win.geometry("980x460")
    frm = ttk.Frame(win, padding=20)
    frm.pack(fill="both", expand=True)
    botoes = ttk.Frame(frm)
    botoes.pack(fill="x", side="bottom", pady=(8, 0))
    tv = tema.criar_tabela(frm, ("Nº", "Nome", "Fazenda", "Lote", "Início", "Fim", "Esperados", "Contados", "Faltando",
                                 "De fora"), (40, 150, 140, 90, 120, 120, 75, 75, 75, 65))
    tema.preencher(tv, [(str(c["id"]), (c["id"], c["nome"], c["fazenda"], c["lote"] or "(inteira)", data_br(c["inicio"]),
                                        data_br(c["fim"]) if c["fim"] else "(em andamento)", c["esperados"] or "",
                                        c["contados"] or "", c["faltando"] if c["fim"] else "", c["de_fora"] or ""),
                         ("falta",) if c["faltando"] else ()) for c in C.listar(app.db)])

    def fechar(_=None):
        app.dialogo_aberto = False
        win.destroy()

    def relatorio():
        sel = tv.selection()
        return relatorios.gerar_contagem(app, int(sel[0])) if sel else None

    ttk.Button(botoes, text="Fechar", command=fechar).pack(side="right")
    ttk.Button(botoes, text="Ver relatório da selecionada", style="Principal.TButton", command=relatorio).pack(side="right", padx=6)
    tv.bind("<Double-1>", lambda e: relatorio())
    win.bind("<Escape>", fechar)
    win.protocol("WM_DELETE_WINDOW", fechar)
    win.tv, win.relatorio, win.fechar = tv, relatorio, fechar          # para os testes
    app.ativar_janela(win)
    return win
