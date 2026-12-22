"""Barra lateral: uma tarefa por linha. Um clique leva direto à tela da tarefa, sem módulos nem abas."""

import tkinter as tk

from inventario.interface import tema

# (grupo, [(página, rótulo), ...])
GRUPOS = (
    ("ESTOQUE DE BRINCOS", (("entrada", "Entrada"), ("saida", "Saída"), ("conferencia", "Conferência"),
                            ("brincos", "Brincos"))),
    ("REBANHO", (("identificar", "Identificar"), ("transferir", "Transferir"), ("contagem", "Contagem"),
                 ("animais", "Animais"))),
)
PAGINAS = tuple(p for _g, itens in GRUPOS for p, _r in itens)
# páginas que não ficam na barra: qual linha fica marcada quando elas estão na tela
MARCAR_COMO = {"resultado": "conferencia", "fazendas": "animais"}


class Lateral(tk.Frame):
    def __init__(self, pai, app):
        super().__init__(pai, bg=tema.COR_LATERAL, width=208)
        self.pack_propagate(False)
        self.app = app
        self.itens = {}
        for grupo, itens in GRUPOS:
            tk.Label(self, text=grupo, bg=tema.COR_LATERAL, fg="#8fa198", font=tema.fonte(11, "bold"), anchor="w"
                     ).pack(fill="x", padx=20, pady=(22, 6))
            for pagina, rotulo in itens:
                self.itens[pagina] = self._linha(rotulo, lambda p=pagina: app.abrir(p))

        self._linha("Mais opções…", self._abrir_menu, lado="bottom")
        self.lbl_mais = self.winfo_children()[-1]
        caixa = tk.Frame(self, bg=tema.COR_LATERAL)
        caixa.pack(side="bottom", fill="x", pady=(0, 10))
        self.lbl_conexao = tk.Label(caixa, text="Bastão desconectado", bg=tema.COR_LATERAL, fg="white", anchor="w",
                                    justify="left", wraplength=170, font=tema.fonte(12))
        self.lbl_conexao.pack(fill="x", padx=20)
        self.lbl_conectar = tk.Label(caixa, text="Procurar bastão", bg=tema.COR_LATERAL_ATIVA, fg="white",
                                     cursor="hand2", font=tema.fonte(13), pady=7)
        self.lbl_conectar.bind("<Button-1>", lambda e: app.procurar_bastao())
        self.conexao("desconectado", "Bastão desconectado")

    def _linha(self, rotulo, acao, lado="top"):
        b = tk.Label(self, text=rotulo, bg=tema.COR_LATERAL, fg=tema.COR_LATERAL_TEXTO, font=tema.fonte(15),
                     anchor="w", padx=20, pady=8, cursor="hand2")
        b.pack(side=lado, fill="x", pady=(0, 10) if lado == "bottom" else 0)
        b.bind("<Button-1>", lambda e: acao())
        b.bind("<Enter>", lambda e: b.config(fg="white"))
        b.bind("<Leave>", lambda e: self._cor_do_texto(b))
        return b

    def _cor_do_texto(self, b):
        b.config(fg="white" if b.cget("bg") == tema.COR_LATERAL_ATIVA else tema.COR_LATERAL_TEXTO)

    def marcar(self, pagina):
        pagina = MARCAR_COMO.get(pagina, pagina)
        for chave, b in self.itens.items():
            escolhida = chave == pagina
            b.config(bg=tema.COR_LATERAL_ATIVA if escolhida else tema.COR_LATERAL,
                     font=tema.fonte(15, "bold" if escolhida else "normal"))
            self._cor_do_texto(b)

    def conexao(self, estado, mensagem):
        """Conectado: só uma linha. Sem conexão: aparece também o botão de procurar."""
        cor = {"conectado": "#7fd99a", "erro": "#ffab9f"}.get(estado, "#f0cf8a")
        self.lbl_conexao.config(text="●  Bastão conectado" if estado == "conectado" else mensagem, fg=cor)
        if estado in ("desconectado", "erro"):
            self.lbl_conectar.pack(fill="x", padx=20, pady=(8, 0))
        else:
            self.lbl_conectar.pack_forget()

    def _abrir_menu(self):
        b = self.lbl_mais
        menu = self.app.menu_opcoes
        menu.update_idletasks()
        try:
            menu.tk_popup(b.winfo_rootx() + 12, b.winfo_rooty() - menu.winfo_reqheight() + 4)
        finally:
            menu.grab_release()
