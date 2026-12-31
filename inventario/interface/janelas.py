"""O que abre por cima da página: fichas, escolhas e janelinhas. Uma classe para cada, sem nada de aparência.

Cada janela tem um tipo (a tela sabe desenhar cada um), dados() e as ações dos botões dela."""

import json
import logging
import os
import threading
from datetime import datetime

from inventario import VERSAO, atualizacao, estoque, fertili, registro
from inventario import contagem as C
from inventario import idade
from inventario import identificacao as ID
from inventario import manejo as M
from inventario import pesagem as PS
from inventario import pontos as P
from inventario import preco as PRECO
from inventario import rebanho as R
from inventario import venda as V
from inventario.armazenamento import integridade
from inventario.armazenamento.planilhas import exportar_csv
from inventario.bastao.protocolo import extrair_tag
from inventario.interface import backup, emissao, textos
from inventario.interface.acoes import Recado, acao
from inventario.interface.paginas import opcoes_de_fazenda, tabela
from inventario.interface.util import abrir_no_navegador, data_br, dia_br, mostrar_arquivo

log = logging.getLogger("inventario.app")


class Janela:
    tipo = ""
    id = 0

    def __init__(self, app):
        self.app = app

    @property
    def db(self):
        return self.app.db

    def dados(self):
        return {}

    def estado(self):
        return {"id": self.id, "tipo": self.tipo, "dados": self.dados()}

    @acao
    def fechar(self):
        self.app.fechar_janela(self)


# ======================= bastão e leituras =======================
class EscolherBastao(Janela):
    """A busca encontrou mais de um aparelho possível."""
    tipo = "bastao"

    def __init__(self, app, lista):
        super().__init__(app)
        self.lista = lista                  # [(endereco, nome, rssi, provavel_bastao), ...]

    def dados(self):
        return {"aparelhos": [{"nome": nome, "sinal": rssi, "provavel": provavel}
                              for _end, nome, rssi, provavel in self.lista]}

    @acao
    def conectar(self, posicao):
        self.fechar()
        self.app.conectar_bastao(*self.lista[posicao][:2])


class EscolherBalanca(EscolherBastao):
    """Sempre pergunta: o nome que a S3 mostra no Bluetooth não é conhecido."""
    tipo = "balanca"

    @acao
    def conectar(self, posicao):
        self.fechar()
        self.app.balanca.conectar(*self.lista[posicao][:2])

    @acao
    def fechar(self):
        super().fechar()
        if self.app.balanca.ble and self.app.balanca.endereco:      # a busca desligou a que estava em uso
            self.app.balanca.ble.ligar(self.app.balanca.endereco)


class FormatoDaBalanca(Janela):
    """Os pesos digitados explicaram o que a balança manda. Só com o sim o peso passa a entrar sozinho."""
    tipo = "formato_balanca"

    def __init__(self, app, provas):
        super().__init__(app)
        self.provas = provas

    def dados(self):
        return {"provas": [f"{textos.em_kg(kg)} kg" for kg in self.provas]}

    @acao
    def aceitar(self):
        self.app.balanca.aceitar()
        super().fechar()

    @acao
    def fechar(self):
        self.app.balanca.recusar()
        super().fechar()


class RegistroDaBalanca(Janela):
    """O que a balança mandou pelo Bluetooth, para descobrir o formato dela."""
    tipo = "registro_balanca"

    def dados(self):
        return {"linhas": list(self.app.balanca.registro)}

    @acao
    def salvar(self, caminho):
        with open(caminho, "w", encoding="utf-8") as f:
            f.writelines(linha + "\n" for linha in self.app.balanca.registro)


class ApagarGuardadas(Janela):
    """Apaga as leituras da memória do bastão. Conta, pergunta e só então apaga."""
    tipo = "apagar_guardadas"

    def __init__(self, app):
        super().__init__(app)
        self.passo, self.quantas, self.mudou, self.texto = "contando", None, False, ""
        self.app.bastao.contar_guardadas()

    def dados(self):
        return {"passo": self.passo, "quantas": self.quantas, "mudou": self.mudou, "texto": self.texto}

    @acao
    def confirmar(self, quantas):
        """`quantas` é o número que estava escrito no botão: só vale se ainda for o da pergunta."""
        if self.passo != "pergunta" or quantas != self.quantas:
            return
        self.passo = "apagando"
        self.app.bastao.apagar_guardadas(quantas)

    def resposta(self, situacao, quantas):
        if situacao in ("contadas", "mudou"):
            self.mudou = situacao == "mudou"
            self.passo, self.quantas = ("pergunta" if quantas else "fim"), quantas
            self.texto = "" if quantas else "Não há leituras guardadas no bastão."
        else:
            self.passo, self.texto = "fim", textos.resultado_de_apagar(situacao, quantas)[0]


class Leituras(Janela):
    """Todas as leituras da sessão que está na tela."""
    tipo = "leituras"

    def dados(self):
        pagina, sid = self.app.estoque, self.app.sessao_da_tela()
        apagaveis = {r["tag"] for r in pagina.apagaveis()}
        linhas = [pagina.linha(l) for l in (self.db.leituras_sessao(sid) if sid else [])]
        return {"total": len(linhas), "apagaveis": sorted(apagaveis),
                "tabela": tabela(("Brinco", "Resultado"), [
                    (l["tag"], ({k: l[k] for k in ("prefixo", "numero", "cor_brinco")}, l["texto"]), l["tom"])
                    for l in linhas])}

    @acao
    def apagar(self, tag):
        self.app.estoque.apagar(tag)
        if not self.app.sessao_da_tela() or not self.db.leituras_sessao(self.app.sessao_id):
            self.fechar()

    @acao
    def editar(self, tag):
        self.app.editar_brinco(tag)


class Lote(Janela):
    """Vários brincos numerados em sequência: do número tal ao número tal."""
    tipo = "lote"

    def dados(self):
        return {"cor": self.app.estoque.cor, "cores": ID.CORES_BRINCO}

    @acao
    def previa(self, inicial, final):
        """O que o Enter vai fazer, enquanto se digita. "erro" vazio com "texto" vazio: falta digitar."""
        if not (inicial or "").strip() or not (final or "").strip():
            return {"texto": "", "erro": ""}
        try:
            numeros = ID.faixa_de_numeros(inicial, final)
        except ValueError as e:
            return {"texto": "", "erro": str(e)}
        return {"texto": f"{textos.plural(len(numeros), 'brinco', 'brincos')}: {numeros[0]} a {numeros[-1]}", "erro": ""}

    @acao
    def inserir(self, inicial, final, cor):
        try:
            self.app.estoque.inserir_lote(inicial, final, cor)
        except ValueError as e:
            self.app.som("erro")
            raise Recado(str(e)) from e
        self.fechar()


# ======================= brinco =======================
class FichaDoBrinco(Janela):
    """Cadastrar ou editar um brinco (com chip ou visual)."""
    tipo = "brinco"

    def __init__(self, app, tag=None):
        super().__init__(app)
        self.tag = tag

    def dados(self):
        b = self.db.brinco(self.tag) if self.tag else None
        lotes, locais = self.db.lotes_e_locais()
        num_animal = b is not None and b["status"] == estoque.APLICADO_NO_ANIMAL     # só o Rebanho muda a situação
        campos = ("numero_visual", "descricao", "lote", "local", "status", "observacao")
        return {"tag": self.tag or "", "novo": b is None, "partes": textos.partes(self.tag) if self.tag else None,
                "visual": ID.e_visual(self.tag), "campos": {c: (b[c] or "") if b else "" for c in campos},
                "situacoes": [(s, textos.SITUACOES[s]) for s in estoque.STATUS
                              if num_animal or s != estoque.APLICADO_NO_ANIMAL],
                "num_animal": num_animal, "cores": ID.CORES_BRINCO, "cor": self.app.estoque.cor,
                "lotes": lotes, "locais": locais}

    @acao
    def salvar(self, tipo=ID.ELETRONICO, chip="", cor="", **campos):
        if self.tag:
            tag = self.tag
        elif tipo == ID.ELETRONICO:
            tag = extrair_tag(chip or "")
            if not tag:
                raise Recado("Informe os 15 dígitos do chip.")
        else:
            tag = ID.chave_visual(cor, campos.get("numero_visual"))
            if not tag:
                raise Recado("Informe o número gravado no brinco (letras e números, até 20).")
        if not self.tag and self.db.brinco(tag):
            # sem isto, "novo" com um número já existente apagaria os dados do brinco cadastrado
            raise Recado(f"O brinco {ID.formatar(tag)} já está cadastrado. Para alterar, procure por ele em Brincos.")
        dados = {k: campos[k] or "" for k in ("numero_visual", "descricao", "lote", "local", "status", "observacao")
                 if k in campos}
        if ID.e_visual(tag):
            dados.update(ID.campos_do_tipo(tag))        # cor e número vêm da identificação
        self.db.salvar_brinco(tag, **dados)
        log.info("Cadastro salvo: %s %s", tag, dados)
        self.fechar()
        self.app.avisar("Cadastro salvo")


# ======================= fim da conferência =======================
def pendentes(app, sessao_id):
    """Os lidos que não estão no estoque e pedem uma decisão. Brinco que está num animal do rebanho não
    entra: ele saiu do estoque do jeito certo, e aqui não daria para mudá-lo."""
    return [l for l in app.db.lidos_fora_do_estoque(sessao_id) if l["status"] != estoque.APLICADO_NO_ANIMAL]


class LidosFora(Janela):
    """O que fazer com os brincos lidos na conferência que não constam no estoque."""
    tipo = "lidos_fora"

    def __init__(self, app, sessao_id):
        super().__init__(app)
        self.sessao_id = sessao_id
        self.resolvidos = set()             # já decididos nesta janela (ex.: cadastrados como perdido)

    def _faltam(self):
        return [l for l in pendentes(self.app, self.sessao_id) if l["tag"] not in self.resolvidos]

    def dados(self):
        lotes, locais = self.db.lotes_e_locais()
        linhas = self._faltam()
        return {"total": len(linhas), "lotes": lotes, "locais": locais,
                "tabela": tabela(("Brinco", "Situação", "Descrição", "Lote", "Local"), [
                    (l["tag"], (textos.partes(l["tag"]),
                                "Não cadastrado" if l["status"] is None else f"Consta como {l['status']}",
                                l["descricao"], l["lote"], l["local"]),
                     textos.NOVO if l["status"] is None else textos.REPETIDO) for l in linhas])}

    @acao
    def aplicar(self, tags, status, lote="", local=""):
        if not tags:
            raise Recado("Selecione ao menos um brinco.")
        if status != "ativo":               # os já cadastrados mantêm a situação que têm
            self.resolvidos.update(tags)
            tags = [t for t in tags if self.db.brinco(t) is None]
        estoque.definir_situacao(self.db, tags, status, lote, local)
        if not self._faltam():
            self.fechar()
            self.app.avisar("Tudo resolvido")

    @acao
    def editar(self, tag):
        self.app.editar_brinco(tag)


# ======================= banco de dados e relatórios =======================
class Backup(Janela):
    tipo = "backup"

    def dados(self):
        cfg, caminho = self.app.config, self.db.caminho
        brincos, leituras = self.db.contagens()
        try:
            with open(integridade.caminho_selo(caminho), encoding="utf-8") as f:
                selo = json.load(f)
            selo = f"{selo['sha256']} ({selo['selado_em']})"
        except (OSError, ValueError, KeyError):
            selo = "ainda não gerado"
        return {"ultimo": cfg.get("ultimo_backup") or "", "pasta": cfg.get("pasta_backup") or "",
                "auto": cfg.get("backup_auto", False), "manter": backup.MANTER_BACKUPS_AUTOMATICOS,
                "arquivo": caminho, "tamanho": f"{os.path.getsize(caminho) / 1024:.0f} KB",
                "conteudo": f"{textos.plural(brincos, 'brinco', 'brincos')} e {textos.plural(leituras, 'leitura', 'leituras')}",
                "verificacao": self.app.ultima_verificacao or "Ainda não verificado.", "selo": selo}

    @acao
    def escolher_pasta(self, caminho):
        self.app.config["pasta_backup"] = caminho
        self.app.config.salvar()
        log.info("Pasta de backup escolhida: %s", caminho)

    @acao
    def fazer(self):
        try:
            destino, avisos = backup.fazer(self.app, self.app.config["pasta_backup"])
        except Exception as e:
            log.exception("Backup falhou")
            raise Recado(f"O backup falhou: {e}") from e
        if avisos:
            self.app.avisar("Backup salvo, mas o banco tem inconsistências: " + "; ".join(avisos), textos.REPETIDO)
        else:
            self.app.avisar(f"Backup salvo e conferido: {os.path.basename(destino)}")

    @acao
    def alternar_auto(self):
        if not self.app.config.get("pasta_backup"):
            raise Recado("Escolha antes a pasta do backup.")
        self.app.config["backup_auto"] = not self.app.config.get("backup_auto", False)
        self.app.config.salvar()

    @acao
    def conferir(self, caminho):
        """Recusa, antes da confirmação, um arquivo que não serve. Devolve o nome dele."""
        backup.conferir_origem(self.app, caminho)
        return os.path.basename(caminho)

    @acao
    def restaurar(self, caminho):
        """A tela já confirmou. Tudo o que estava aberto fecha: falava do banco anterior."""
        copia = backup.restaurar(self.app, caminho)
        self.app.avisar(f"Backup restaurado e conferido. O banco anterior está em antes_de_restaurar/{os.path.basename(copia)}")

    @acao
    def verificar(self):
        self.app.verificar_integridade()

    @acao
    def abrir_pasta(self):
        pasta = self.app.config.get("pasta_backup")
        if pasta and os.path.isdir(pasta):
            mostrar_arquivo(pasta, selecionar=False)

    @acao
    def mostrar_arquivo(self):
        mostrar_arquivo(self.db.caminho)


class Relatorios(Janela):
    tipo = "relatorios"

    def dados(self):
        return {"opcoes": {c: emissao.opcao(self.app, c) for c in emissao.PADROES}, "pasta": emissao.pasta(self.app),
                "tem_sessao": self._sessao() is not None}

    def _sessao(self):
        app = self.app
        return app.sessao_id or app.paginas["resultado"].sessao_id or (app.sessoes_do_uso or [None])[-1]

    @acao
    def geral(self):
        emissao.gerar_geral(self.app, self.db.verificar_integridade(), abrir_depois=True)

    @acao
    def sessao(self):
        emissao.gerar_sessao(self.app, self._sessao(), abrir_depois=True)

    @acao
    def alternar(self, opcao):
        if opcao in emissao.PADROES:
            self.app.config[opcao] = not emissao.opcao(self.app, opcao)
            self.app.config.salvar()

    @acao
    def escolher_pasta(self, caminho):
        self.app.config["pasta_relatorios"] = caminho
        self.app.config.salvar()

    @acao
    def abrir_pasta(self):
        os.makedirs(emissao.pasta(self.app), exist_ok=True)
        mostrar_arquivo(emissao.pasta(self.app), selecionar=False)


class Debug(Janela):
    """Modo debug: estado interno e tudo o que o programa registra."""
    tipo = "debug"
    CATEGORIAS = ("Bluetooth", "Banco (SQL)", "Programa")

    def dados(self):
        return {"categorias": self.CATEGORIAS, "arquivo": registro.ARQ_LOG}

    @acao
    def linhas(self, desde=0):
        """Os registros depois de "desde" e um retrato do estado. A tela pede de tempos em tempos."""
        app = self.app
        s = self.db.sessao(app.sessao_id) if app.sessao_id else None
        regs = registro.memoria.desde(desde)
        return {"registros": [(n, logging.getLevelName(nivel), registro.categoria(nome), texto)
                              for n, nivel, nome, texto in regs],
                "ate": regs[-1][0] if regs else desde,
                "situacao": f"Bastão: {app.config.get('nome', '?')} {app.config.get('endereco', '(nenhum)')}\n"
                            f"Conexão: {app.conexao['estado']}, {app.conexao['texto']}\n"
                            f"Sessão: {f'''{s['id']}, {s['nome']}''' if s else '(nenhuma)'}   Modo: {app.modo}   "
                            f"Última tag: {ID.formatar(app.ultima_tag) or '-'}\n"
                            f"Threads: {threading.active_count()}   Banco: {self.db.caminho}"}

    @acao
    def limpar(self):
        registro.memoria.limpar()

    @acao
    def salvar(self, caminho):
        with open(caminho, "w", encoding="utf-8") as f:
            f.writelines(r[3] + "\n" for r in registro.memoria.desde(0))
        self.app.avisar(f"Cópia salva às {datetime.now():%H:%M}")

    @acao
    def mostrar_arquivo(self):
        mostrar_arquivo(registro.ARQ_LOG)

    @acao
    def fechar(self):
        super().fechar()
        if self.app.config.get("debug"):
            self.app.alternar_debug()


class Atualizacao(Janela):
    """A versão instalada, a publicada no GitHub e o botão de atualizar."""
    tipo = "atualizacao"

    def dados(self):
        a, nova = self.app.atualizacao, self.app.atualizacao["nova"]
        return {"atual": VERSAO, "nova": nova["versao"] if nova else "", "novidades": nova["novidades"] if nova else [],
                "tamanho": f"{nova['tamanho'] / 1024 / 1024:.0f} MB" if nova else "", "estado": a["estado"], "erro": a["erro"],
                "procurada": a["procurada"], "impedimento": atualizacao.impedimento(nova) if nova else "",
                "sozinha": self.app.config.get("procurar_atualizacao", True)}

    @acao
    def procurar(self):
        self.app.procurar_atualizacao()

    @acao
    def atualizar(self):
        self.app.baixar_atualizacao()

    @acao
    def alternar(self):
        self.app.config["procurar_atualizacao"] = not self.app.config.get("procurar_atualizacao", True)
        self.app.config.salvar()


class BackupFalhou(Janela):
    """O backup automático falhou ao fechar: fechar mesmo assim? (quem fecha é a ponte)"""
    tipo = "backup_falhou"

    def __init__(self, app, erro):
        super().__init__(app)
        self.erro = erro

    def dados(self):
        return {"erro": self.erro}


# ======================= rebanho =======================
class Fazenda(Janela):
    """Criar (fazenda_id=None) ou alterar uma fazenda. ao_salvar recebe o id."""
    tipo = "fazenda"

    def __init__(self, app, fazenda_id=None, ao_salvar=None):
        super().__init__(app)
        self.fazenda_id, self.ao_salvar = fazenda_id, ao_salvar

    def dados(self):
        f = R.fazenda(self.db, self.fazenda_id) if self.fazenda_id else None
        return {"nova": f is None, "campos": {c: (f[c] or "") if f else "" for c in ("nome", "municipio", "observacao")}}

    @acao
    def salvar(self, nome="", municipio="", observacao=""):
        novo = R.salvar_fazenda(self.db, nome, municipio, observacao, self.fazenda_id)
        self.fechar()
        if self.ao_salvar:
            self.ao_salvar(novo)


class FichaDoPonto(Janela):
    """Um ponto da fazenda: o que é, a observação e onde fica."""
    tipo = "ponto"

    def __init__(self, app, ponto_id):
        super().__init__(app)
        self.ponto_id = ponto_id

    def dados(self):
        p = P.ponto(self.db, self.ponto_id)
        if p is None:                           # um backup restaurado, por exemplo
            return {}
        usados = [t for t, _n in P.tipos_usados(self.db)]
        return {"tipo": p["tipo"], "cor": P.cor(p["tipo"]), "observacao": p["observacao"], "fazenda_id": p["fazenda_id"],
                "fazendas": opcoes_de_fazenda(self.db), "tipos": list(dict.fromkeys((*P.TIPOS, *P.OUTROS, *usados))),
                "coordenadas": "  ".join(P.coordenadas(p)),
                "marcado": f"Marcado em {data_br(p['marcado_em'])}, precisão de {textos.precisao(p['precisao'])}"}

    @acao
    def salvar(self, tipo="", observacao="", fazenda_id=""):
        P.salvar(self.db, self.ponto_id, tipo, observacao, int(fazenda_id) if fazenda_id else None)
        self.fechar()

    @acao
    def apagar(self):
        """A tela já pediu a confirmação."""
        P.apagar(self.db, [self.ponto_id])
        self.fechar()
        self.app.avisar("Ponto apagado")

    @acao
    def ver_no_mapa(self):
        """Abre o Google Maps no navegador: é a única hora em que as coordenadas saem do computador, e a pedido."""
        p = P.ponto(self.db, self.ponto_id)
        if p is not None:
            abrir_no_navegador(P.endereco_no_mapa(p))


class TransferirAnimais(Janela):
    """Os animais selecionados na lista vão para outra fazenda ou outro pasto."""
    tipo = "transferir"

    def __init__(self, app, ids):
        super().__init__(app)
        self.ids = list(ids)

    def dados(self):
        return {"total": len(self.ids), "fazendas": opcoes_de_fazenda(self.db),
                "pastos": R.valores_usados(self.db, "pasto")}

    @acao
    def confirmar(self, fazenda_id=None, pasto=""):
        with self.db.transacao():               # ou vão todos, ou nenhum
            feitas = sum(1 for i in self.ids if R.transferir(self.db, i, fazenda_id, pasto) is not None)
        log.info("Transferência pela lista: %d de %d animal(is) para a fazenda %s", feitas, len(self.ids), fazenda_id)
        self.fechar()
        self.app.avisar(textos.plural(feitas, "animal transferido", "animais transferidos"))


class BaixaDeAnimais(Janela):
    """Os animais selecionados na lista saem do rebanho de uma vez: um embarque vendido, por exemplo."""
    tipo = "baixa"

    def __init__(self, app, ids):
        super().__init__(app)
        self.ids = [i for i in ids if R.animal(self.db, i)["situacao"] == "rebanho"]

    def dados(self):
        return {"total": len(self.ids), "baixas": [(s, R.NOMES_DA_BAIXA[s]) for s in R.SITUACOES[1:]],
                "hoje": f"{datetime.now():%d/%m/%Y}"}

    @acao
    def confirmar(self, situacao, data="", motivo=""):
        if situacao == "rebanho" or situacao not in R.SITUACOES:
            raise Recado("Escolha o que aconteceu com os animais.")
        dia = M.ler_data(data)
        with self.db.transacao():               # ou saem todos, ou nenhum
            for i in self.ids:
                R.mudar_situacao(self.db, i, situacao, dia, motivo)
        log.info("Baixa pela lista: %d animal(is), %s", len(self.ids), situacao)
        self.fechar()
        self.app.avisar(f"Baixa gravada em {textos.plural(len(self.ids), 'animal', 'animais')}")


class FichaDoAnimal(Janela):
    """Dados (que podem ser corrigidos), linha do tempo, fazendas por onde passou e brincos."""
    tipo = "animal"

    def __init__(self, app, animal_id):
        super().__init__(app)
        self.animal_id = animal_id

    def dados(self):
        db, a = self.db, R.animal(self.db, self.animal_id)
        return {"id": a["id"], "partes": textos.partes_do_animal(a), "chip": ID.formatar(a["chip"]) if a["chip"] else "",
                "fazenda": a["fazenda"] or "(sem fazenda)", "pasto": a["pasto"] or "",
                "situacao": "" if a["situacao"] == "rebanho" else a["situacao"],
                "baixas": [(s, R.NOMES_DA_BAIXA[s]) for s in R.SITUACOES[1:]], "hoje": f"{datetime.now():%d/%m/%Y}",
                "campos": {c: a[c] or "" for c in R.CAMPOS_ANIMAL}, "sexos": list(R.SEXOS.items()),
                "sugestoes": {**{c: R.valores_usados(db, c) for c in ("raca", "pasto", "lote")},
                              "categoria": R.CATEGORIAS, "origem": R.ORIGENS},
                "eventos": [{"data": data_br(e["data"]), "nome": R.NOMES_EVENTOS.get(e["tipo"], e["tipo"]),
                             "texto": R.descrever_evento(e)} for e in R.linha_do_tempo(db, self.animal_id)],
                "idade": idade.por_extenso(a["nascimento"]), "categoria": a["categoria"] or "",
                "iatf": [{"nome": i["nome"], "etapas": [(f"D{d}", dia_br(q)) for d, q in i["etapas"]]}
                         for i in M.iatf_do_animal(db, self.animal_id)],
                "manejos": [{"nome": M.titulo(m), "data": dia_br(m["data"]),
                             "texto": M.descrever(m, m["valor"]).partition(" · ")[2]}
                            for m in M.do_animal(db, self.animal_id) if m["tipo"] != M.IATF],
                "fazendas": [{"nome": p["fazenda"], "pasto": p["pasto"] or "", "desde": data_br(p["desde"]),
                              "ate": data_br(p["ate"]) if p["ate"] else ""}
                             for p in R.fazendas_por_onde_passou(db, self.animal_id)],
                "brincos": [{**textos.partes(b["tag"]), "desde": data_br(b["colocado_em"]),
                             "ate": data_br(b["retirado_em"]) if b["retirado_em"] else "", "motivo": "  ·  ".join(p for p in (b["motivo"], self._temperatura(b["tag"])) if p)}
                            for b in R.brincos_do_animal(db, self.animal_id)]}

    def _temperatura(self, tag):
        t = self.db.ultima_temperatura(tag)
        return f"última temperatura {textos.temperatura(t['temperatura'])}, em {data_br(t['lido_em'])}" if t else ""

    @acao
    def salvar(self, **campos):
        """Devolve o que mudou; cada correção fica anotada na linha do tempo."""
        mudou = R.corrigir_animal(self.db, self.animal_id, **campos)
        self.app.avisar(f"{textos.plural(len(mudou), 'dado corrigido', 'dados corrigidos')}" if mudou else "Nada foi alterado",
                        textos.OK if mudou else textos.NOVO)
        return mudou

    @acao
    def dar_baixa(self, situacao, data="", motivo=""):
        """Morte, venda ou desaparecimento; "rebanho" desfaz."""
        R.mudar_situacao(self.db, self.animal_id, situacao, M.ler_data(data), motivo)
        self.app.avisar("O animal voltou ao rebanho" if situacao == "rebanho" else "Baixa gravada")


class CompletarPerfis(Janela):
    """Categoria, sexo e nascimento de vários animais de uma vez. Campo vazio não muda nada."""
    tipo = "completar"

    def __init__(self, app, ids):
        super().__init__(app)
        self.ids = ids

    def dados(self):
        return {"total": len(self.ids), "sexos": list(R.SEXOS.items()), "categorias": R.CATEGORIAS,
                "racas": R.valores_usados(self.db, "raca")}

    @acao
    def salvar(self, **campos):
        novos = {c: v for c, v in campos.items() if c in ("categoria", "sexo", "nascimento", "raca") and (v or "").strip()}
        if not novos:
            raise Recado("Preencha ao menos um campo.")
        with self.db.transacao():               # todos, ou nenhum
            for animal_id in self.ids:
                try:
                    R.corrigir_animal(self.db, animal_id, **novos)
                except R.ErroRebanho as e:
                    raise Recado(f"Animal nº {animal_id}: {e} Nada foi alterado.") from e
        self.fechar()
        self.app.avisar(textos.plural(len(self.ids), "perfil completado", "perfis completados"))


class ManejosFeitos(Janela):
    """Os manejos já lançados; de cada um, dá para ver os animais e continuar."""
    tipo = "manejos"

    def dados(self):
        # O que foi feito junto (vacinas e pesagem do mesmo dia de curral) é um manejo só, numa linha.
        trabalhos = {}
        for m in M.listar(self.db):
            trabalhos.setdefault(m["lote"] or f"só {m['id']}", []).append(m)
        linhas, nao_continuam = [], []
        for juntos in trabalhos.values():
            juntos.sort(key=lambda m: m["id"])
            m = juntos[0]
            if not all(M.pode_continuar(self.db, x) for x in juntos):
                nao_continuam.append(m["id"])
            if len(juntos) == 1:
                animais, detalhe = m["animais"], M.descrever(m).partition(" · ")[2]
            else:
                animais, detalhe = len(M.animais_do_trabalho(self.db, juntos)), f"{len(juntos)} manejos feitos juntos"
            nomes = list(dict.fromkeys(M.titulo(x) for x in juntos if x["tipo"] != M.TROCA or len(juntos) == 1))
            linhas.append((m["id"], (dia_br(m["data"]), " + ".join(nomes or [M.titulo(m)]), animais, m["fazenda"], detalhe), ""))
        return {"nao_continuam": nao_continuam, "tabela": tabela(("Data", "Manejo", "Animais", "Fazenda", "Detalhe"), linhas)}

    @acao
    def ver(self, manejo_id):
        m = M.manejo(self.db, manejo_id)
        juntos = m is not None and len(M.do_trabalho(self.db, m)) > 1
        self.app.abrir_janela(AnimaisDoManejo(self.app, manejo_id, do_trabalho=juntos))

    @acao
    def continuar(self, manejo_id):
        self.app.paginas["manejo"].continuar(manejo_id)


class AnimaisDoManejo(Janela):
    """Quem passou num manejo e, numa etapa de IATF, quem falta."""
    tipo = "animais_do_manejo"

    def __init__(self, app, manejo_id, lista="feitos", do_trabalho=False):
        """do_trabalho: junta os animais de todos os manejos feitos com este, cada um uma vez."""
        super().__init__(app)
        self.manejo_id = manejo_id
        self.do_trabalho = do_trabalho
        self.lista = lista

    def dados(self):
        m = M.manejo(self.db, self.manejo_id)
        if m is None:                           # o último animal foi apagado, e o manejo foi junto
            return {"titulo": "Manejo apagado", "lista": "feitos", "listas": [], "tabela": tabela(("",), [])}
        if self.do_trabalho:
            return self._do_trabalho(M.do_trabalho(self.db, m))
        feitos, faltam = M.itens(self.db, m["id"]), M.faltando(self.db, m["id"])
        listas = [("feitos", "Feitos", len(feitos))]
        if m["tipo"] == M.IATF and m["dia"]:
            listas.append(("faltando", "Faltando", len(faltam)))
        linhas = [(i["id"], i) for i in feitos] if self.lista == "feitos" else [(a["id"], a) for a in faltam]
        return {"titulo": f"{M.titulo(m)}, {dia_br(m['data'])}", "lista": self.lista, "listas": listas,
                "tabela": tabela(("Animal", "Categoria", "Lote", "Chip"), [
                    (id_, (textos.partes_do_animal(a), a["categoria"], a["lote"], ID.formatar(a["chip"]) if a["chip"] else ""),
                     "") for id_, a in linhas])}

    def _do_trabalho(self, manejos):
        linhas = [(a["animal"]["animal_id"], (
            textos.partes_do_animal(a["animal"]),
            " + ".join(M.valor_por_extenso(m["tipo"], a["itens"][m["id"]]["valor"]) or M.titulo(m) for m in manejos if m["id"] in a["itens"]),
            a["animal"]["categoria"]), "") for a in M.animais_do_trabalho(self.db, manejos)]
        return {"titulo": textos.plural(len(linhas), "animal", "animais"), "lista": "feitos", "listas": [],
                "tabela": tabela(("Animal", "O que recebeu", "Categoria"), linhas)}

    @acao
    def ver(self, lista):
        self.lista = lista

    @acao
    def ficha(self, linha):
        if self.lista == "feitos" and not self.do_trabalho:
            linha = next((i["animal_id"] for i in M.itens(self.db, self.manejo_id) if i["id"] == linha), None)
        if linha:
            self.app.abrir_ficha(linha)

    @acao
    def apagar(self, linha):
        self.app.paginas["manejo"].apagar(**{"animal_id" if self.do_trabalho else "item_id": linha})


class ConfrontoComFertili(Janela):
    """O que não bate entre este banco e a lista de Bovinos exportada do Fertili. Nada muda sozinho."""
    tipo = "confronto"
    LISTAS = ((fertili.DIFERENTE, "Diferentes"), (fertili.SO_LA, "Só no Fertili"), (fertili.SO_AQUI, "Só aqui"),
              (fertili.REPETIDO, "Repetidos"))

    def __init__(self, app, arquivo, de_la, fazenda_id=None):
        super().__init__(app)
        self.arquivo, self.de_la, self.fazenda_id = arquivo, de_la, fazenda_id
        self.lista = None
        self._comparar()

    def _comparar(self):
        self.diferencas, self.numeros = fertili.confrontar(self.db, self.de_la, self.fazenda_id)
        if self.lista is None:                      # abre na primeira lista que tem algo
            tipos = {d["tipo"] for d in self.diferencas}
            self.lista = next((t for t, _nome in self.LISTAS if t in tipos), fertili.DIFERENTE)

    def dados(self):
        quantos = {t: sum(1 for d in self.diferencas if d["tipo"] == t) for t, _nome in self.LISTAS}
        return {"arquivo": self.arquivo, "no_fertili": len(self.de_la), "lista": self.lista,
                "listas": [(t, nome, quantos[t]) for t, nome in self.LISTAS], "a_guardar": len(self.numeros),
                "fazendas": opcoes_de_fazenda(self.db), "fazenda_id": self.fazenda_id,
                "tabela": tabela(("Número", "O que não bate", "Chip"), [
                    (n, (d["numero"], d["texto"], ID.formatar(d["chip"]) if len(d["chip"]) == 15 else d["chip"]), "")
                    for n, d in enumerate(self.diferencas) if d["tipo"] == self.lista])}

    @acao
    def ver(self, lista):
        self.lista = lista

    @acao
    def fazenda(self, fazenda_id=None):
        self.fazenda_id = fazenda_id
        self._comparar()

    @acao
    def ficha(self, linha):
        if self.diferencas[linha]["animal_id"]:
            self.app.abrir_ficha(self.diferencas[linha]["animal_id"])

    @acao
    def guardar(self):
        n = fertili.guardar_numeros(self.db, self.numeros)
        self._comparar()
        self.app.avisar(textos.plural(n, "número guardado no perfil", "números guardados nos perfis"))


class LancarNoFertili(Janela):
    """Os manejos que faltam lançar lá, cada um pronto para copiar e colar. Quem cola e salva é o usuário."""
    tipo = "lancar_fertili"

    def __init__(self, app):
        super().__init__(app)
        self.lista = "pendentes"

    def dados(self):
        pendentes, lancados = fertili.pendentes(self.db), fertili.lancados(self.db)
        blocos = pendentes if self.lista == "pendentes" else lancados
        linhas = []
        for b in blocos:
            m = M.manejo(self.db, b["id"])
            falta = "" if self.lista == "lancados" else ", ".join(p for p in (
                "lançar à mão" if not b["tela"] else "", f"{b['sem_numero']} sem número" if b["sem_numero"] else "",
                f"{b['repetidos']} com número repetido" if b["repetidos"] else "") if p)
            linhas.append((b["id"], (dia_br(m["data"]), M.titulo(m), b["tela"] or "", len(b["itens"]), falta), ""))
        return {"lista": self.lista, "tabela": tabela(("Data", "Manejo", "Tela no Fertili", "Animais", "Atenção"), linhas),
                "listas": [("pendentes", "A lançar", len(pendentes)), ("lancados", "Lançados", len(lancados))],
                "colar": {b["id"]: fertili.para_colar(b["linhas"]) for b in pendentes if b["linhas"]}
                if self.lista == "pendentes" else {}}

    def _bloco(self, manejo_id):
        blocos = fertili.pendentes(self.db) if self.lista == "pendentes" else fertili.lancados(self.db)
        bloco = next((b for b in blocos if b["id"] == manejo_id), None)
        if bloco is None or not bloco["itens"]:
            raise Recado("Nenhum animal deste manejo está pronto para lançar.")
        return bloco

    @acao
    def ver(self, lista):
        self.lista = lista

    @acao
    def animais(self, manejo_id):
        self.app.abrir_janela(AnimaisDoManejo(self.app, manejo_id))

    @acao
    def planilha(self, manejo_id, caminho):
        b = self._bloco(manejo_id)
        exportar_csv(caminho, fertili.COLUNAS_DA_TELA[b["tela"]], b["linhas"])
        self.app.avisar("Planilha salva")

    @acao
    def marcar(self, manejo_id, lancado=True):
        b = self._bloco(manejo_id)
        fertili.marcar_lancados(self.db, b["itens"], lancado)
        n = textos.plural(len(b["itens"]), "animal", "animais")
        self.app.avisar(f"{n} em Lançados" if lancado else f"{n} de volta em A lançar")


class ListaDaContagem(Janela):
    tipo = "lista_contagem"

    def __init__(self, app, lista):
        super().__init__(app)
        self.lista = lista

    def dados(self):
        pagina = self.app.paginas["contagem"]
        if pagina.contagem_id is None:
            return {"lista": self.lista, "listas": [], "de_fora": 0, "onde": "", "tabela": tabela(("",), [])}
        d = pagina.dados()
        colunas, linhas = pagina.tabela_da_lista(self.lista)
        return {"lista": self.lista, "listas": d["listas"], "onde": d["onde"],
                "de_fora": C.resumo(self.db, pagina.contagem_id)["de_fora"], "tabela": tabela(colunas, linhas)}

    @acao
    def ver(self, lista):
        self.lista = lista

    @acao
    def ficha(self, linha):
        animal_id = linha
        if self.lista != "faltando":
            itens = C.itens(self.db, self.app.paginas["contagem"].contagem_id)
            animal_id = next((i["animal_id"] for i in itens if i["id"] == linha), None)
        if animal_id:
            self.app.abrir_ficha(animal_id)

    @acao
    def apagar(self, linha):
        self.app.paginas["contagem"].apagar(linha)

    @acao
    def trazer(self):
        return self.app.paginas["contagem"].trazer_de_fora()


class ContagensAnteriores(Janela):
    tipo = "contagens"

    def dados(self):
        return {"tabela": tabela(("Início", "Nome", "Fazenda", "Lote", "Contados", "Faltando", "De fora"), [
            (c["id"], (data_br(c["inicio"]), c["nome"], c["fazenda"], c["lote"],
                       f"{c['contados'] or 0} de {c['esperados'] or 0}" if c["fim"] else "em andamento",
                       c["faltando"] or "", c["de_fora"] or ""), "")
            for c in C.listar(self.db)])}

    @acao
    def relatorio(self, contagem_id):
        emissao.gerar_contagem(self.app, contagem_id, abrir_depois=True)


# ======================= venda =======================
class CombinadoDaVenda(Janela):
    """Comprador, documento, data e preço da venda aberta."""
    tipo = "combinado"

    def dados(self):
        v, config = V.aberta(self.db), self.app.config
        if v is None:
            return {"fechada": True}
        preco = PRECO.abrir(v["preco"])
        return {"comprador": v["comprador"], "documento": v["documento"], "data": dia_br(v["data"]), "observacao": v["observacao"],
                "tipo": preco.tipo if preco else config.get("venda_tipo", PRECO.ARROBA), "tipos": list(PRECO.NOMES.items()),
                "preco": PRECO.reais(preco.centavos).removeprefix("R$ ") if preco else "",
                "rendimento": PRECO.guardar(preco).rpartition(":")[2] if preco and preco.rendimento is not None
                else config.get("venda_rendimento", PRECO.RENDIMENTO_PADRAO), "compradores": V.compradores(self.db)}

    @acao
    def salvar(self, tipo, preco="", rendimento="", data="", **campos):
        from inventario.interface.paginas.venda import ler_preco      # aqui dentro: a página usa este módulo
        combinado = ler_preco(tipo, preco, rendimento)
        V.alterar(self.db, V.aberta(self.db)["id"], combinado, data, **campos)
        self.app.paginas["venda"].lembrar_preco(combinado)
        self.fechar()
        self.app.avisar("Combinado gravado. Vale para todos os animais desta venda.")


class AnimaisDaVenda(Janela):
    tipo = "animais_da_venda"

    def __init__(self, app, venda_id):
        super().__init__(app)
        self.venda_id = venda_id

    def dados(self):
        v = V.venda(self.db, self.venda_id)
        if v is None:
            return {"titulo": "Venda cancelada", "aberta": False, "tabela": tabela(("",), [])}
        preco = PRECO.abrir(v["preco"])
        linhas = []
        for i in V.itens(self.db, self.venda_id):
            valor = V.valor_do_item(preco, i)
            linhas.append((i["id"], (textos.partes_do_animal(i), i["kg"] or "sem peso", PRECO.reais(valor) if valor is not None else "",
                                     i["categoria"], i["lote"], data_br(i["passou_em"])[11:]), "" if i["kg"] else "repetido"))
        return {"titulo": textos.plural(len(linhas), "animal na venda", "animais na venda"), "aberta": not v["fim"],
                "tabela": tabela(("Animal", "Peso (kg)", "Valor", "Categoria", "Lote", "Hora"), linhas)}

    @acao
    def ficha(self, linha):
        i = V.item(self.db, linha)
        if i is not None:
            self.app.abrir_ficha(i["animal_id"])

    @acao
    def corrigir_peso(self, linha, peso):
        self.app.paginas["venda"].digitar_peso(peso, linha)

    @acao
    def tirar(self, linha):
        self.app.paginas["venda"].apagar(linha)


class PesosDaPesagem(Janela):
    tipo = "pesos"

    def __init__(self, app, pesagem_id):
        super().__init__(app)
        self.pesagem_id = pesagem_id

    def dados(self):
        from inventario.interface.paginas.pesar import titulo
        p, r = PS.pesagem(self.db, self.pesagem_id), PS.resumo(self.db, self.pesagem_id)
        linhas = [(i["id"], (i["numero"], i["kg"], i["pesado_em"][11:16], "balança" if i["da_balanca"] else "digitado"), "")
                  for i in PS.itens(self.db, self.pesagem_id)]
        return {"titulo": titulo(p), "tabela": tabela(("Animal", "Peso (kg)", "Hora", "De onde veio"), linhas),
                "resumo": f"{textos.plural(r['animais'], 'animal', 'animais')}  ·  {textos.em_kg(r['kg'])} kg  ·  média de {textos.em_kg(r['media'])} kg"
                          f"  ·  de {textos.em_kg(r['leve'])} a {textos.em_kg(r['pesado'])} kg" if r["animais"] else "Nenhum animal pesado"}


class PesagensFeitas(Janela):
    """As pesagens de animais sem número, daqui e do celular."""
    tipo = "pesagens"

    def dados(self):
        from inventario.interface.paginas.pesar import titulo
        linhas, abertas = [], []
        for p in PS.listar(self.db):
            r = PS.resumo(self.db, p["id"])
            linhas.append((p["id"], (dia_br(p["inicio"][:10]), titulo(p), r["animais"], textos.em_kg(r["kg"]),
                                     textos.em_kg(r["media"]) if r["animais"] else "", "" if p["fim"] else "em andamento"), ""))
            if not p["fim"]:
                abertas.append(p["id"])
        return {"tabela": tabela(("Data", "Pesagem", "Animais", "Peso (kg)", "Média (kg)", "Situação"), linhas), "abertas": abertas}

    @acao
    def ver(self, pesagem_id):
        self.app.abrir_janela(PesosDaPesagem(self.app, pesagem_id))

    @acao
    def planilha(self, pesagem_id, caminho):
        p = PS.pesagem(self.db, pesagem_id)
        exportar_csv(caminho, ("data", "pesagem", "animal", "peso kg", "hora", "origem"),
                     [(dia_br(p["inicio"][:10]), p["nome"], i["numero"], i["kg"], i["pesado_em"][11:16],
                       "balança" if i["da_balanca"] else "digitado") for i in reversed(PS.itens(self.db, pesagem_id))])
        self.app.avisar("Planilha salva")

    @acao
    def continuar(self, pesagem_id):
        PS.reabrir(self.db, pesagem_id)
        self.app.abrir("pesar")

    @acao
    def apagar(self, pesagem_id):
        PS.apagar(self.db, pesagem_id)


class VendasFeitas(Janela):
    tipo = "vendas"

    def dados(self):
        linhas = []
        for v in V.listar(self.db):
            r = V.resumo(self.db, v["id"])
            linhas.append((v["id"], (dia_br(v["data"]), v["comprador"] or "sem comprador", r["animais"], textos.em_kg(r["kg"]),
                                     PRECO.reais(r["valor"]) if r["valor"] is not None else "", v["fazenda"],
                                     "" if v["fim"] else "em andamento"), ""))
        return {"tabela": tabela(("Data", "Comprador", "Animais", "Peso (kg)", "Valor", "Fazenda", "Situação"), linhas),
                "abertas": [v["id"] for v in V.listar(self.db) if not v["fim"]]}

    @acao
    def ver(self, venda_id):
        self.app.abrir_janela(AnimaisDaVenda(self.app, venda_id))

    @acao
    def relatorio(self, venda_id):
        emissao.gerar_venda(self.app, venda_id, abrir_depois=True)

    @acao
    def planilha(self, venda_id, caminho):
        from inventario.interface.paginas.venda import linhas_da_planilha
        exportar_csv(caminho, ("data", "comprador", "documento", "fazenda", "brinco numerado", "chip", "marca de fogo", "categoria",
                               "peso kg", "valor", "preço"), list(linhas_da_planilha(self.db, venda_id)))
        self.app.avisar("Planilha salva")

    @acao
    def reabrir(self, venda_id):
        self.app.paginas["venda"].continuar(venda_id)
