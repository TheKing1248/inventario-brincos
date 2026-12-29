"""Entrada, Saída e Conferência: a mesma página de trabalho para os três modos.

    digitar o número + Enter   vale como uma leitura
    15 dígitos                 é um chip; qualquer outro número é um brinco visual, na cor escolhida
    F4                         vários em sequência (do número tal ao número tal)
    Cmd/Ctrl+Z                 apaga a última leitura
"""

from inventario import estoque
from inventario import identificacao as ID
from inventario.interface import emissao, janelas, textos
from inventario.interface.acoes import Recado, acao
from inventario.interface.paginas import Pagina

ULTIMAS = 5         # leituras mostradas embaixo do painel


class Estoque(Pagina):
    @property
    def cor(self):
        cor = self.app.config.get("rapido_cor")
        return cor if cor in ID.CORES_BRINCO else ID.CORES_BRINCO[0]

    def ao_abrir(self):
        app = self.app
        if app.sessao_id and app.sessao_da_tela() is None:
            s = self.db.sessao(app.sessao_id)
            app.aguardar(detalhe=f"“{s['nome']}” ainda está em andamento. Ela é finalizada quando você ler o "
                                 "primeiro brinco aqui.")
        elif app.sessao_id:
            app.aguardar(detalhe="Continue de onde parou.")

    def dados(self):
        app = self.app
        sid = app.sessao_da_tela()
        leituras = self.db.leituras_sessao(sid) if sid else []
        feitos = sum(1 for l in leituras if l["resultado"] in estoque.EFEITO_DO_MODO[app.modo])
        ultima = None if app.sessao_id else app.ultima_sessao(app.modo)
        lotes, locais = self.db.lotes_e_locais()
        return {"modo": app.modo, "titulo": textos.MODOS[app.modo][0],
                "feitos": feitos if sid else None,
                "legenda": f"de {self.db.em_estoque()}" if app.modo == "conferencia" else textos.MODOS[app.modo][1],
                "ultimas": [self.linha(l) for l in leituras[:ULTIMAS]], "lidos": len(leituras),
                "cor": self.cor, "cores": ID.CORES_BRINCO, "lote": app.lote, "local": app.local, "lotes": lotes,
                "locais": locais, "motivo": app.motivo, "motivos": estoque.MOTIVOS_SAIDA,
                "em_andamento": sid is not None, "pode_apagar": bool(self.apagaveis()),
                "pode_relatorio": app.finalizada is not None and sid is None,
                "continuar": ultima["animais"] if ultima else None}

    def linha(self, l):
        """Uma leitura da sessão. Deu certo: sem texto; só o que saiu do normal leva texto e cor."""
        cor, _som, frase = textos.RESULTADOS.get(l["resultado"] or "", (textos.ESPERA, "", ""))
        if l["resultado"] in textos.COM_EFEITO:
            frase, cor = "", ""
        return {"tag": l["tag"], **textos.partes(l["tag"]), "texto": frase, "tom": cor}

    # ------------------------- opções do modo -------------------------
    @acao
    def opcoes(self, lote=None, local=None, motivo=None):
        app = self.app
        if lote is not None:
            app.lote = lote.strip()
        if local is not None:
            app.local = local.strip()
        if motivo in estoque.MOTIVOS_SAIDA:
            app.motivo = motivo
        app.salvar_config()

    @acao
    def escolher_cor(self, cor):
        if cor in ID.CORES_BRINCO:
            self.app.config["rapido_cor"] = cor
            self.app.config.salvar()

    # ------------------------- digitar -------------------------
    @acao
    def inserir(self, texto):
        """O número digitado vale como uma leitura. Devolve True se foi aceito."""
        texto = (texto or "").strip()
        if not texto:
            return False
        limpo = "".join(texto.split())
        chave = limpo if limpo.isdigit() and len(limpo) == 15 else ID.chave_visual(self.cor, texto)
        if not chave:
            self.app.mostrar(textos.ERRO, "Número inválido", texto[:20], detalhe="Use só letras e números, até 20.",
                             som="erro")
            return False
        self.app.registrar_digitado(chave, texto)
        return True

    @acao
    def abrir_lote(self):
        self.app.abrir_janela(janelas.Lote(self.app))

    def inserir_lote(self, inicial, final, cor):
        """Uma leitura para cada brinco visual da faixa, no modo atual, numa transação só.

        Devolve (quantos tiveram efeito, quantos não). Levanta ValueError se a faixa for inválida."""
        chaves = [ID.chave_visual(cor, n) for n in ID.faixa_de_numeros(inicial, final)]
        if not chaves or None in chaves:
            raise ValueError("Escolha uma cor da lista.")
        resultados = self.app.registrar_lote(chaves)
        com_efeito = sum(1 for r in resultados if r in textos.COM_EFEITO)
        fora = len(resultados) - com_efeito
        cor, primeiro = ID.decompor_visual(chaves[0])
        self.escolher_cor(cor)
        self.app.mostrar(textos.REPETIDO if not com_efeito else textos.SAIDA if self.app.modo == "saida" else textos.OK,
                         f"{com_efeito} {textos.MODOS[self.app.modo][1]}", f"{primeiro} a {ID.decompor_visual(chaves[-1])[1]}",
                         prefixo=cor, cor_brinco=cor,
                         detalhe=f"{fora} sem efeito. Veja em Ver todas." if fora else "")
        return com_efeito, fora

    # ------------------------- apagar -------------------------
    def apagaveis(self):
        """As leituras feitas agora, se a sessão delas é a que está na tela (e não a de outro modo)."""
        return self.app.registros if self.app.sessao_da_tela() else []

    @acao
    def apagar(self, tag=None):
        """Apaga a última leitura, ou todas as do brinco indicado feitas agora, e desfaz o que mudaram.

        O brinco volta a ser o que era antes da leitura (some do cadastro se foi criado por ela).
        Leituras feitas antes de o programa abrir não podem ser apagadas: não se sabe o estado anterior."""
        registros = self.apagaveis()
        juntos = [r for r in registros if r["tag"] == tag] if tag else registros[-1:]
        if tag and not juntos:
            raise Recado("Essa leitura foi feita antes de o programa abrir e não pode ser apagada.")
        if juntos:
            self.app.desfazer_leituras(juntos[0]["tag"], [r["leitura_id"] for r in juntos], juntos[0]["anterior"])

    @acao
    def ver_leituras(self):
        self.app.abrir_janela(janelas.Leituras(self.app))

    # ------------------------- sessão -------------------------
    @acao
    def finalizar(self):
        if self.app.sessao_da_tela():
            self.app.finalizar_sessao()

    @acao
    def continuar_anterior(self):
        """Volta para a última sessão deste modo: serve para a que foi finalizada sem querer."""
        ultima = self.app.ultima_sessao(self.app.modo)
        if not self.app.sessao_id and ultima is not None:
            self.app.reabrir_sessao(ultima["id"])

    @acao
    def nova_com_nome(self, nome, local=""):
        if not (nome or "").strip():
            raise Recado("Dê um nome para a sessão.")
        self.app.nova_sessao(nome, local or "")

    @acao
    def relatorio(self):
        if self.app.finalizada:
            emissao.gerar_sessao(self.app, self.app.finalizada, abrir_depois=True)
