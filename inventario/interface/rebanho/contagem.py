"""Aba "Contagem": o balanço do rebanho.

Escolhe-se a fazenda, o lote e as informações da contagem uma vez; depois é só passar o bastão nos
animais. A tela mostra ao vivo quantos foram contados, quantos faltam e quem apareceu sem ser
esperado. As regras ficam em inventario/contagem.py. Uma contagem em andamento sobrevive ao
fechamento do programa: ao voltar a esta aba, ela continua de onde parou.
"""

import logging
import tkinter as tk
from tkinter import messagebox, ttk

from inventario import contagem as C
from inventario import identificacao as ID
from inventario import rebanho as R
from inventario.interface import tema
from inventario.interface.dialogos import relatorios
from inventario.interface.dialogos.cadastro_rapido import em_maiusculas
from inventario.interface.rebanho import ficha
from inventario.interface.rebanho.fazendas import nomes_e_ids
from inventario.interface.util import data_br

log = logging.getLogger("inventario.app")

FAZENDA_INTEIRA = "(fazenda inteira)"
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
        super().__init__(pai, padding=10)
        self.app = app
        self.contagem_id = None
        self.feitos = []                    # ids dos itens gravados agora, o mais novo primeiro (para o Cmd+Z)
        self._ids_fazendas = {}

        # ---- o que está sendo contado ----
        q = ttk.LabelFrame(self, text=" O que vai ser contado ", padding=(10, 6))
        q.pack(fill="x")
        l1 = ttk.Frame(q)
        l1.pack(fill="x")
        ttk.Label(l1, text="Fazenda:", font=("Helvetica", 13, "bold")).pack(side="left")
        self.cb_fazenda = ttk.Combobox(l1, width=16, state="readonly")
        self.cb_fazenda.pack(side="left", padx=(4, 12))
        self.cb_fazenda.bind("<<ComboboxSelected>>", lambda e: self._fazenda_mudou())
        ttk.Label(l1, text="Lote:").pack(side="left")
        self.cb_lote = ttk.Combobox(l1, width=14)
        self.cb_lote.pack(side="left", padx=(4, 12))
        ttk.Label(l1, text="Nome:").pack(side="left")
        self.ent_nome = ttk.Entry(l1, width=14)
        self.ent_nome.pack(side="left", padx=(4, 12))
        ttk.Label(l1, text="Responsável:").pack(side="left")
        self.ent_responsavel = ttk.Entry(l1, width=10)
        self.ent_responsavel.pack(side="left", padx=(4, 0), fill="x", expand=True)
        l2 = ttk.Frame(q)
        l2.pack(fill="x", pady=(6, 0))
        ttk.Label(l2, text="Observações:").pack(side="left")
        self.bt_anteriores = ttk.Button(l2, text="Contagens anteriores…", command=self.abrir_anteriores)
        self.bt_anteriores.pack(side="right")
        self.bt_principal = ttk.Button(l2, text="▶ Iniciar contagem", command=self.iniciar_ou_finalizar)
        self.bt_principal.pack(side="right", padx=6)
        self.ent_obs = ttk.Entry(l2)
        self.ent_obs.pack(side="left", fill="x", expand=True, padx=(4, 6))
        self.ent_obs.bind("<FocusOut>", lambda e: self._guardar_observacao())

        # ---- o placar e a leitura ----
        self.lbl_placar = ttk.Label(self, anchor="w", font=("Helvetica", 22, "bold"))
        self.lbl_placar.pack(fill="x", pady=(10, 4))
        linha = ttk.Frame(self)
        linha.pack(fill="x")
        ttk.Label(linha, text="Passe o bastão nos animais. Sem bastão: digite o chip, o número do brinco ou a marca "
                              "de fogo e Enter:").pack(side="left")
        self.var_texto = tk.StringVar()
        em_maiusculas(self.var_texto)
        self.ent = ttk.Entry(linha, textvariable=self.var_texto, font=("Helvetica", 16, "bold"), width=16)
        self.ent.pack(side="left", padx=(8, 0))
        self.lbl_resultado = tk.Label(self, anchor="w", padx=12, pady=8, fg="white", bg=tema.COR_NEUTRA,
                                      font=("Helvetica", 15, "bold"))
        self.lbl_resultado.pack(fill="x", pady=(6, 4))

        # ---- as listas ----
        rodape = ttk.Frame(self)
        rodape.pack(fill="x", side="bottom", pady=(6, 0))
        self.bt_apagar = ttk.Button(rodape, text="Apagar última leitura (Cmd+Z)", command=lambda: self.apagar(ultimo=True))
        self.bt_apagar.pack(side="left")
        self.bt_apagar_sel = ttk.Button(rodape, text="Apagar selecionada", command=self.apagar)
        self.bt_apagar_sel.pack(side="left", padx=6)
        ttk.Button(rodape, text="Abrir ficha", command=self.abrir_ficha).pack(side="left")
        self.bt_trazer = ttk.Button(rodape, text="Trazer os de fora para cá…", command=self.trazer_de_fora)
        self.bt_trazer.pack(side="right")
        self.listas = ttk.Notebook(self)
        self.listas.pack(fill="both", expand=True)
        q_lidos, q_faltando, q_fora = (ttk.Frame(self.listas) for _ in range(3))
        for quadro, nome in ((q_lidos, "Contados"), (q_faltando, "Faltando"), (q_fora, "Fora do esperado")):
            self.listas.add(quadro, text=nome)
        self.tv_lidos = tema.criar_tabela(q_lidos, ("Animal", "Sexo", "Raça", "Categoria", "Lote", "Lido em"),
                                          (330, 60, 100, 95, 110, 125))
        self.tv_faltando = tema.criar_tabela(q_faltando, ("Animal", "Sexo", "Raça", "Categoria", "Lote", "Pasto"),
                                             (330, 60, 100, 95, 110, 125))
        self.tv_fora = tema.criar_tabela(q_fora, ("Animal ou chip", "Situação", "Detalhe", "Lido em"),
                                         (300, 130, 250, 125))
        for tv in (self.tv_lidos, self.tv_faltando, self.tv_fora):
            tv.bind("<Double-1>", lambda e: self.abrir_ficha())

        for tecla in ("<Return>", "<KP_Enter>"):
            self.ent.bind(tecla, self.digitado)
        for campo in (self.ent, self.tv_lidos, self.tv_fora):
            for tecla in ("<Command-z>", "<Control-z>"):
                campo.bind(tecla, lambda e: (self.apagar(ultimo=True), "break")[1])
        self.ent_nome.insert(0, C.nome_sugerido())
        self._mostrar(tema.COR_NEUTRA, "Escolha a fazenda e o lote e clique em Iniciar contagem.")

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
        self._travar_campos()
        self._redesenhar()

    def focar(self):
        (self.ent if self.contagem_id else self.cb_fazenda).focus_set()

    def _preencher_campos(self, c):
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

    def _travar_campos(self):
        """Com a contagem em andamento, fazenda, lote, nome e responsável não mudam; só as observações."""
        andando = self.contagem_id is not None
        self.cb_fazenda.config(state="disabled" if andando else "readonly")
        for campo in (self.cb_lote, self.ent_nome, self.ent_responsavel):
            campo.config(state="disabled" if andando else "normal")
        self.ent.config(state="normal" if andando else "disabled")
        self.bt_principal.config(text="■ Finalizar contagem" if andando else "▶ Iniciar contagem")
        self.bt_anteriores.state(["disabled"] if andando else ["!disabled"])

    def _mostrar(self, cor, texto, som=None):
        self.lbl_resultado.config(bg=cor, text=texto)
        if som:
            self.app.som(som)

    def _redesenhar(self):
        db, cid = self.app.db, self.contagem_id
        if cid is None:
            self.lbl_placar.config(text="Nenhuma contagem em andamento", foreground=tema.COR_DISCRETA)
            for tv in (self.tv_lidos, self.tv_faltando, self.tv_fora):
                tema.preencher(tv, [])
            for i, nome in enumerate(("Contados", "Faltando", "Fora do esperado")):
                self.listas.tab(i, text=nome)
            for b in (self.bt_apagar, self.bt_apagar_sel, self.bt_trazer):
                b.state(["disabled"])
            return
        r = C.resumo(db, cid)
        self.lbl_placar.config(
            foreground=tema.COR_OK if r["esperados"] and not r["faltando"] else "",
            text=f"{r['contados']} contados de {r['esperados']}   ·   faltam {r['faltando']}"
                 + (f"   ·   {r['de_fora']} de fora" if r["de_fora"] else "")
                 + (f"   ·   {r['sem_animal']} sem animal" if r["sem_animal"] else ""))
        lidos = C.itens(db, cid)
        sexo = lambda x: R.SEXOS.get(x["sexo"], "")
        tema.preencher(self.tv_lidos, [
            (f"i{i['id']}", (C.texto_do_item(i), sexo(i), i["raca"], i["categoria"], i["lote"], data_br(i["lido_em"])),
             ("ok",)) for i in lidos if i["resultado"] == C.CONTADO])
        tema.preencher(self.tv_fora, [
            (f"i{i['id']}", (C.texto_do_item(i), C.DESCRICOES[i["resultado"]], i["detalhe"], data_br(i["lido_em"])),
             (RESULTADOS[i["resultado"]][2],)) for i in lidos if i["resultado"] != C.CONTADO])
        tema.preencher(self.tv_faltando, [
            (f"a{a['id']}", (R.resumo(a), sexo(a), a["raca"], a["categoria"], a["lote"], a["pasto"]), ("falta",))
            for a in C.faltando(db, cid)])
        self.listas.tab(0, text=f"Contados ({r['contados']})")
        self.listas.tab(1, text=f"Faltando ({r['faltando']})")
        self.listas.tab(2, text=f"Fora do esperado ({r['de_fora'] + r['sem_animal']})")
        self.bt_apagar.state(["!disabled"] if self.feitos else ["disabled"])
        self.bt_apagar_sel.state(["!disabled"] if lidos else ["disabled"])
        self.bt_trazer.state(["!disabled"] if r["de_fora"] else ["disabled"])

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
        c = C.contagem(self.app.db, self.contagem_id)
        esperados = C.resumo(self.app.db, self.contagem_id)["esperados"]
        self._mostrar(tema.COR_NOVO, f"Contagem iniciada: {c['fazenda']}"
                                     + (f", lote {c['lote']}" if c["lote"] else " (fazenda inteira)")
                                     + f". {esperados} animal(is) esperado(s). Passe o bastão.", "novo")
        self._travar_campos()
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
        self._travar_campos()
        self._redesenhar()
        self._mostrar(tema.COR_SAIDA, f"Contagem “{c['nome']}” finalizada: {totais['contados']} contados de "
                                      f"{totais['esperados']}, {totais['faltando']} faltando.", "ok")
        if self.app._perguntar_relatorio("Emitir o relatório desta contagem?",
                                         f"“{c['nome']}”: {totais['contados']} contados, {totais['faltando']} faltando."):
            try:
                relatorios.gerar_contagem(self.app, cid)
            except Exception:
                log.exception("Falha ao gerar o relatório da contagem %s", cid)
        return totais

    # ------------------------- leituras -------------------------
    def chip_lido(self, tag):
        if self.contagem_id is None:
            self._mostrar(tema.COR_ERRO, "Nenhuma contagem em andamento. Escolha a fazenda e clique em Iniciar contagem.",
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
        for tv in (self.tv_lidos, self.tv_fora):
            if self.listas.index("current") == self.listas.index(tv.master.master) and tv.selection():
                return int(tv.selection()[0][1:])
        return None

    def apagar(self, ultimo=False):
        if self.contagem_id is None:
            return
        item_id = (self.feitos[0] if self.feitos else None) if ultimo else self._item_selecionado()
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
        atual = (self.tv_lidos, self.tv_faltando, self.tv_fora)[self.listas.index("current")]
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
    win.geometry("940x420")
    frm = ttk.Frame(win, padding=12)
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

    ttk.Button(botoes, text="Fechar (Esc)", command=fechar).pack(side="right")
    ttk.Button(botoes, text="Emitir o relatório da selecionada", command=relatorio).pack(side="right", padx=6)
    tv.bind("<Double-1>", lambda e: relatorio())
    win.bind("<Escape>", fechar)
    win.protocol("WM_DELETE_WINDOW", fechar)
    win.tv, win.relatorio, win.fechar = tv, relatorio, fechar          # para os testes
    app.ativar_janela(win)
    return win
