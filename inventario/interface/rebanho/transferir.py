"""Aba "Transferir": escolhe-se o destino uma vez e depois é só ler os animais em sequência.

Cada leitura do bastão (ou número digitado + Enter) leva aquele animal para a fazenda de destino e
grava a transferência na linha do tempo dele. Também tem a janelinha usada pela aba Animais para
transferir os animais selecionados na lista.
"""

import logging
import tkinter as tk
from tkinter import ttk

from inventario import rebanho as R
from inventario.interface import tema
from inventario.interface.dialogos.cadastro_rapido import em_maiusculas
from inventario.interface.rebanho.fazendas import nomes_e_ids

log = logging.getLogger("inventario.app")


class AbaTransferir(ttk.Frame):
    titulo = "Transferir"

    def __init__(self, pai, app):
        super().__init__(pai, padding=10)
        self.app = app
        self.feitos = []                    # [{iid, evento_id, animal_id}], o mais novo primeiro
        self._ids_fazendas = {}
        destino = ttk.LabelFrame(self, text=" Destino (vale para todos os animais lidos) ", padding=(10, 6))
        destino.pack(fill="x")
        ttk.Label(destino, text="Levar para a fazenda:", font=("Helvetica", 13, "bold")).pack(side="left")
        self.cb_fazenda = ttk.Combobox(destino, width=26, state="readonly")
        self.cb_fazenda.pack(side="left", padx=(6, 16))
        ttk.Label(destino, text="Pasto:").pack(side="left")
        self.cb_pasto = ttk.Combobox(destino, width=16)
        self.cb_pasto.pack(side="left", padx=(4, 8))
        ttk.Label(destino, text="(opcional)", style="Discreto.TLabel").pack(side="left")

        linha = ttk.Frame(self)
        linha.pack(fill="x", pady=(12, 0))
        ttk.Label(linha, text="Leia o chip com o bastão, ou digite o chip, o número do brinco ou a marca de fogo e Enter:"
                  ).pack(anchor="w")
        self.var_texto = tk.StringVar()
        em_maiusculas(self.var_texto)
        self.ent = ttk.Entry(linha, textvariable=self.var_texto, font=("Helvetica", 24, "bold"), width=18)
        self.ent.pack(anchor="w", pady=(2, 0))
        self.lbl_resultado = tk.Label(self, anchor="w", padx=12, pady=8, fg="white", bg=tema.COR_NEUTRA,
                                      font=("Helvetica", 15, "bold"))
        self.lbl_resultado.pack(fill="x", pady=(10, 6))

        rodape = ttk.Frame(self)
        rodape.pack(fill="x", side="bottom", pady=(6, 0))
        self.bt_apagar = ttk.Button(rodape, text="Desfazer a última (Cmd+Z)", command=lambda: self.desfazer(ultimo=True))
        self.bt_apagar.pack(side="left")
        ttk.Button(rodape, text="Desfazer a selecionada", command=self.desfazer).pack(side="left", padx=6)
        self.lbl_contador = ttk.Label(rodape, font=("Helvetica", 13, "bold"))
        self.lbl_contador.pack(side="right")
        self.tv = tema.criar_tabela(self, ("Animal", "Identificação", "Saiu de", "Foi para", "Pasto"),
                                    (55, 330, 180, 180, 120))
        for tecla in ("<Return>", "<KP_Enter>"):
            self.ent.bind(tecla, self.digitado)
        for campo in (self.ent, self.tv):
            for tecla in ("<Command-z>", "<Control-z>"):
                campo.bind(tecla, lambda e: (self.desfazer(ultimo=True), "break")[1])
        self._mostrar(tema.COR_NEUTRA, "Escolha a fazenda de destino e leia os animais.")
        self._contar()

    def atualizar(self):
        self._ids_fazendas, nomes = nomes_e_ids(self.app)
        self.cb_fazenda["values"] = nomes
        if self.cb_fazenda.get() not in self._ids_fazendas:
            self.cb_fazenda.set("")
        self.cb_pasto["values"] = R.valores_usados(self.app.db, "pasto")

    def focar(self):
        self.ent.focus_set()

    def _mostrar(self, cor, texto, som=None):
        self.lbl_resultado.config(bg=cor, text=texto)
        if som:
            self.app.som(som)

    def _contar(self):
        self.lbl_contador.config(text=f"{len(self.feitos)} animal(is) transferido(s) agora")
        self.bt_apagar.state(["!disabled"] if self.feitos else ["disabled"])

    def chip_lido(self, tag):
        animal = R.animal_do_brinco(self.app.db, tag)
        if animal is None:
            self._mostrar(tema.COR_ERRO, "Esse chip não está em nenhum animal. Identifique o animal primeiro.", "erro")
            return None
        return self.transferir(animal)

    def digitado(self, _=None):
        texto = self.var_texto.get().strip()
        if not texto:
            return "break"
        achados = R.achar_animais(self.app.db, texto)
        self.ent.selection_range(0, "end")
        if not achados:
            self._mostrar(tema.COR_ERRO, f"Nenhum animal do rebanho com chip, brinco ou marca “{texto}”.", "erro")
        elif len(achados) > 1:
            self._mostrar(tema.COR_ERRO, f"{len(achados)} animais combinam com “{texto}” (cores diferentes?). "
                                         "Leia o chip, ou transfira pela aba Animais.", "erro")
        else:
            self.var_texto.set("")
            self.transferir(achados[0])
        return "break"

    def transferir(self, animal):
        destino = self._ids_fazendas.get(self.cb_fazenda.get())
        try:
            evento_id = R.transferir(self.app.db, animal["id"], destino, self.cb_pasto.get())
        except R.ErroRebanho as e:
            self._mostrar(tema.COR_ERRO, str(e), "erro")
            return None
        if evento_id is None:
            self._mostrar(tema.COR_REPETIDO, f"Animal {R.resumo(animal)} já está em {animal['fazenda']}.", "repetido")
            return None
        depois = R.animal(self.app.db, animal["id"])
        iid = self.tv.insert("", 0, values=(animal["id"], R.resumo(animal), animal["fazenda"], depois["fazenda"],
                                            depois["pasto"]), tags=("ok",))
        self.feitos.insert(0, {"iid": iid, "evento_id": evento_id, "animal_id": animal["id"]})
        self._mostrar(tema.COR_OK, f"TRANSFERIDO: animal {R.resumo(animal)}  ·  {animal['fazenda']} → {depois['fazenda']}",
                      "ok")
        self._contar()
        return evento_id

    def desfazer(self, ultimo=False):
        if not self.feitos:
            return
        selecionada = None if ultimo else next(iter(self.tv.selection()), None)
        registro = next((r for r in self.feitos if r["iid"] == selecionada), None) if selecionada else self.feitos[0]
        if registro is None:
            return
        try:
            R.desfazer_transferencia(self.app.db, registro["evento_id"])
        except R.ErroRebanho as e:
            self._mostrar(tema.COR_ERRO, str(e), "erro")
            return
        self.feitos.remove(registro)
        self.tv.delete(registro["iid"])
        self._mostrar(tema.COR_SAIDA, f"Transferência do animal nº {registro['animal_id']} desfeita.", "ok")
        self._contar()
        self.ent.focus_set()


def transferir_selecionados(app, animais_ids, ao_terminar=None):
    """Janelinha: escolhe a fazenda e o pasto de destino e transfere os animais da lista."""
    if app.dialogo_aberto or not animais_ids:
        return None
    app.dialogo_aberto = True
    ids_fazendas, nomes = nomes_e_ids(app)
    win = tk.Toplevel(app.root)
    win.title("Transferir animais")
    win.transient(app.root)
    win.resizable(False, False)
    frm = ttk.Frame(win, padding=16)
    frm.pack()
    ttk.Label(frm, text=f"Transferir {len(animais_ids)} animal(is) para:", font=("Helvetica", 14, "bold")
              ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))
    ttk.Label(frm, text="Fazenda").grid(row=1, column=0, sticky="w", padx=(0, 10), pady=4)
    cb_fazenda = ttk.Combobox(frm, width=30, state="readonly", values=nomes)
    cb_fazenda.grid(row=1, column=1, pady=4)
    ttk.Label(frm, text="Pasto (opcional)").grid(row=2, column=0, sticky="w", padx=(0, 10), pady=4)
    cb_pasto = ttk.Combobox(frm, width=30, values=R.valores_usados(app.db, "pasto"))
    cb_pasto.grid(row=2, column=1, pady=4)
    lbl_erro = tk.Label(frm, text="", fg=tema.COR_ERRO, anchor="w")
    lbl_erro.grid(row=3, column=0, columnspan=2, sticky="we")

    def fechar(_=None):
        app.dialogo_aberto = False
        win.destroy()

    def confirmar(_=None):
        destino = ids_fazendas.get(cb_fazenda.get())
        try:
            with app.db.transacao():                # ou vão todos, ou nenhum
                feitas = sum(1 for aid in animais_ids
                             if R.transferir(app.db, aid, destino, cb_pasto.get()) is not None)
        except R.ErroRebanho as e:
            lbl_erro.config(text=str(e))
            return
        log.info("Transferência pela lista: %d de %d animal(is) para a fazenda %s", feitas, len(animais_ids), destino)
        fechar()
        if ao_terminar:
            ao_terminar(feitas)

    botoes = ttk.Frame(frm)
    botoes.grid(row=4, column=0, columnspan=2, sticky="e", pady=(10, 0))
    ttk.Button(botoes, text="Cancelar", command=fechar).pack(side="right")
    ttk.Button(botoes, text="Transferir", command=confirmar).pack(side="right", padx=6)
    win.bind("<Escape>", fechar)
    win.protocol("WM_DELETE_WINDOW", fechar)
    win.confirmar, win.cb_fazenda, win.cb_pasto = confirmar, cb_fazenda, cb_pasto      # para os testes
    app.ativar_janela(win)
    return win
