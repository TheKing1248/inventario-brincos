"""Janela principal: monta a tela e coordena bastão, modos, sessões, abas e diálogos.

A lógica de negócio fica em inventario/estoque.py e o acesso a dados em inventario/armazenamento/.
Aqui só se decide o que mostrar e quando chamar cada parte.
"""

import logging
import os
import queue
import signal
import time
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, simpledialog, ttk

from inventario import caminhos, estoque, identificacao, recuperacao, registro
from inventario.bastao.conexao_ble import LeitorBLE
from inventario.interface import tema
from inventario.interface.abas.cadastro import AbaCadastro
from inventario.interface.abas.conferencia import AbaConferencia
from inventario.interface.abas.historico import AbaHistorico
from inventario.interface.abas.leituras import AbaLeituras
from inventario.interface.abas.monitor import AbaMonitor
from inventario.interface.dialogos import (banco_dados, cadastro_rapido, debug, editar_brinco, escolher_bastao,
                                          lidos_fora, relatorios)
from inventario.interface.inicio import TelaInicial, preparar_sem_tela
from inventario.interface.painel import PainelLeitura
from inventario.interface.rebanho.modulo import ModuloRebanho
from inventario.interface.util import tocar_som

log = logging.getLogger("inventario.app")

INTERVALO_FILA_MS = 100
# os módulos do programa, na ordem da barra do topo: (chave, rótulo)
MODULOS = (("estoque", "🏷  Estoque de brincos"), ("rebanho", "🐄  Rebanho"))
IGNORAR_REPETICAO_S = 1.5   # o bastão às vezes repete a mesma leitura em sequência


class App:
    def __init__(self, root, preparacao=None, iniciar_bastao=True):
        """preparacao vem da tela inicial (configuração, banco aberto e verificado, escolhas do usuário)."""
        self.root = root
        prep = preparacao or preparar_sem_tela()
        self.config = prep.config
        self.db = prep.db
        root.report_callback_exception = self._erro_interface
        self.inicio_uso = datetime.now()
        self.sessoes_do_uso = []          # sessões abertas ou feitas neste uso (para o relatório geral)
        self.fila = queue.Queue()
        self.ble = LeitorBLE(self.fila) if iniciar_bastao else None
        self.estado_conexao = "desconectado"
        self.sessao_id = None
        self.ultima_tag = None
        self.dialogo_aberto = False
        self._janela_digitar = None
        self.modulo = "estoque"
        self.ultimo_registro = None
        self.ultima_verificacao = ""
        self._ultimo_evento = ("", 0.0)
        self._win_debug = None
        self._saindo = False

        root.title("Inventário de Brincos")
        root.geometry("1100x780")
        root.minsize(1040, 640)
        tema.aplicar_estilos()
        self._montar()

        aberta = self.db.sessao_aberta()
        retomada = prep.interrupcao and prep.interrupcao["sessao"] is not None
        if retomada:
            self.mostrar_modulo("estoque", guardar=False)    # a sessão interrompida é do estoque
            self._recuperar(prep)
        elif aberta and prep.continuar_sessao:
            self.sessao_id = aberta["id"]
            self.sessoes_do_uso.append(aberta["id"])
            self.var_modo.set(aberta["modo"] or "conferencia")
        elif aberta:
            self.db.fechar_sessao(aberta["id"])
            log.info("Sessão %s encerrada na tela inicial", aberta["id"])
        self._mostrar_opcoes_modo()
        self.atualizar_tudo()
        self._resultado_inicial(prep)
        if retomada and prep.acao_interrupcao == "retomar":
            r = prep.interrupcao
            self.painel.aguardando(f"Sessão retomada: {r['brincos_lidos']} brinco(s) já lidos e salvos. "
                                   "Continue lendo de onde parou.")
        elif retomada:
            root.after(300, self.finalizar_sessao)
        self._registrar_estado()

        root.protocol("WM_DELETE_WINDOW", self.sair)
        if root.tk.call("tk", "windowingsystem") == "aqua":
            # No macOS, Cmd+Q e "Encerrar" do Dock chamam ::tk::mac::Quit, que por padrão mata o
            # programa na hora, sem selo, backup nem marca de fechamento normal. Passa a fechar direito.
            root.createcommand("::tk::mac::Quit", self.sair)
        self._id_fila = root.after(INTERVALO_FILA_MS, self._processar_fila)
        root.after(200, lambda: self.ativar_janela(root))
        if self.config.get("debug"):
            root.after(300, self.abrir_debug)
        if self.ble and self.config.get("conectar_auto", True):
            if self.config.get("endereco"):
                self.conectar_bastao(self.config["endereco"], self.config.get("nome", ""))
            else:
                root.after(500, self.procurar_bastao)

    # ======================= montagem da tela =======================
    def _montar(self):
        """A tela, de cima para baixo: os módulos · bastão e menus (comuns aos módulos) · o módulo
        escolhido. O módulo Estoque tem: modo · sessão · resumo da última leitura · digitação · abas.
        Todas as faixas usam a mesma margem lateral (tema.ESPACO)."""
        m = tema.ESPACO
        self._montar_modulos(self.root)
        self._montar_barra_superior(self.root)
        ttk.Separator(self.root).pack(fill="x")
        self.area_rebanho = ModuloRebanho(self.root, self)
        self.area_estoque = ttk.Frame(self.root)
        r = self.area_estoque               # daqui para baixo, tudo pertence ao módulo Estoque
        self._montar_modos(r)

        sessao = ttk.Frame(r, padding=(m, 0, m, 6))
        sessao.pack(fill="x")
        self.lbl_sessao = ttk.Label(sessao, font=("Helvetica", 13))
        self.lbl_sessao.pack(side="left")
        ttk.Button(sessao, text="Finalizar sessão", command=self.finalizar_sessao).pack(side="right")
        ttk.Button(sessao, text="Nova sessão", command=self.nova_sessao).pack(side="right", padx=6)
        self.bt_retomar = ttk.Button(sessao, text="↩ Retomar última sessão", command=self.retomar_ultima_sessao)
        self.bt_retomar.pack(side="right")

        self.painel = PainelLeitura(r)
        self.painel.pack(fill="x", padx=m)

        acoes = ttk.Frame(r, padding=(m, 8, m, 0))
        acoes.pack(fill="x")
        self.bt_digitar = ttk.Button(acoes, text="⌨️  Digitar brincos (F3)", command=self.digitar_brincos)
        self.bt_digitar.pack(side="left")
        ttk.Label(acoes, text="digitar ou ler com o bastão: tudo aparece nessa janela, que abre sozinha na leitura",
                  style="Discreto.TLabel").pack(side="left", padx=10)
        self.root.bind("<F3>", lambda e: self.modulo == "estoque" and self.digitar_brincos())
        ttk.Button(acoes, text="Cadastrar / editar o último brinco (F2)",
                   command=self._editar_ultima).pack(side="right")
        self.root.bind("<F2>", lambda e: self.modulo == "estoque" and self._editar_ultima())

        self.abas = ttk.Notebook(r)
        self.abas.pack(fill="both", expand=True, padx=m, pady=(8, m))
        self.aba_leituras = AbaLeituras(self.abas, self)
        self.aba_cadastro = AbaCadastro(self.abas, self)
        self.aba_conferencia = AbaConferencia(self.abas, self)
        self.aba_historico = AbaHistorico(self.abas, self)
        self.aba_monitor = AbaMonitor(self.abas, self)
        for aba in self._abas():
            self.abas.add(aba, text=aba.titulo)
        self.mostrar_modulo(self.config.get("modulo", "estoque"), guardar=False)

    def _montar_modulos(self, r):
        """A barra de módulos, no alto da janela: um botão grande para cada módulo."""
        barra = tk.Frame(r, bg=tema.COR_BARRA_MODULOS)
        barra.pack(fill="x")
        self.botoes_modulo = {}
        for i, (chave, rotulo) in enumerate(MODULOS, start=1):
            b = tk.Label(barra, text=rotulo, font=("Helvetica", 15, "bold"), padx=22, pady=9, cursor="hand2")
            b.pack(side="left")
            b.bind("<Button-1>", lambda e, c=chave: self.mostrar_modulo(c))
            self.botoes_modulo[chave] = b
            for tecla in (f"<Command-Key-{i}>", f"<Control-Key-{i}>"):
                r.bind(tecla, lambda e, c=chave: self.mostrar_modulo(c))
        tk.Label(barra, text="Cmd+1 e Cmd+2 trocam de módulo", bg=tema.COR_BARRA_MODULOS, fg="#c9d1dc",
                 font=("Helvetica", 11)).pack(side="right", padx=tema.ESPACO)

    def mostrar_modulo(self, nome, guardar=True):
        """Troca o módulo que ocupa a janela. As leituras do bastão passam a ir para ele."""
        if nome not in dict(MODULOS):
            nome = "estoque"
        if self._janela_digitar and self._janela_digitar.aberta:
            self._janela_digitar.fechar()           # a janela de digitar brincos é do módulo Estoque
        if self.dialogo_aberto:
            self.root.bell()                        # há uma ficha ou outra janela aberta: feche-a antes
            return
        self.modulo = nome
        for chave, botao in self.botoes_modulo.items():
            escolhido = chave == nome
            botao.config(bg=tema.COR_MODULO_ATIVO if escolhido else tema.COR_BARRA_MODULOS,
                         fg="white" if escolhido else "#c9d1dc")
        areas = {"estoque": self.area_estoque, "rebanho": self.area_rebanho}
        for chave, area in areas.items():
            if chave != nome:
                area.pack_forget()
        areas[nome].pack(fill="both", expand=True)
        if nome == "rebanho":
            self.area_rebanho.atualizar()
            self.area_rebanho.focar()
        elif hasattr(self, "var_modo"):
            self.atualizar_tudo()
            self.focar_entrada()
        if guardar:
            self.config["modulo"] = nome
            self.config.salvar()
            log.info("Módulo na tela: %s", nome)

    def _montar_barra_superior(self, r):
        """Esquerda: o bastão (estado e os dois botões dele). Direita: relatórios, banco e opções."""
        topo = ttk.Frame(r, padding=(tema.ESPACO, 8))
        topo.pack(fill="x")
        self.lbl_conexao = tk.Label(topo, text="○ Bastão desconectado", fg=tema.COR_NEUTRA,
                                    font=("Helvetica", 14, "bold"))
        self.lbl_conexao.pack(side="left")
        ttk.Button(topo, text="Procurar bastão", command=self.procurar_bastao).pack(side="left", padx=(14, 6))
        ttk.Button(topo, text="Desconectar", command=self.desconectar_bastao).pack(side="left")

        self.var_som = tk.BooleanVar(value=self.config.get("som", True))
        self.var_debug = tk.BooleanVar(value=self.config.get("debug", False))
        bt_opcoes = ttk.Menubutton(topo, text="⚙️ Opções")
        menu = tk.Menu(bt_opcoes, tearoff=False)
        menu.add_checkbutton(label="Som a cada leitura", variable=self.var_som, command=self.salvar_config)
        menu.add_separator()
        menu.add_checkbutton(label="Modo debug (mostrar tudo o que o programa faz)", variable=self.var_debug,
                             command=self._alternar_debug)
        bt_opcoes["menu"] = menu
        self.menu_opcoes = menu
        bt_opcoes.pack(side="right")
        ttk.Button(topo, text="📁 Banco de dados", command=lambda: banco_dados.abrir(self)).pack(side="right", padx=6)
        ttk.Button(topo, text="📄 Relatórios", command=lambda: relatorios.abrir(self)).pack(side="right")

    def _montar_modos(self, r):
        """Uma linha só: os três modos à esquerda e, ao lado, a opção do modo escolhido."""
        linha = ttk.Frame(r, padding=(tema.ESPACO, 8, tema.ESPACO, 6))
        linha.pack(fill="x")
        self.var_modo = tk.StringVar(value=self.config.get("modo", "conferencia"))
        ttk.Label(linha, text="Modo:", font=("Helvetica", 13)).pack(side="left", padx=(0, 8))
        for modo in estoque.MODOS:
            ttk.Radiobutton(linha, text=tema.MODOS[modo][0], value=modo, variable=self.var_modo,
                            style="Modo.TRadiobutton", command=self.trocar_modo).pack(side="left", padx=(0, 16))
        ttk.Separator(linha, orient="vertical").pack(side="left", fill="y", padx=(4, 14), pady=4)
        opcoes = ttk.Frame(linha)
        opcoes.pack(side="left", fill="x", expand=True)
        lotes, locais = self.db.lotes_e_locais()

        self.op_entrada = ttk.Frame(opcoes)
        ttk.Label(self.op_entrada, text="Adiciona ao estoque. Brincos novos entram no lote:").pack(side="left")
        self.cb_ent_lote = ttk.Combobox(self.op_entrada, width=12, values=lotes)
        self.cb_ent_lote.set(self.config.get("entrada_lote", ""))
        self.cb_ent_lote.pack(side="left", padx=4)
        ttk.Label(self.op_entrada, text="local:").pack(side="left")
        self.cb_ent_local = ttk.Combobox(self.op_entrada, width=12, values=locais)
        self.cb_ent_local.set(self.config.get("entrada_local", ""))
        self.cb_ent_local.pack(side="left", padx=4)
        ttk.Label(self.op_entrada, text="(opcional)", style="Discreto.TLabel").pack(side="left")

        self.op_saida = ttk.Frame(opcoes)
        ttk.Label(self.op_saida, text="Remove do estoque. Motivo da saída:").pack(side="left")
        self.cb_motivo = ttk.Combobox(self.op_saida, width=12, values=estoque.MOTIVOS_SAIDA, state="readonly")
        self.cb_motivo.set(self.config.get("motivo_saida", "removido"))
        self.cb_motivo.pack(side="left", padx=4)

        self.op_conf = ttk.Frame(opcoes)
        ttk.Label(self.op_conf, text="Não muda o estoque. Leia tudo; ao finalizar, veja o que falta.").pack(side="left")
        for cb in (self.cb_ent_lote, self.cb_ent_local, self.cb_motivo):
            cb.bind("<<ComboboxSelected>>", lambda e: self.salvar_config())
            cb.bind("<FocusOut>", lambda e: self.salvar_config())

    def _abas(self):
        return (self.aba_leituras, self.aba_cadastro, self.aba_conferencia, self.aba_historico, self.aba_monitor)

    # ======================= utilidades usadas por abas e diálogos =======================
    def atualizar_tudo(self):
        self._atualizar_rotulo_sessao()
        for aba in self._abas():
            aba.atualizar()
        lotes, locais = self.db.lotes_e_locais()
        self.cb_ent_lote["values"] = lotes
        self.cb_ent_local["values"] = locais
        if self.modulo == "rebanho":
            self.area_rebanho.atualizar()

    def editar_brinco(self, tag, pai=None, ao_salvar=None):
        editar_brinco.abrir(self, tag, pai=pai, ao_salvar=ao_salvar)

    def cadastro_rapido(self, pai=None):
        """Janela para cadastrar vários brincos em sequência, só com o teclado (sem contar como leitura)."""
        return cadastro_rapido.abrir(self, pai=pai)

    def editar_selecionado(self, tv):
        """As tabelas usam a chave do brinco como identificador da linha."""
        sel = tv.selection()
        if sel:
            self.editar_brinco(sel[0])

    def _editar_ultima(self):
        if self.ultima_tag:
            self.editar_brinco(self.ultima_tag)

    def focar_entrada(self):
        """Devolve o foco à janela principal depois de fechar um diálogo (F2 e F3 voltam a valer)."""
        self.root.focus_set()

    @staticmethod
    def ativar_janela(win):
        """Dá foco à janela para o primeiro clique já valer.

        Não usa lift()/raise nem -topmost: no Tk 8.6.12 com macOS recente, trazer a janela para a
        frente pode derrubar o programa (falha de segmentação em Tk_RaiseObjCmd, vista em 11/12/2026).
        As janelas de diálogo já aparecem na frente por serem transient da principal."""
        def focar():
            try:
                if win.winfo_exists():
                    win.focus_force()
            except tk.TclError:
                pass
        win.after_idle(focar)

    # ======================= recuperação após travamento =======================
    def _recuperar(self, prep):
        """Põe de volta a sessão interrompida, com o mesmo modo e as mesmas opções."""
        r = prep.interrupcao
        sid = r["sessao"]["id"]
        self.sessao_id = sid
        self.sessoes_do_uso.append(sid)
        self.var_modo.set(r["sessao"]["modo"] or "conferencia")
        if r.get("lote") is not None:
            self.cb_ent_lote.set(r["lote"])
        if r.get("local") is not None:
            self.cb_ent_local.set(r["local"])
        if r.get("motivo_saida") in estoque.MOTIVOS_SAIDA:
            self.cb_motivo.set(r["motivo_saida"])
        if prep.acao_interrupcao == "retomar":
            self.db.registrar_interrupcao(sid)
        if r["ultima_leitura"] is not None:
            self.ultima_tag = r["ultima_leitura"]["tag"]
        log.warning("Sessão %s recuperada após fechamento inesperado (%s)", sid, prep.acao_interrupcao)
        self.salvar_config()

    def _registrar_estado(self):
        """Guarda o contexto atual para retomar caso o programa caia (ver inventario/recuperacao.py)."""
        recuperacao.registrar({
            "sessao_id": self.sessao_id, "modo": self.var_modo.get(),
            "lote": self.cb_ent_lote.get().strip(), "local": self.cb_ent_local.get().strip(),
            "motivo_saida": self.cb_motivo.get(), "ultima_tag": self.ultima_tag})

    def salvar_config(self):
        c = self.config
        c["som"] = self.var_som.get()
        c["modo"] = self.var_modo.get()
        c["entrada_lote"] = self.cb_ent_lote.get().strip()
        c["entrada_local"] = self.cb_ent_local.get().strip()
        c["motivo_saida"] = self.cb_motivo.get()
        c.salvar()
        if hasattr(self, "painel"):          # durante a montagem ainda não há estado a guardar
            self._registrar_estado()

    # ======================= bastão =======================
    def procurar_bastao(self):
        if self.ble:
            self.ble.desconectar()
            self.ble.procurar(8)

    def conectar_bastao(self, endereco, nome):
        self.config["endereco"], self.config["nome"] = endereco, nome
        self.config.salvar()
        if self.ble:
            self.ble.conectar(endereco)

    def desconectar_bastao(self):
        if self.ble:
            self.ble.desconectar()
        self.config.pop("endereco", None)
        self.config.salvar()

    def _dispositivos_encontrados(self, lista):
        bastoes = [d for d in lista if d[3]]
        if len(bastoes) == 1:
            self.conectar_bastao(*bastoes[0][:2])
        elif lista:
            escolher_bastao.abrir(self, lista)
        else:
            self._status("erro", "Nenhum aparelho Bluetooth encontrado. Ligue o bastão e tente de novo.")

    def _status(self, estado, msg):
        self.estado_conexao = f"{estado}: {msg}"
        cores = {"conectado": tema.COR_OK, "erro": tema.COR_ERRO, "desconectado": tema.COR_NEUTRA}
        prefixo = "● " if estado == "conectado" else "○ "
        self.lbl_conexao.config(text=prefixo + msg, fg=cores.get(estado, tema.COR_REPETIDO))
        self.aba_monitor.escrever(f"[{estado}] {msg}")

    def _processar_fila(self):
        """Eventos que a thread do Bluetooth deixou na fila (a interface só é mexida aqui).

        Um erro num evento é registrado e mostrado, mas nunca interrompe o laço: a leitura do
        bastão tem de continuar funcionando."""
        try:
            while True:
                try:
                    ev = self.fila.get_nowait()
                except queue.Empty:
                    break
                try:
                    self._tratar_evento(ev)
                except Exception as e:
                    log.exception("Erro ao tratar o evento %r", ev)
                    self.painel.mostrar(tema.COR_ERRO, "Erro ao gravar a leitura",
                                        f"{e}. Leia o brinco de novo; detalhes no modo debug.")
                    self._som("erro")
        finally:
            self._id_fila = self.root.after(INTERVALO_FILA_MS, self._processar_fila)

    def _tratar_evento(self, ev):
        if ev[0] != "bruto":
            log.debug("Evento da fila do Bluetooth: %r", ev)
        if ev[0] == "status":
            self._status(ev[1], ev[2])
        elif ev[0] == "dispositivos":
            self._status("procurando", f"{len(ev[1])} aparelho(s) encontrado(s)")
            self._dispositivos_encontrados(ev[1])
        elif ev[0] == "bruto":
            self.aba_monitor.escrever(f"recebido: {ev[1]}")
        elif ev[0] == "tag":
            self.leitura_do_bastao(ev[1], ev[2], ev[3])

    def cancelar_tarefas(self):
        """Para as tarefas periódicas da janela (usado ao fechar)."""
        try:
            self.root.after_cancel(self._id_fila)
        except (tk.TclError, AttributeError):
            pass

    # ======================= leituras =======================
    def digitar_brincos(self):
        """Janela para digitar brincos em sequência; cada Enter vale como uma leitura no modo atual."""
        self._janela_digitar = cadastro_rapido.abrir(self, sessao=True) or self._janela_digitar
        return self._janela_digitar

    def leitura_do_bastao(self, tag, tipo, bruto):
        """Brinco lido pelo bastão: registra e mostra na janela "Digitar brincos", abrindo-a se preciso.

        Se outra janela estiver aberta (a ficha de um brinco, por exemplo), a leitura é registrada do
        mesmo jeito e aparece só na faixa de resumo da tela principal.

        Com o módulo Rebanho na tela, a leitura vai para ele e não mexe no estoque."""
        if self.modulo == "rebanho":
            return self.area_rebanho.leitura_do_bastao(tag)
        janela = self._janela_digitar if self._janela_digitar and self._janela_digitar.aberta else None
        if janela is None and not self.dialogo_aberto:
            janela = self.digitar_brincos()
        mostrado = self.registrar_tag(tag, tipo, bruto)
        if mostrado and janela is not None and janela.sessao:
            janela.mostrar_leitura(tag, *mostrado)
        return mostrado

    def registrar_digitado(self, tag, texto):
        """Leitura digitada. Devolve (cor, texto do resultado), como aparece no painel.

        Diferente do bastão, que repete a mesma leitura várias vezes por segundo, quem digita o mesmo
        número duas vezes quer ver a resposta: por isso a trava de repetição não vale aqui."""
        self._ultimo_evento = ("", 0.0)
        return self.registrar_tag(tag, "", f"manual: {texto}")

    def registrar_tag(self, tag, tipo, bruto):
        agora = time.monotonic()
        if self._ultimo_evento[0] == tag and agora - self._ultimo_evento[1] < IGNORAR_REPETICAO_S:
            log.debug("Brinco %s ignorado: repetição em menos de %.1f s", tag, IGNORAR_REPETICAO_S)
            return None
        self._ultimo_evento = (tag, agora)

        modo = self._garantir_sessao()
        anterior = self.db.brinco(tag)          # para poder desfazer esta leitura (janela "Digitar brincos")
        resultado, brinco = estoque.processar_leitura(
            self.db, self.sessao_id, tag, modo, tipo, bruto, motivo_saida=self.cb_motivo.get(),
            lote=self.cb_ent_lote.get().strip(), local=self.cb_ent_local.get().strip())
        self.ultima_tag = tag
        self.ultimo_registro = {"tag": tag, "leitura_id": self.db.ultima_leitura_id(self.sessao_id, tag),
                                "anterior": dict(anterior) if anterior is not None else None}
        self._registrar_estado()
        mostrado = self._mostrar_resultado(tag, modo, resultado, brinco)
        self.atualizar_tudo()
        return mostrado

    def _garantir_sessao(self):
        """Abre uma sessão se não houver nenhuma. Devolve o modo atual."""
        modo = self.var_modo.get()
        if self.sessao_id is None:
            self.sessao_id = self.db.nova_sessao(f"{tema.MODOS[modo][1]} {datetime.now():%d/%m/%Y %H:%M}",
                                                 modo=modo)
            self.sessoes_do_uso.append(self.sessao_id)
            log.info("Sessão %s criada automaticamente (%s)", self.sessao_id, modo)
        return modo

    def registrar_lote(self, tags, origem="lote"):
        """Várias leituras de uma vez (inserção em lote), todas numa transação: ou entram todas, ou nenhuma.

        Cada brinco passa pelo mesmo processo de uma leitura, no modo atual. A tela é atualizada uma
        vez só, no fim. Devolve uma lista de dicts: tag, cor, titulo, leitura_id, anterior."""
        if not tags:
            return []
        modo = self._garantir_sessao()
        feitos = []
        with self.db.transacao():
            for tag in tags:
                anterior = self.db.brinco(tag)
                resultado, brinco = estoque.processar_leitura(
                    self.db, self.sessao_id, tag, modo, "", f"{origem}: {tag}", motivo_saida=self.cb_motivo.get(),
                    lote=self.cb_ent_lote.get().strip(), local=self.cb_ent_local.get().strip())
                cor, _som, titulo = self._texto_resultado(modo, resultado, brinco)
                feitos.append({"tag": tag, "cor": cor, "titulo": titulo, "resultado": resultado,
                               "leitura_id": self.db.ultima_leitura_id(self.sessao_id, tag),
                               "anterior": dict(anterior) if anterior is not None else None})
        self.ultima_tag = tags[-1]
        self._ultimo_evento = ("", 0.0)
        self._registrar_estado()
        log.info("Lote de %d brinco(s) registrado na sessão %s (%s)", len(tags), self.sessao_id, modo)
        self.painel.mostrar(tema.COR_OK, f"Lote de {len(tags)}",
                            f"{identificacao.formatar(tags[0])} a {identificacao.formatar(tags[-1])}")
        self._som("ok")
        self.atualizar_tudo()
        return feitos

    def desfazer_leituras(self, tag, ids, anterior):
        """Apaga leituras feitas agora há pouco e devolve o brinco ao estado de antes delas."""
        self.db.desfazer_leituras(ids, tag, anterior)
        log.info("Leitura(s) %s do brinco %s apagada(s); brinco %s", ids, tag,
                 "removido do cadastro" if anterior is None else f"de volta a {anterior.get('status')!r}")
        self._ultimo_evento = ("", 0.0)
        if self.ultima_tag == tag and anterior is None:
            self.ultima_tag = None
        self._registrar_estado()
        self.painel.mostrar(tema.COR_REPETIDO, identificacao.formatar(tag), "Leitura apagada.")
        self.atualizar_tudo()

    @staticmethod
    def _texto_resultado(modo, resultado, brinco):
        """(cor, som, texto) do resultado de uma leitura."""
        cor, som, titulo, _ = tema.RESULTADOS[resultado]
        if resultado == estoque.NAO_CADASTRADO and modo == "saida":
            cor, som, titulo = tema.COR_ERRO, "erro", "NÃO ESTÁ NO CADASTRO  –  nada foi removido"
        if resultado == estoque.INATIVO:
            titulo = f"Consta como {brinco['status'].upper()}, fora do estoque"
        return cor, som, titulo

    def _mostrar_resultado(self, tag, modo, resultado, brinco):
        cor, som, titulo = self._texto_resultado(modo, resultado, brinco)
        if brinco is not None:
            partes = [f"Nº {brinco['numero_visual']}" if brinco["numero_visual"] else "",
                      brinco["descricao"], f"Lote {brinco['lote']}" if brinco["lote"] else "", brinco["local"]]
            detalhe = "  –  ".join(p for p in partes if p)
        else:
            detalhe = "aperte F2 para cadastrar"
        self.painel.mostrar(cor, identificacao.formatar(tag), f"{titulo}  ·  {detalhe}" if detalhe else titulo)
        self._som(som)
        return cor, titulo

    def som(self, tipo):
        self._som(tipo)

    def _som(self, tipo):
        if self.var_som.get():
            tocar_som(self.root, tipo)

    # ======================= modos e sessões =======================
    def _mostrar_opcoes_modo(self):
        for f in (self.op_entrada, self.op_saida, self.op_conf):
            f.pack_forget()
        {"entrada": self.op_entrada, "saida": self.op_saida,
         "conferencia": self.op_conf}[self.var_modo.get()].pack(side="left")

    def trocar_modo(self):
        """Cada modo tem sua própria sessão: trocar de modo encerra a sessão atual."""
        modo = self.var_modo.get()
        log.info("Modo trocado para %s", modo)
        if self.sessao_id and (self.db.sessao(self.sessao_id)["modo"] or "conferencia") != modo:
            self._encerrar_sessao(verificar=True)
        self._mostrar_opcoes_modo()
        self.salvar_config()
        self.painel.aguardando(f"Modo {tema.MODOS[modo][1]}: leia os brincos em sequência.")
        self.atualizar_tudo()
        self.focar_entrada()

    def nova_sessao(self):
        modo = self.var_modo.get()
        nome = simpledialog.askstring("Nova sessão", f"Nome da sessão de {tema.MODOS[modo][1]}:",
                                      parent=self.root, initialvalue=f"{tema.MODOS[modo][1]} {datetime.now():%d/%m/%Y}")
        if not nome:
            return
        local = simpledialog.askstring("Nova sessão", "Local (opcional):", parent=self.root) or ""
        if self.sessao_id:
            self._encerrar_sessao(verificar=True)
        self.sessao_id = self.db.nova_sessao(nome, local, modo)
        self.sessoes_do_uso.append(self.sessao_id)
        log.info("Nova sessão %s: %r (%s)", self.sessao_id, nome, modo)
        self._registrar_estado()
        self.painel.aguardando(f"Sessão “{nome}” iniciada.")
        self.atualizar_tudo()

    def finalizar_sessao(self):
        if not self.sessao_id:
            return
        sid = self.sessao_id
        conferencia = (self.db.sessao(sid)["modo"] or "conferencia") == "conferencia"
        ok = self._encerrar_sessao(verificar=True)
        # a faixa de resumo tem uma linha só: o detalhe entre parênteses fica na janela Banco de dados
        self.painel.aguardando("Sessão finalizada. " + self.ultima_verificacao.split("  (")[0])
        self.atualizar_tudo()
        if conferencia and ok:
            self.abas.select(self.aba_conferencia)
            self.aba_conferencia.conferir(sid)
            lidos_fora.abrir(self, sid)

    def reabrir_sessao(self, sid):
        if self.sessao_id and self.sessao_id != sid:
            self._encerrar_sessao(verificar=True)
        self.db.reabrir_sessao(sid)
        log.info("Sessão %s reaberta", sid)
        self.sessao_id = sid
        if sid not in self.sessoes_do_uso:
            self.sessoes_do_uso.append(sid)
        self.var_modo.set(self.db.sessao(sid)["modo"] or "conferencia")
        self._mostrar_opcoes_modo()
        self.salvar_config()
        self.atualizar_tudo()
        self.abas.select(self.aba_leituras)

    def ultima_sessao(self):
        """A sessão mais recente (encerrada ou não), ou None se ainda não houve nenhuma."""
        sessoes = self.db.listar_sessoes()
        return sessoes[0] if sessoes else None

    def retomar_ultima_sessao(self):
        """Volta para a última sessão e continua nela, com o mesmo modo: as próximas leituras entram nela.

        Serve para a sessão que foi finalizada sem querer ou que ficou para trás num fechamento
        inesperado. Com uma sessão aberta não faz nada (o botão fica desligado)."""
        s = self.ultima_sessao()
        if self.sessao_id or s is None:
            return
        self.reabrir_sessao(s["id"])
        self._registrar_estado()
        self.painel.aguardando(f"Sessão “{s['nome']}” retomada, com {s['animais']} brinco(s) já lidos. "
                               "As próximas leituras entram nela.")
        log.info("Sessão %s retomada pelo botão (%s brinco(s))", s["id"], s["animais"])

    def _encerrar_sessao(self, verificar):
        """Fecha a sessão atual, verifica a integridade do banco (se pedido) e gera o relatório
        da sessão (se a opção estiver ligada). Devolve True se o banco estiver íntegro."""
        sid = self.sessao_id
        log.info("Encerrando sessão %s", sid)
        self.db.fechar_sessao(sid)
        self.sessao_id = None
        self._registrar_estado()
        resultado = self.verificar_integridade() if verificar else None
        if (relatorios.opcao(self, "relatorio_sessao_auto") and self.db.leituras_sessao(sid)
                and self._perguntar_relatorio("Emitir o relatório desta sessão?",
                                              f"Sessão “{self.db.sessao(sid)['nome']}”: "
                                              f"{len(self.db.leituras_sessao(sid))} brinco(s) lido(s).")):
            try:
                relatorios.gerar_sessao(self, sid, self._ultimo_resultado)
            except Exception:
                log.exception("Falha ao gerar o relatório da sessão %s", sid)
        return resultado if resultado is not None else True

    def _perguntar_relatorio(self, pergunta, detalhe):
        """Pergunta se o relatório deve ser emitido (a menos que o usuário tenha desligado a pergunta)."""
        if not relatorios.opcao(self, "confirmar_relatorio"):
            return True
        emitir = messagebox.askyesno("Relatório", f"{pergunta}\n\n{detalhe}", parent=self.root)
        log.info("%s %s", pergunta, "sim" if emitir else "não")
        return emitir

    def _atualizar_rotulo_sessao(self):
        if self.sessao_id:
            s = self.db.sessao(self.sessao_id)
            local = f"  ·  {s['local']}" if s["local"] else ""
            inicio = datetime.strptime(s["inicio"], "%Y-%m-%d %H:%M:%S").strftime("%d/%m/%Y %H:%M")
            self.lbl_sessao.config(text=f"Sessão aberta: {s['nome']}{local}  ·  desde {inicio}")
        else:
            self.lbl_sessao.config(text="Nenhuma sessão aberta. Uma nova começa sozinha na primeira leitura.")
        ultima = None if self.sessao_id else self.ultima_sessao()
        self.bt_retomar.state(["!disabled"] if ultima is not None else ["disabled"])
        self.bt_retomar.config(text=f"↩ Retomar última sessão (nº {ultima['id']})" if ultima is not None
                               else "↩ Retomar última sessão")

    # ======================= integridade =======================
    def verificar_integridade(self, selar=True):
        """Verifica o banco; se íntegro, grava o selo SHA-256. Avisa o usuário se houver problema."""
        resultado = self.db.verificar_integridade()
        self._ultimo_resultado = resultado
        texto = banco_dados.texto_verificacao(resultado)
        self.ultima_verificacao = f"Banco verificado em {datetime.now():%d/%m %H:%M}: {texto}"
        if resultado["ok"]:
            if selar:
                self.db.selar()
        else:
            log.error("Problema de integridade: %s", texto)
            messagebox.showerror("Problema no banco de dados",
                                 f"{texto}\n\nRecomendado: pare de usar o programa e restaure o backup "
                                 "mais recente (botão 📁 Banco de dados).")
        return resultado["ok"]

    def _resultado_inicial(self, prep):
        """Mostra o que a tela inicial encontrou e faz o backup, se foi pedido."""
        v = prep.verificacao
        self._ultimo_resultado = v
        self.ultima_verificacao = f"Verificado ao abrir: {banco_dados.texto_verificacao(v)}"
        if not v["ok"]:
            self.painel.mostrar(tema.COR_ERRO, "Banco com problemas", banco_dados.texto_verificacao(v))
        elif prep.situacao_selo == "diferente":
            log.warning("O arquivo do banco mudou desde o último selo")
            self.painel.aguardando("Aviso: o banco mudou desde a última vez que o programa foi fechado "
                                   "(fechamento inesperado ou alteração externa). Estrutura verificada: íntegra.")
        if prep.fazer_backup and self.config.get("pasta_backup"):
            try:
                banco_dados.fazer_backup(self, self.config["pasta_backup"])
            except Exception as e:
                log.exception("Backup inicial falhou")
                messagebox.showerror("Backup falhou", str(e))

    # ======================= modo debug =======================
    def _alternar_debug(self):
        ligado = self.var_debug.get()
        registro.ativar_debug(ligado)
        self.config["debug"] = ligado
        self.config.salvar()
        if ligado:
            self.abrir_debug()
        elif self._win_debug and self._win_debug.winfo_exists():
            self._win_debug.destroy()

    def abrir_debug(self):
        if self._win_debug and self._win_debug.winfo_exists():
            self.ativar_janela(self._win_debug)
            return

        def ao_fechar():
            if self.var_debug.get():
                self.var_debug.set(False)
                self._alternar_debug()
        self._win_debug = debug.abrir(self, ao_fechar)

    # ======================= encerramento =======================
    def _erro_interface(self, tipo, valor, tb):
        log.error("Erro inesperado na interface", exc_info=(tipo, valor, tb))
        messagebox.showerror("Erro", f"Ocorreu um erro: {valor}\n\nDetalhes no modo debug e em dados/inventario.log.")

    def sair(self, silencioso=False):
        """Fecha o programa: backup automático, verificação, selo, relatório geral e marca de
        fechamento normal.

        silencioso=True é usado quando o sistema manda o programa encerrar (janela do Terminal
        fechada, desligamento do Mac): faz tudo isso sem abrir nenhuma pergunta, porque não há
        como esperar resposta."""
        if self._saindo:                 # segundo clique em fechar enquanto o primeiro ainda trabalha
            return
        self._saindo = True
        log.info("Fechando o programa%s", " (pedido do sistema)" if silencioso else "")
        try:
            if self.config.get("backup_auto") and self.config.get("pasta_backup"):
                try:
                    banco_dados.fazer_backup(self, self.config["pasta_backup"], automatico=True)
                except Exception as e:
                    log.exception("Backup automático falhou")
                    if not silencioso and not messagebox.askyesno(
                            "Backup falhou", f"O backup automático falhou:\n{e}\n\nFechar mesmo assim?"):
                        self._saindo = False
                        return
            selo, resultado = None, None
            try:
                resultado = self.db.verificar_integridade()
                if resultado["ok"]:
                    selo = self.db.selar()
            except Exception:
                log.exception("Falha ao verificar/selar o banco no fechamento")
            emitir = relatorios.opcao(self, "relatorio_geral_auto") and (
                not relatorios.opcao(self, "confirmar_relatorio") if silencioso else self._perguntar_relatorio(
                    "Emitir o relatório da situação geral?",
                    "Totais, sessões deste uso e a lista de todos os brincos cadastrados."))
            if emitir:
                try:
                    relatorios.gerar_geral(self, resultado, selo, abrir_depois=False if silencioso else None)
                except Exception:
                    log.exception("Falha ao gerar o relatório geral")
        except Exception:
            log.exception("Erro durante o fechamento; fechando assim mesmo")
        self._finalizar_processo()

    def _finalizar_processo(self):
        """Última parte do fechamento: nada aqui pode impedir a janela de fechar."""
        for passo in ((lambda: self.ble and self.ble.encerrar()), self.cancelar_tarefas, self.db.fechar,
                      recuperacao.marcar_fechamento_normal):
            try:
                passo()
            except Exception:
                log.exception("Falha num passo do fechamento")
        log.info("Programa fechado normalmente")
        self.root.destroy()


def _travar_instancia():
    """Impede dois programas abertos ao mesmo tempo usando o mesmo banco. Devolve o arquivo da trava
    (mantê-lo aberto mantém a trava) ou None se outro programa já estiver aberto."""
    import fcntl
    caminhos.garantir_pasta_dados()
    arquivo = open(os.path.join(caminhos.PASTA_DADOS, ".programa_aberto"), "w")
    try:
        fcntl.flock(arquivo, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        arquivo.close()
        return None
    return arquivo


def atender_sinais_de_encerramento(root, estado, intervalo_ms=200):
    """Transforma SIGHUP/SIGTERM num fechamento limpo.

    Fechar a janela do Terminal (SIGHUP) ou desligar o Mac (SIGTERM) mataria o programa na hora,
    sem selo nem marca de fechamento normal. O sinal só anota o pedido; quem fecha, com calma e na
    thread da interface, é a verificação periódica. estado = {"app": App ou None, "tela": TelaInicial}.
    """
    pedidos = []
    for sinal in (signal.SIGHUP, signal.SIGTERM):
        signal.signal(sinal, lambda numero, _quadro: pedidos.append(numero))

    def conferir():
        if not pedidos:
            root.after(intervalo_ms, conferir)
            return
        log.warning("O sistema pediu para encerrar (sinal %s)", pedidos[0])
        if estado.get("app") is not None:
            estado["app"].sair(silencioso=True)
        elif estado.get("tela") is not None:      # ainda na tela inicial: nada em andamento
            estado["tela"].cancelar()
        else:
            root.destroy()
    root.after(intervalo_ms, conferir)


def main():
    root = tk.Tk()
    root.withdraw()                     # a janela principal só aparece depois da tela inicial
    trava = _travar_instancia()
    if trava is None:
        messagebox.showwarning("Inventário de Brincos", "O programa já está aberto em outra janela.")
        root.destroy()
        return
    recuperacao.ativar_registro_de_travamentos()
    estado = {"app": None, "tela": None}
    atender_sinais_de_encerramento(root, estado)

    def iniciar(preparacao):
        root.deiconify()
        estado["app"] = App(root, preparacao)
    estado["tela"] = TelaInicial(root, iniciar)
    root.mainloop()
