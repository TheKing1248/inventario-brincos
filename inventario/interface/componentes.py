"""Peças de tela usadas em mais de uma página: cabeçalho, faixa de resultado, segmentos, cores do brinco."""

import tkinter as tk
from tkinter import ttk

from inventario import identificacao as ID
from inventario.interface import tema

# cor de fundo e cor do texto de cada cor de brinco
CORES_TELA = {
    "Amarelo": ("#f4c20d", "black"), "Azul": ("#1a5fb4", "white"), "Vermelho": ("#c5221f", "white"),
    "Verde": ("#1e8e3e", "white"), "Laranja": ("#e8710a", "black"), "Branco": ("#ffffff", "black"),
    "Preto": ("#202124", "white"), "Rosa": ("#f28cb1", "black"), "Roxo": ("#6a1b9a", "white"),
}


def em_maiusculas(var):
    """Faz o campo mostrar em maiúsculas o que for digitado (r08 aparece R08, como é gravado)."""
    def ajustar(*_):
        texto = var.get()
        if texto != texto.upper():
            var.set(texto.upper())
    var.trace_add("write", ajustar)


def ligar_enter(widget, acao):
    """Enter comum e Enter do teclado numérico."""
    for tecla in ("<Return>", "<KP_Enter>"):
        widget.bind(tecla, acao)


def ligar_desfazer(widget, acao):
    for tecla in ("<Command-z>", "<Control-z>"):
        widget.bind(tecla, lambda e: (acao(), "break")[1])


class Cabecalho(ttk.Frame):
    """Alto da página: o nome da tarefa, uma frase e, à direita, os botões da tarefa."""

    def __init__(self, pai, titulo, frase=""):
        super().__init__(pai)
        self.pack(fill="x", pady=(0, 14))
        self.acoes = Acoes(self)
        self.acoes.pack(side="right", anchor="n")
        self.lbl_titulo = ttk.Label(self, text=titulo, style="Titulo.TLabel")
        self.lbl_titulo.pack(anchor="w")
        self.lbl_frase = ttk.Label(self, text=frase, style="Discreto.TLabel")
        self.lbl_frase.pack(anchor="w", pady=(2, 0))

    def mudar(self, titulo, frase):
        self.lbl_titulo.config(text=titulo)
        self.lbl_frase.config(text=frase)


class Acoes(ttk.Frame):
    """Fila de botões em que só aparecem os que servem agora (em vez de botões desligados)."""

    def __init__(self, pai):
        super().__init__(pai)
        self._botoes = []
        self._visiveis = None

    def botao(self, texto, comando, estilo="TButton", visivel=True):
        b = ttk.Button(self, text=texto, command=comando, style=estilo, takefocus=0)
        self._botoes.append(b)
        self.mostrar(b, visivel)
        return b

    def juntar(self, widget):
        """Põe na fila um widget que já foi criado com esta fila como pai."""
        self._botoes.append(widget)
        self.mostrar(widget, True)
        return widget

    def mostrar(self, widget, visivel):
        if getattr(widget, "_visivel", None) == bool(visivel):
            return
        widget._visivel = bool(visivel)
        for b in self._botoes:
            b.pack_forget()
        for b in self._botoes:
            if b._visivel:
                b.pack(side="left", padx=(8, 0))


class Segmentos(ttk.Frame):
    """Escolha de uma entre poucas opções, todas à vista. opcoes = [(valor, rótulo), ...]"""

    def __init__(self, pai, opcoes, valor=None, ao_mudar=None):
        super().__init__(pai)
        self.var = tk.StringVar(value=opcoes[0][0] if valor is None else valor)
        self.botoes = {}
        for chave, rotulo in opcoes:
            b = ttk.Radiobutton(self, text=rotulo, value=chave, variable=self.var, style="Segmento.Toolbutton",
                                takefocus=0, command=lambda: ao_mudar and ao_mudar())
            b.pack(side="left")
            self.botoes[chave] = b

    def get(self):
        return self.var.get()

    def set(self, valor):
        self.var.set(valor)

    def rotulo(self, chave, texto=None):
        if texto is not None:
            self.botoes[chave].config(text=texto)
        return self.botoes[chave].cget("text")


class SeletorDeCor(ttk.Frame):
    """As cores de brinco em quadradinhos; a escolhida tem contorno e o nome escrito ao lado."""

    def __init__(self, pai, cor, ao_mudar=None):
        super().__init__(pai)
        self.ao_mudar = ao_mudar
        self.cor = cor if cor in ID.CORES_BRINCO else ID.CORES_BRINCO[0]
        self.amostras = {}
        for nome in ID.CORES_BRINCO:
            borda = tk.Frame(self, bg=tema.FUNDO, padx=3, pady=3, cursor="hand2")
            borda.pack(side="left", padx=1)
            miolo = tk.Frame(borda, bg=CORES_TELA[nome][0], width=24, height=24, highlightthickness=1,
                             highlightbackground="#8a9099" if nome == "Branco" else CORES_TELA[nome][0])
            miolo.pack()
            for w in (borda, miolo):
                w.bind("<Button-1>", lambda e, c=nome: self.definir(c))
            self.amostras[nome] = borda
        self.lbl = ttk.Label(self, style="Secao.TLabel", width=9)
        self.lbl.pack(side="left", padx=(8, 0))
        self._pintar()

    def _pintar(self):
        for nome, borda in self.amostras.items():
            borda.config(bg=tema.TEXTO if nome == self.cor else tema.FUNDO)
        self.lbl.config(text=self.cor)

    def definir(self, cor):
        self.cor = cor
        self._pintar()
        if self.ao_mudar:
            self.ao_mudar()

    def passo(self, n):
        """Cor seguinte (1) ou anterior (-1), dando a volta na lista."""
        cores = ID.CORES_BRINCO
        self.definir(cores[(cores.index(self.cor) + n) % len(cores)])
        return "break"                  # a seta não mexe no cursor do campo

    def ligar_setas(self, campo):
        for tecla, n in (("<Down>", 1), ("<Right>", 1), ("<Up>", -1), ("<Left>", -1)):
            campo.bind(tecla, lambda e, n=n: self.passo(n))


class Resultado(tk.Label):
    """Faixa de uma linha com a resposta da última ação, na cor do resultado."""

    def __init__(self, pai):
        super().__init__(pai, anchor="w", justify="left", padx=16, pady=14, font=tema.fonte(17, "bold"))
        self.bind("<Configure>", lambda e: self.config(wraplength=max(200, e.width - 40)))

    def mostrar(self, cor, texto):
        neutra = cor == tema.COR_NEUTRA
        self.config(text=texto, bg=tema.COR_ESPERA if neutra else cor, fg=tema.TEXTO if neutra else "white")


class PainelLeitura(tk.Frame):
    """Faixa grande do Estoque: à esquerda o último brinco e o que aconteceu; à direita, o contador."""
    cor_ok = tema.COR_OK

    def __init__(self, pai):
        super().__init__(pai, padx=20, pady=14)
        direita = tk.Frame(self)
        direita.pack(side="right", padx=(16, 0))
        self.lbl_contador = tk.Label(direita, text="0", font=tema.fonte(38, "bold"), anchor="e")
        self.lbl_contador.pack(anchor="e")
        self.lbl_contador_txt = tk.Label(direita, font=tema.fonte(13), anchor="e", justify="right")
        self.lbl_contador_txt.pack(anchor="e")
        self.lbl_tag = tk.Label(self, font=tema.fonte(28, "bold"), anchor="w")
        self.lbl_tag.pack(anchor="w", pady=(6, 2))
        self.lbl_info = tk.Label(self, font=tema.fonte(16), anchor="w", justify="left")
        self.lbl_info.pack(anchor="w")
        self.bind("<Configure>", lambda e: self.lbl_info.config(wraplength=max(200, e.width - 240)))
        self._partes = [self, direita, self.lbl_tag, self.lbl_info, self.lbl_contador, self.lbl_contador_txt]
        self.aguardando("")

    def mostrar(self, cor, titulo, info):
        neutra = cor == tema.COR_NEUTRA
        fundo, texto = (tema.COR_ESPERA, tema.TEXTO) if neutra else (cor, "white")
        for w in self._partes:
            w.config(bg=fundo)
            if isinstance(w, tk.Label):
                w.config(fg=texto)
        self.lbl_tag.config(text=titulo)
        self.lbl_info.config(text=info)

    def aguardando(self, info, titulo="Pode ler o primeiro brinco"):
        self.mostrar(tema.COR_NEUTRA, titulo, info)

    def contador(self, n, palavra):
        self.lbl_contador.config(text=str(n))
        self.lbl_contador_txt.config(text=palavra)
