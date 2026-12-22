"""Janela principal: a barra lateral, a página escolhida nela e a coordenação de bastão, sessões e diálogos.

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
from inventario.bastao.leitor import LeitorBastao
from inventario.interface import tema
from inventario.interface.abas.cadastro import AbaCadastro
from inventario.interface.abas.conferencia import AbaConferencia
from inventario.interface.abas.estoque import TelaEstoque
from inventario.interface.abas.historico import AbaHistorico
from inventario.interface.abas.monitor import AbaMonitor
from inventario.interface.dialogos import banco_dados, debug, editar_brinco, escolher_bastao, relatorios
from inventario.interface.inicio import TelaInicial, preparar_sem_tela
from inventario.interface.lateral import PAGINAS, Lateral
from inventario.interface.rebanho.modulo import ModuloRebanho
from inventario.interface.util import tocar_som

log = logging.getLogger("inventario.app")

INTERVALO_FILA_MS = 100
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
        self.bastao = LeitorBastao(self.fila) if iniciar_bastao else None
        self.estado_conexao = "desconectado"
        self.sessao_id = None
        self.ultima_tag = None
        self.dialogo_aberto = False
        self.pagina = None
        self.registros = []               # leituras desta sessão feitas agora, na ordem, para poder apagar
        self.finalizada = None            # sessão que acabou de ser finalizada (para "Ver relatório")
        self.ultima_verificacao = ""
        self._ultimo_evento = ("", 0.0)
        self._win_debug = None
        self._saindo = False

        root.title("Inventário de Brincos")
        root.geometry("1180x760")
        root.minsize(1130, 660)
        tema.aplicar_estilos(root)
        self._montar()

        aberta = self.db.sessao_aberta()
        retomada = prep.interrupcao and prep.interrupcao["sessao"] is not None
        if retomada:
            self._recuperar(prep)
        elif aberta and prep.continuar_sessao:
            self.sessao_id = aberta["id"]
            self.sessoes_do_uso.append(aberta["id"])
            self.var_modo.set(aberta["modo"] or "conferencia")
        elif aberta:
            self.db.fechar_sessao(aberta["id"])
            log.info("Sessão %s encerrada na tela inicial", aberta["id"])
        # a sessão interrompida é do Estoque: o programa volta direto para ela
        self.abrir(self.var_modo.get() if retomada else self._pagina_inicial())
        self._resultado_inicial(prep)
        if retomada and prep.acao_interrupcao == "retomar":
            r = prep.interrupcao
            self.painel.aguardando(f"{r['brincos_lidos']} brinco(s) já lidos estão salvos. Continue de onde parou.",
                                   "Sessão retomada")
        elif retomada:
            root.after(300, self.finalizar_sessao)
        self._registrar_estado()

        root.protocol("WM_DELETE_WINDOW", self.sair)
        if root.tk.call("tk", "windowingsystem") == "aqua":
            # No macOS, Cmd+Q e "Encerrar" do Dock chamam ::tk::mac::Quit, que por padrão mata o
            # programa na hora, sem selo, backup nem marca de fechamento normal. Passa a fechar direito.
            root.createcommand("::tk::mac::Quit", self.sair)
        self._id_fila = root.after(INTERVALO_FILA_MS, self._processar_fila)
        root.after(200, lambda: self.ativar_janela(root, focar=self.focar_entrada))
        if self.config.get("debug"):
            root.after(300, self.abrir_debug)
        if self.bastao and self.config.get("conectar_auto", True):
            self.bastao.ligar_cabo()
            if self.config.get("endereco"):
                self.conectar_bastao(self.config["endereco"], self.config.get("nome", ""))
            else:
                root.after(500, self.procurar_bastao)

    # ======================= montagem da tela =======================
    def _montar(self):
        """À esquerda, a barra lateral com as tarefas; o resto da janela é a página da tarefa escolhida."""
        self.var_modo = tk.StringVar(value=self.config.get("modo", "conferencia"))
        self._montar_menu()
        self.lateral = Lateral(self.root, self)
        self.lateral.pack(side="left", fill="y")
        area = ttk.Frame(self.root)
        area.pack(side="left", fill="both", expand=True)

        self.tela_estoque = TelaEstoque(area, self)
        self.painel = self.tela_estoque.painel
        self.cb_ent_lote, self.cb_ent_local = self.tela_estoque.cb_ent_lote, self.tela_estoque.cb_ent_local
        self.cb_motivo = self.tela_estoque.cb_motivo
        self.aba_cadastro = AbaCadastro(area, self)
        self.aba_conferencia = AbaConferencia(area, self)
        self.aba_historico = AbaHistorico(area, self)
        self.aba_monitor = AbaMonitor(area, self)
        self.area_rebanho = ModuloRebanho(area, self)
        self.paginas = {**{modo: self.tela_estoque for modo in estoque.MODOS},
                        "brincos": self.aba_cadastro, "resultado": self.aba_conferencia,
                        "historico": self.aba_historico, "monitor": self.aba_monitor,
                        **self.area_rebanho.paginas}

        # No macOS o Tk usa F2, F3 e F4 também como recortar, copiar e colar: F4 colaria no campo do número.
        for evento, tecla in (("<<Cut>>", "<Key-F2>"), ("<<Copy>>", "<Key-F3>"), ("<<Paste>>", "<Key-F4>")):
            self.root.event_delete(evento, tecla)
        for i, pagina in enumerate(PAGINAS, start=1):
            for tecla in (f"<Command-Key-{i}>", f"<Control-Key-{i}>"):
                self.root.bind(tecla, lambda e, p=pagina: self.abrir(p))

    def _montar_menu(self):
        """O menu "Mais opções": tudo o que não é tarefa do dia a dia."""
        self.var_som = tk.BooleanVar(value=self.config.get("som", True))
        self.var_conectar = tk.BooleanVar(value=self.config.get("conectar_auto", True))
        self.var_debug = tk.BooleanVar(value=self.config.get("debug", False))
        menu = self.menu_opcoes = tk.Menu(self.root, tearoff=False)
        menu.add_command(label="Backup e banco de dados…", command=lambda: banco_dados.abrir(self))
        menu.add_command(label="Relatórios…", command=lambda: relatorios.abrir(self))
        menu.add_command(label="Sessões anteriores", command=lambda: self.abrir("historico"))
        menu.add_separator()
        menu.add_checkbutton(label="Som a cada leitura", variable=self.var_som, command=self.salvar_config)
        menu.add_checkbutton(label="Conectar ao bastão ao abrir", variable=self.var_conectar,
                             command=self.salvar_config)
        menu.add_command(label="Procurar outro bastão", command=self.procurar_bastao)
        menu.add_command(label="Desconectar o bastão", command=self.desconectar_bastao)
        menu.add_separator()
        avancado = self.menu_avancado = tk.Menu(menu, tearoff=False)
        avancado.add_command(label="Começar sessão com nome…", command=self.nova_sessao)
        avancado.add_command(label="Monitor do bastão", command=lambda: self.abrir("monitor"))
        avancado.add_checkbutton(label="Modo debug (mostrar tudo o que o programa faz)", variable=self.var_debug,
                                 command=self._alternar_debug)
        menu.add_cascade(label="Avançado", menu=avancado)

    # ======================= páginas =======================
    @property
    def modulo(self):
        """"rebanho" ou "estoque", conforme a página que está na tela."""
        return "rebanho" if self.pagina in self.area_rebanho.paginas else "estoque"

    def _pagina_inicial(self):
        """A última página usada. Quem vem de uma versão antiga tem só o módulo e o modo guardados."""
        pagina = self.config.get("pagina")
        if self.sessao_id:
            return self.var_modo.get() if pagina not in PAGINAS or pagina in estoque.MODOS else pagina
        if pagina in PAGINAS:
            return pagina
        return "identificar" if self.config.get("modulo") == "rebanho" else self.var_modo.get()

    def abrir(self, pagina):
        """Põe uma página na tela. As leituras do bastão passam a ir para ela.

        Só olhar não muda nada: abrir Saída com uma Entrada em andamento não encerra a Entrada; ela é
        finalizada quando o primeiro brinco for lido no outro modo (ver _garantir_sessao)."""
        if pagina not in self.paginas:
            pagina = "conferencia"
        if self.dialogo_aberto:
            self.root.bell()                        # há uma ficha ou outra janela aberta: feche-a antes
            return
        if pagina in estoque.MODOS:
            if self.var_modo.get() != pagina or self.pagina != pagina:
                self.finalizada = None
            self.var_modo.set(pagina)
        nova, atual = self.paginas[pagina], self.paginas.get(self.pagina)
        if nova is not atual:
            if atual is not None:
                atual.pack_forget()
            nova.pack(fill="both", expand=True)
        self.pagina = pagina
        self.lateral.marcar(pagina)
        if pagina in estoque.MODOS:
            self.tela_estoque.modo_mudou()
            self.painel.aguardando(self._recado_do_modo())
        self.atualizar_tudo()
        self.focar_entrada()
        if pagina in PAGINAS and self.config.get("pagina") != pagina:
            self.config["pagina"] = pagina
            self.salvar_config()
        log.info("Página na tela: %s", pagina)

    def _recado_do_modo(self):
        if self.sessao_id and self.sessao_da_tela() is None:
            s = self.db.sessao(self.sessao_id)
            return (f"“{s['nome']}” ainda está em andamento, com {len(self.db.leituras_sessao(s['id']))} brinco(s). "
                    "Ela é finalizada quando você ler o primeiro brinco aqui.")
        if self.sessao_id:
            return "Continue de onde parou."
        return "Passe o bastão nos brincos em sequência. Nada para confirmar."

    # ======================= utilidades usadas por abas e diálogos =======================
    def atualizar_tudo(self):
        """Redesenha a página que está na tela. As outras se atualizam quando são abertas."""
        self.paginas[self.pagina].atualizar()

    def editar_brinco(self, tag, pai=None, ao_salvar=None):
        editar_brinco.abrir(self, tag, pai=pai, ao_salvar=ao_salvar)

    def editar_selecionado(self, tv):
        """As tabelas usam a chave do brinco como identificador da linha."""
        sel = tv.selection()
        if sel:
            self.editar_brinco(sel[0])

    def focar_entrada(self):
        """Põe o cursor no campo principal da página: dá para digitar sem clicar."""
        pagina = self.paginas[self.pagina]
        if hasattr(pagina, "focar"):
            pagina.focar()
        else:
            self.root.focus_set()

    @staticmethod
    def ativar_janela(win, campo=None, focar=None):
        """Dá foco à janela, para o primeiro clique já valer, e depois ao campo (ou chama focar).

        Não usa lift()/raise nem -topmost: no Tk 8.6.12 com macOS recente, trazer a janela para a
        frente pode derrubar o programa (falha de segmentação em Tk_RaiseObjCmd, vista em 11/12/2026).
        As janelas de diálogo já aparecem na frente por serem transient da principal."""
        def ativar():
            try:
                if win.winfo_exists():
                    win.focus_force()
                    if campo is not None:
                        campo.focus_set()
                    elif focar is not None:
                        focar()
            except tk.TclError:
                pass
        win.after_idle(ativar)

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
        c["conectar_auto"] = self.var_conectar.get()
        c["modo"] = self.var_modo.get()
        c["entrada_lote"] = self.cb_ent_lote.get().strip()
        c["entrada_local"] = self.cb_ent_local.get().strip()
        c["motivo_saida"] = self.cb_motivo.get()
        c.salvar()
        self._registrar_estado()

    # ======================= bastão =======================
    def procurar_bastao(self):
        if self.bastao:
            self.bastao.desconectar()
            self.bastao.procurar(8)

    def conectar_bastao(self, endereco, nome):
        self.config["endereco"], self.config["nome"] = endereco, nome
        self.config.salvar()
        if self.bastao:
            self.bastao.conectar(endereco)

    def desconectar_bastao(self):
        if self.bastao:
            self.bastao.desconectar_tudo()
        self.config.pop("endereco", None)
        self.config.salvar()

    def _dispositivos_encontrados(self, lista):
        bastoes = [d for d in lista if d[3]]
        if len(bastoes) == 1:
            self.conectar_bastao(*bastoes[0][:2])
        elif lista:
            escolher_bastao.abrir(self, lista)
        else:
            self._status("erro", "Nenhum bastão encontrado. Ligue o bastão e tente de novo.")

    def _status(self, estado, msg):
        self.estado_conexao = f"{estado}: {msg}"
        self.lateral.conexao(estado, msg)
        self.aba_monitor.escrever(f"[{estado}] {msg}")

    def _processar_fila(self):
        """Eventos que as threads do bastão (Bluetooth e cabo) deixaram na fila (a interface só é mexida aqui).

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
            log.debug("Evento da fila do bastão: %r", ev)
        if ev[0] == "status":
            self._status(ev[1], ev[2])
        elif ev[0] == "dispositivos":
            self._status("procurando", f"{len(ev[1])} aparelho(s) encontrado(s)")
            self._dispositivos_encontrados(ev[1])
        elif ev[0] == "bruto":
            self.aba_monitor.escrever(f"recebido: {ev[1]}")
        elif ev[0] == "tag":
            self.leitura_do_bastao(ev[1], ev[2], ev[3])
        elif ev[0] == "recusada":
            self.leitura_recusada(ev[2])

    def cancelar_tarefas(self):
        """Para as tarefas periódicas da janela (usado ao fechar)."""
        try:
            self.root.after_cancel(self._id_fila)
        except (tk.TclError, AttributeError):
            pass

    # ======================= leituras =======================
    def leitura_do_bastao(self, tag, tipo, bruto):
        """Brinco lido pelo bastão: vai para a página que está na tela.

        Entrada, Saída e Conferência registram a leitura. As páginas do Rebanho cuidam das delas. Nas
        outras páginas a leitura é só consulta: mostra o brinco na lista e não mexe no estoque."""
        if self.modulo == "rebanho":
            return self.area_rebanho.leitura_do_bastao(tag)
        if self.pagina in estoque.MODOS:
            return self.registrar_tag(tag, tipo, bruto)
        if self.pagina == "monitor" or self.dialogo_aberto or self._repetida(tag):
            return None
        if self.pagina != "brincos":
            self.abrir("brincos")
        self._som("ok" if self.aba_cadastro.consultar(tag) else "novo")
        return None

    def leitura_recusada(self, motivo):
        """O código de verificação não bateu: o número pode estar errado, então nada é gravado."""
        recado = "Passe o bastão de novo neste brinco. Nada foi gravado."
        self.aba_monitor.escrever(f"recusada: {motivo}")
        self.lateral.avisar("Leitura com erro. Passe o bastão de novo.")
        if self.pagina in estoque.MODOS:
            self.painel.mostrar(tema.COR_ERRO, "Leitura com erro", recado)
        elif self.modulo == "rebanho":
            self.area_rebanho.leitura_recusada(f"Leitura com erro. {recado}")
        self._som("erro")

    def _repetida(self, tag):
        """O bastão às vezes manda a mesma leitura várias vezes em seguida."""
        agora = time.monotonic()
        repetida = self._ultimo_evento[0] == tag and agora - self._ultimo_evento[1] < IGNORAR_REPETICAO_S
        if not repetida:
            self._ultimo_evento = (tag, agora)
        return repetida

    def registrar_digitado(self, tag, texto):
        """Leitura digitada. Devolve (cor, texto do resultado), como aparece no painel.

        Diferente do bastão, que repete a mesma leitura várias vezes por segundo, quem digita o mesmo
        número duas vezes quer ver a resposta: por isso a trava de repetição não vale aqui."""
        self._ultimo_evento = ("", 0.0)
        return self.registrar_tag(tag, "", f"manual: {texto}")

    def registrar_tag(self, tag, tipo, bruto):
        if self._repetida(tag):
            log.debug("Brinco %s ignorado: repetição em menos de %.1f s", tag, IGNORAR_REPETICAO_S)
            return None
        modo = self._garantir_sessao()
        anterior = self.db.brinco(tag)          # para poder apagar esta leitura
        resultado, brinco = estoque.processar_leitura(
            self.db, self.sessao_id, tag, modo, tipo, bruto, motivo_saida=self.cb_motivo.get(),
            lote=self.cb_ent_lote.get().strip(), local=self.cb_ent_local.get().strip())
        self.ultima_tag = tag
        self.registros.append({"tag": tag, "leitura_id": self.db.ultima_leitura_id(self.sessao_id, tag),
                               "anterior": dict(anterior) if anterior is not None else None})
        self._registrar_estado()
        mostrado = self._mostrar_resultado(tag, modo, resultado, brinco)
        self.atualizar_tudo()
        return mostrado

    def _garantir_sessao(self):
        """Abre uma sessão se não houver nenhuma neste modo. Devolve o modo atual.

        Cada modo tem sua própria sessão: a que ficou aberta em outro modo é finalizada aqui."""
        modo = self.var_modo.get()
        if self.sessao_id and self.sessao_da_tela() is None:
            self._encerrar_sessao(verificar=True)
        self.finalizada = None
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
        self.registros += [{k: f[k] for k in ("tag", "leitura_id", "anterior")} for f in feitos]
        self.ultima_tag = tags[-1]
        self._ultimo_evento = ("", 0.0)
        self._registrar_estado()
        log.info("Lote de %d brinco(s) registrado na sessão %s (%s)", len(tags), self.sessao_id, modo)
        self._som("ok")
        self.atualizar_tudo()
        return feitos

    def desfazer_leituras(self, tag, ids, anterior):
        """Apaga leituras feitas agora há pouco e devolve o brinco ao estado de antes delas."""
        self.db.desfazer_leituras(ids, tag, anterior)
        self.registros = [r for r in self.registros if r["leitura_id"] not in ids]
        log.info("Leitura(s) %s do brinco %s apagada(s); brinco %s", ids, tag,
                 "removido do cadastro" if anterior is None else f"de volta a {anterior.get('status')!r}")
        self._ultimo_evento = ("", 0.0)
        if self.ultima_tag == tag and anterior is None:
            self.ultima_tag = None
        self._registrar_estado()
        self.painel.mostrar(tema.COR_REPETIDO, identificacao.formatar(tag), "Leitura apagada. O brinco voltou ao que era.")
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
            detalhe = ""
        self.painel.mostrar(cor, identificacao.formatar(tag), f"{titulo}  ·  {detalhe}" if detalhe else titulo)
        self._som(som)
        return cor, titulo

    def som(self, tipo):
        self._som(tipo)

    def _som(self, tipo):
        if self.var_som.get():
            tocar_som(self.root, tipo)

    # ======================= modos e sessões =======================
    def sessao_da_tela(self):
        """A sessão aberta, se ela for do modo escolhido; senão None."""
        if self.sessao_id and (self.db.sessao(self.sessao_id)["modo"] or "conferencia") == self.var_modo.get():
            return self.sessao_id
        return None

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
        self.abrir(modo)

    def finalizar_sessao(self):
        if not self.sessao_id:
            return
        sid = self.sessao_id
        s = self.db.sessao(sid)
        modo = s["modo"] or "conferencia"
        feitos = sum(1 for l in self.db.leituras_sessao(sid) if l["resultado"] in estoque.EFEITO_DO_MODO[modo])
        ok = self._encerrar_sessao(verificar=True)
        self.finalizada = sid
        if modo == "conferencia" and ok:
            self.aba_conferencia.mostrar_sessao(sid)
            self.abrir("resultado")
            return
        # o detalhe da verificação, entre parênteses, fica na janela Banco de dados
        self.painel.aguardando(self.ultima_verificacao.split("  (")[0],
                               f"{tema.MODOS[modo][1]} finalizada: {feitos} {tema.MODOS[modo][2]}")
        self.atualizar_tudo()

    def relatorio_da_finalizada(self):
        if self.finalizada:
            relatorios.gerar_sessao(self, self.finalizada, abrir_depois=True)

    def reabrir_sessao(self, sid):
        if self.sessao_id and self.sessao_id != sid:
            self._encerrar_sessao(verificar=True)
        self.db.reabrir_sessao(sid)
        log.info("Sessão %s reaberta", sid)
        self.sessao_id = sid
        if sid not in self.sessoes_do_uso:
            self.sessoes_do_uso.append(sid)
        self.var_modo.set(self.db.sessao(sid)["modo"] or "conferencia")
        self.salvar_config()
        self.abrir(self.var_modo.get())

    def ultima_sessao(self, modo):
        """A sessão mais recente desse modo, ou None se ainda não houve nenhuma."""
        return next((s for s in self.db.listar_sessoes() if (s["modo"] or "conferencia") == modo), None)

    def retomar_ultima_sessao(self):
        """Volta para a última sessão deste modo e continua nela: as próximas leituras entram nela.

        Serve para a sessão que foi finalizada sem querer ou que ficou para trás num fechamento
        inesperado. Com uma sessão aberta não faz nada (o botão nem aparece)."""
        s = self.ultima_sessao(self.var_modo.get())
        if self.sessao_id or s is None:
            return
        self.reabrir_sessao(s["id"])
        self._registrar_estado()
        self.painel.aguardando(f"“{s['nome']}”, com {s['animais']} brinco(s) já lidos. As próximas leituras "
                               "entram nela.", "Sessão retomada")
        log.info("Sessão %s retomada pelo botão (%s brinco(s))", s["id"], s["animais"])

    def _encerrar_sessao(self, verificar):
        """Fecha a sessão atual e verifica a integridade do banco (se pedido). Devolve True se íntegro.

        Não faz pergunta: o relatório fica no botão "Ver relatório". Quem desligou "Perguntar antes de
        emitir" recebe o relatório sozinho, como sempre."""
        sid = self.sessao_id
        log.info("Encerrando sessão %s", sid)
        self.db.fechar_sessao(sid)
        self.sessao_id = None
        self.registros = []
        self._registrar_estado()
        resultado = self.verificar_integridade() if verificar else None
        if (relatorios.opcao(self, "relatorio_sessao_auto") and not relatorios.opcao(self, "confirmar_relatorio")
                and self.db.leituras_sessao(sid)):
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
                                 "mais recente (Mais opções → Backup e banco de dados).")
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
            self.painel.aguardando("O arquivo do banco mudou desde o último fechamento (o programa caiu ou o arquivo "
                                   "foi alterado por fora). Foi verificado e está íntegro.")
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
        for passo in ((lambda: self.bastao and self.bastao.encerrar()), self.cancelar_tarefas, self.db.fechar,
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
