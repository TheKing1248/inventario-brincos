"""Acesso ao banco SQLite: gravar e consultar brincos, sessões e leituras; backup e restauração.

Este módulo só guarda e busca dados. As regras de cada modo (o que uma leitura faz com o
estoque) ficam em inventario/estoque.py.

Transações: cada método de escrita grava sozinho, a menos que esteja dentro de
`with banco.transacao():`. Aí tudo é gravado junto no fim, ou nada é gravado se der erro.
"""

import contextlib
import logging
import os
import re
import sqlite3
from datetime import datetime

from inventario import identificacao
from inventario.armazenamento import integridade
from inventario.armazenamento.esquema import aplicar_esquema
from inventario.arquivos import mesmo_arquivo, so_para_o_dono
from inventario.estoque import APLICADO_NO_ANIMAL, STATUS

log = logging.getLogger("inventario.sql")

CAMPOS_BRINCO = ("tipo", "cor", "numero_visual", "descricao", "lote", "local", "status", "observacao")

PREFIXO_BACKUP_MANUAL = "inventario_backup_"
PREFIXO_BACKUP_AUTOMATICO = "inventario_auto_"
# só arquivos com este formato exato entram na rotação dos backups automáticos
_NOME_BACKUP_AUTO = re.compile(r"^inventario_auto_(\d{4}-\d{2}-\d{2}_\d{6})(?:_(\d+))?\.db$")


def agora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def contendo(texto):
    """O padrão do LIKE para "contém este texto". Usar com ESCAPE '\\': % e _ digitados valem como letras."""
    return "%" + re.sub(r"([\\%_])", r"\\\1", texto) + "%"


def _copiar_banco(fonte, destino):
    """Copia um banco aberto para um arquivo novo, que só o dono lê e que abre até em pasta só de leitura.
    Se falhar no meio (disco cheio), não deixa arquivo pela metade."""
    alvo = sqlite3.connect(destino)
    try:
        fonte.backup(alvo)
        alvo.execute("PRAGMA journal_mode=DELETE")
    except BaseException:
        alvo.close()
        os.remove(destino)
        raise
    alvo.close()
    so_para_o_dono(destino)


def substituir_por_backup(caminho_banco, origem):
    """Troca um banco que não abre por um backup. O banco tem de estar fechado.

    O backup é verificado antes; os arquivos atuais (banco, -wal, -shm e selo) não são apagados:
    vão para a pasta 'banco_com_defeito_<data>' ao lado do banco. Devolve essa pasta.
    """
    if mesmo_arquivo(origem, caminho_banco):
        raise RuntimeError("Esse é o próprio banco em uso. Escolha um arquivo de backup.")
    resultado = integridade.verificar_arquivo(origem)
    if resultado["estrutura"]:
        raise RuntimeError("O arquivo escolhido não é um backup válido: " + "; ".join(resultado["estrutura"]))
    novo = caminho_banco + ".novo"              # só toma o lugar do banco depois de copiado por inteiro
    fonte = sqlite3.connect(origem)
    try:
        _copiar_banco(fonte, novo)
    finally:
        fonte.close()
    pasta = os.path.dirname(os.path.abspath(caminho_banco))
    guardados = os.path.join(pasta, f"banco_com_defeito_{datetime.now():%Y-%m-%d_%H%M%S}")
    os.makedirs(guardados)
    for sufixo in ("", "-wal", "-shm", ".selo"):
        if os.path.exists(caminho_banco + sufixo):
            os.replace(caminho_banco + sufixo, os.path.join(guardados, os.path.basename(caminho_banco) + sufixo))
    os.replace(novo, caminho_banco)
    log.warning("Banco substituído pelo backup %s; arquivos anteriores em %s", origem, guardados)
    return guardados


class Banco:
    def __init__(self, caminho):
        self.caminho = caminho
        self.con = sqlite3.connect(caminho)
        try:
            self._preparar()
        except BaseException:
            self.con.close()        # no Windows, um arquivo aberto não pode ser trocado pelo backup
            raise

    def _preparar(self):
        self.con.row_factory = sqlite3.Row
        # compara o que foi digitado com o que está gravado, sem ligar para espaços, traços e maiúsculas
        self.con.create_function("normalizar", 1, identificacao.normalizar_numero, deterministic=True)
        so_para_o_dono(self.caminho)
        self._guardar_copia_antes_de_atualizar()
        # cada comando SQL executado aparece no modo debug
        self.con.set_trace_callback(lambda sql: log.isEnabledFor(logging.DEBUG) and log.debug(sql.strip()))
        log.info("Banco aberto: %s", self.caminho)
        self.con.execute("PRAGMA journal_mode=WAL")
        self._profundidade = 0
        aplicar_esquema(self.con)

    # ------------------------- transações -------------------------
    @contextlib.contextmanager
    def transacao(self):
        """Agrupa várias escritas: grava tudo no fim ou desfaz tudo se houver erro."""
        self._profundidade += 1
        try:
            yield self
        except BaseException:
            self._profundidade -= 1
            if self._profundidade == 0:
                self.con.rollback()
                log.warning("Transação desfeita por erro")
            raise
        self._profundidade -= 1
        self._gravar()

    def _gravar(self):
        """Confirma a escrita, se não estiver dentro de transacao(). Se falhar (disco cheio), desfaz: o que
        ficasse pendente entraria sem aviso na próxima gravação."""
        if self._profundidade:
            return
        try:
            self.con.commit()
        except BaseException:
            self.con.rollback()
            log.exception("A gravação falhou e foi desfeita")
            raise

    def _guardar_copia_antes_de_atualizar(self):
        """Um banco de uma versão anterior ganha tabelas novas ao ser aberto. Antes disso, guarda uma cópia
        dele ao lado, uma única vez: <banco>.antes-do-rebanho (veio só com o estoque) ou .antes-do-manejo."""
        tabelas = {r[0] for r in self.con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        copia = self.caminho + (".antes-do-manejo" if "animais" in tabelas else ".antes-do-rebanho")
        if "brincos" not in tabelas or "manejos" in tabelas or os.path.exists(copia):
            return
        _copiar_banco(self.con, copia)
        log.warning("Banco da versão anterior: cópia guardada em %s antes de criar as tabelas novas", copia)

    # ------------------------- brincos -------------------------
    def brinco(self, tag):
        return self.con.execute("SELECT * FROM brincos WHERE tag=?", (tag,)).fetchone()

    def salvar_brinco(self, tag, pelo_rebanho=False, **campos):
        """Cadastra ou altera um brinco.

        A situação "aplicado" (brinco num animal) só é posta e tirada pelo módulo Rebanho
        (pelo_rebanho=True). Vinda de qualquer outro lugar (ficha do brinco, planilha importada,
        modos do estoque), uma mudança de situação que mexeria nesse vínculo é ignorada."""
        dados = {k: (campos.get(k) or "").strip() for k in CAMPOS_BRINCO if k in campos}
        existente = self.brinco(tag)
        if "status" in dados:
            dados["status"] = dados["status"].lower() or "ativo"
            if dados["status"] not in STATUS:
                raise ValueError(f"situação inválida: {dados['status']!r}")
            if not pelo_rebanho:
                if APLICADO_NO_ANIMAL in (dados["status"], existente["status"] if existente else None):
                    del dados["status"]
        if existente:
            if dados:
                mudou = dados.get("status", existente["status"]) != existente["status"]
                dados["situacao_em"] = agora() if mudou else existente["situacao_em"] or existente["atualizado_em"]
                sets = ", ".join(f"{k}=?" for k in dados)
                self.con.execute(f"UPDATE brincos SET {sets}, atualizado_em=? WHERE tag=?",
                                 (*dados.values(), agora(), tag))
        else:
            # tipo, cor e número visual vêm da própria chave (ver identificacao.py)
            dados = {**{k: v for k, v in identificacao.campos_do_tipo(tag).items() if not dados.get(k)}, **dados}
            dados.setdefault("status", "ativo")
            cols = ", ".join(dados)
            marcas = ", ".join("?" for _ in dados)
            self.con.execute(
                f"INSERT INTO brincos (tag, {cols}, criado_em, atualizado_em) VALUES (?, {marcas}, ?, ?)",
                (tag, *dados.values(), agora(), agora()))
        self._gravar()

    def excluir_brinco(self, tag):
        b = self.brinco(tag)
        if b is not None and b["status"] == APLICADO_NO_ANIMAL:
            raise ValueError("o brinco está num animal do rebanho e não pode ser excluído")
        self.con.execute("DELETE FROM brincos WHERE tag=?", (tag,))
        self._gravar()

    def excluir_brincos(self, tags):
        """Exclui vários brincos do cadastro de uma vez: ou saem todos, ou nenhum.

        Brinco que está num animal não é excluído. Devolve quantos foram excluídos."""
        livres = [t for t in tags if (self.brinco(t) or {"status": ""})["status"] != APLICADO_NO_ANIMAL]
        with self.transacao():
            for tag in livres:
                self.excluir_brinco(tag)
        return len(livres)

    def listar_brincos(self, busca="", tipo=""):
        """Brincos que contêm o texto buscado; tipo='' traz os dois tipos."""
        texto = contendo(busca.strip())             # "Lote 1" como está escrito
        numero = contendo(busca.replace(" ", ""))   # "901 0250…" sem o espaço da tela
        return self.con.execute(
            """SELECT b.*, (SELECT MAX(lido_em) FROM leituras l WHERE l.tag=b.tag) AS ultima_leitura
               FROM brincos b
               WHERE (b.tag LIKE ? ESCAPE '\\' OR REPLACE(b.numero_visual,' ','') LIKE ? ESCAPE '\\'
                      OR b.descricao LIKE ? ESCAPE '\\' OR b.lote LIKE ? ESCAPE '\\' OR b.local LIKE ? ESCAPE '\\'
                      OR b.cor LIKE ? ESCAPE '\\')
                     AND (?='' OR b.tipo=?)
               ORDER BY b.tipo, b.cor, b.tag""", (numero, numero, texto, texto, texto, texto, tipo, tipo)).fetchall()

    def lotes_e_locais(self):
        lotes = [r[0] for r in self.con.execute(
            "SELECT DISTINCT lote FROM brincos WHERE lote<>'' ORDER BY lote")]
        locais = [r[0] for r in self.con.execute(
            "SELECT DISTINCT local FROM brincos WHERE local<>'' ORDER BY local")]
        return lotes, locais

    def em_estoque(self):
        return self.con.execute("SELECT COUNT(*) FROM brincos WHERE status='ativo'").fetchone()[0]

    # ------------------------- sessões -------------------------

    def nova_sessao(self, nome, local="", modo="conferencia"):
        cur = self.con.execute("INSERT INTO sessoes (nome, modo, local, inicio) VALUES (?, ?, ?, ?)",
                               (nome.strip(), modo, local.strip(), agora()))
        self._gravar()
        return cur.lastrowid

    def fechar_sessao(self, sessao_id):
        self.con.execute("UPDATE sessoes SET fim=? WHERE id=? AND fim IS NULL", (agora(), sessao_id))
        self._gravar()

    def reabrir_sessao(self, sessao_id):
        self.con.execute("UPDATE sessoes SET fim=NULL WHERE id=?", (sessao_id,))
        self._gravar()

    def registrar_interrupcao(self, sessao_id):
        self.con.execute("UPDATE sessoes SET interrupcoes=COALESCE(interrupcoes, 0)+1 WHERE id=?", (sessao_id,))
        self._gravar()

    def sessao(self, sessao_id):
        return self.con.execute("SELECT * FROM sessoes WHERE id=?", (sessao_id,)).fetchone()

    def sessao_aberta(self):
        return self.con.execute(
            "SELECT * FROM sessoes WHERE fim IS NULL ORDER BY id DESC LIMIT 1").fetchone()

    def listar_sessoes(self):
        return self.con.execute(
            """SELECT s.*, COUNT(DISTINCT l.tag) AS animais, COUNT(l.id) AS leituras
               FROM sessoes s LEFT JOIN leituras l ON l.sessao_id=s.id
               GROUP BY s.id ORDER BY s.id DESC""").fetchall()

    # ------------------------- leituras -------------------------
    def ja_lido_na_sessao(self, sessao_id, tag):
        return sessao_id is not None and self.con.execute(
            "SELECT 1 FROM leituras WHERE sessao_id=? AND tag=? LIMIT 1", (sessao_id, tag)).fetchone() is not None

    def inserir_leitura(self, sessao_id, tag, tipo_chip="", bruto="", repetida=False, resultado=""):
        self.con.execute(
            """INSERT INTO leituras (sessao_id, tag, tipo_chip, lido_em, bruto, repetida, resultado)
               VALUES (?,?,?,?,?,?,?)""",
            (sessao_id, tag, tipo_chip, agora(), bruto, int(repetida), resultado))
        self._gravar()

    def inserir_temperatura(self, tag, temperatura):
        self.con.execute("INSERT INTO temperaturas (tag, temperatura, lido_em) VALUES (?,?,?)",
                         (tag, temperatura, agora()))
        self._gravar()

    def ultima_temperatura(self, tag):
        return self.con.execute("SELECT temperatura, lido_em FROM temperaturas WHERE tag=? ORDER BY id DESC LIMIT 1",
                                (tag,)).fetchone()

    def ultima_leitura_id(self, sessao_id, tag):
        linha = self.con.execute("SELECT MAX(id) FROM leituras WHERE sessao_id=? AND tag=?",
                                 (sessao_id, tag)).fetchone()
        return linha[0] if linha else None

    def desfazer_leituras(self, ids, tag, anterior):
        """Apaga leituras e devolve o brinco ao que era antes da primeira delas.

        anterior: a linha do brinco antes da leitura (dict), ou None se ele não existia; nesse caso
        o brinco sai do cadastro. Tudo numa transação: ou desfaz tudo, ou nada."""
        with self.transacao():
            for leitura_id in ids:
                self.con.execute("DELETE FROM leituras WHERE id=?", (leitura_id,))
            atual = self.brinco(tag)
            if atual is not None and atual["status"] == APLICADO_NO_ANIMAL:
                pass        # nesse meio-tempo o brinco foi posto num animal: o cadastro dele fica como está
            elif anterior is None:
                self.con.execute("DELETE FROM brincos WHERE tag=?", (tag,))
            else:
                fora = {"id", "tag"}
                if anterior["status"] == APLICADO_NO_ANIMAL:    # o animal foi apagado nesse meio-tempo
                    fora.add("status")
                colunas = [c for c in anterior if c not in fora]
                self.con.execute(f"UPDATE brincos SET {', '.join(c + '=?' for c in colunas)} WHERE tag=?",
                                 (*(anterior[c] for c in colunas), tag))

    def leituras_sessao(self, sessao_id):
        """Uma linha por brinco lido na sessão, a leitura mais recente primeiro."""
        return self.con.execute(
            """SELECT l.tag, MIN(l.lido_em) AS primeira, MAX(l.lido_em) AS ultima, COUNT(*) AS vezes,
                      MAX(l.tipo_chip) AS tipo_chip,
                      (SELECT x.resultado FROM leituras x WHERE x.sessao_id=l.sessao_id AND x.tag=l.tag
                       ORDER BY x.resultado='ja_lido', x.id DESC LIMIT 1) AS resultado,
                      b.numero_visual, b.descricao, b.lote, b.local, b.status, b.id AS cadastrado
               FROM leituras l LEFT JOIN brincos b ON b.tag=l.tag
               WHERE l.sessao_id=?
               GROUP BY l.tag ORDER BY MAX(l.id) DESC""", (sessao_id,)).fetchall()

    def conciliacao(self, sessao_id, lote="", local="", tipo=""):
        """Compara o cadastro (ativos, filtrados por lote/local/tipo) com o que foi lido na sessão."""
        filtro, params = "b.status='ativo'", []
        if tipo:
            filtro += " AND b.tipo=?"
            params.append(tipo)
        if lote:
            filtro += " AND b.lote=?"
            params.append(lote)
        if local:
            filtro += " AND b.local=?"
            params.append(local)
        lidas = "SELECT DISTINCT tag FROM leituras WHERE sessao_id=?"
        encontrados = self.con.execute(
            f"SELECT b.* FROM brincos b WHERE {filtro} AND b.tag IN ({lidas}) ORDER BY b.tag",
            (*params, sessao_id)).fetchall()
        faltantes = self.con.execute(
            f"""SELECT b.*, (SELECT MAX(lido_em) FROM leituras l WHERE l.tag=b.tag) AS ultima_leitura
                FROM brincos b WHERE {filtro} AND b.tag NOT IN ({lidas}) ORDER BY b.tag""",
            (*params, sessao_id)).fetchall()
        nao_cadastrados = self.con.execute(
            f"""SELECT tag, MIN(lido_em) AS primeira FROM leituras
                WHERE sessao_id=? AND tag NOT IN (SELECT tag FROM brincos) GROUP BY tag ORDER BY tag""",
            (sessao_id,)).fetchall()
        # brincos lidos que existem no cadastro mas estão fora do filtro ou inativos
        fora_do_filtro = self.con.execute(
            f"""SELECT b.* FROM brincos b WHERE b.tag IN ({lidas}) AND NOT ({filtro}) ORDER BY b.tag""",
            (sessao_id, *params)).fetchall()
        return encontrados, faltantes, nao_cadastrados, fora_do_filtro

    def lidos_fora_do_estoque(self, sessao_id):
        """Brincos lidos na sessão que não estão no estoque: sem cadastro ou com situação diferente de ativo."""
        return self.con.execute(
            """SELECT l.tag, b.status, b.numero_visual, b.descricao, b.lote, b.local
               FROM leituras l LEFT JOIN brincos b ON b.tag=l.tag
               WHERE l.sessao_id=? AND (b.id IS NULL OR b.status<>'ativo')
               GROUP BY l.tag ORDER BY MIN(l.id)""", (sessao_id,)).fetchall()

    # ------------------------- backup e restauração -------------------------
    def backup(self, pasta, manter=None, automatico=False):
        """Copia o banco para a pasta (seguro mesmo com o programa aberto) e verifica a cópia.

        Devolve (caminho_criado, problemas_de_consistencia). Se a cópia tiver defeito de estrutura,
        ela é apagada e um erro é levantado. Inconsistências de regras não impedem o backup
        (justamente quando há problema é que o backup é mais útil): só são devolvidas como aviso.

        automatico=True usa um nome próprio e, com manter=N, apaga os backups automáticos mais
        antigos, deixando os N mais recentes. Backups manuais nunca são apagados.
        """
        os.makedirs(pasta, exist_ok=True)
        prefixo = PREFIXO_BACKUP_AUTOMATICO if automatico else PREFIXO_BACKUP_MANUAL
        base = os.path.join(pasta, f"{prefixo}{datetime.now():%Y-%m-%d_%H%M%S}")
        destino, n = base + ".db", 1
        while os.path.exists(destino):          # dois backups no mesmo segundo
            destino, n = f"{base}_{n}.db", n + 1
        log.info("Backup do banco para %s", destino)
        _copiar_banco(self.con, destino)
        resultado = integridade.verificar_arquivo(destino)
        if resultado["estrutura"]:
            os.remove(destino)
            raise RuntimeError("A cópia do backup saiu com defeito de estrutura e foi descartada: "
                               + "; ".join(resultado["estrutura"]))
        if resultado["consistencia"]:
            log.warning("Backup feito, mas o banco tem inconsistências: %s", resultado["consistencia"])
        else:
            log.info("Backup verificado: íntegro")
        if automatico and manter:
            self._rotacionar_backups(pasta, manter, destino)
        return destino, resultado["consistencia"]

    @staticmethod
    def _rotacionar_backups(pasta, manter, recem_criado):
        automaticos = []
        for nome in os.listdir(pasta):
            m = _NOME_BACKUP_AUTO.match(nome)
            if m:
                automaticos.append(((m.group(1), int(m.group(2) or 0)), os.path.join(pasta, nome)))
        automaticos.sort(reverse=True)            # mais recentes primeiro, pela data do nome
        for _, caminho in automaticos[manter:]:
            if os.path.abspath(caminho) != os.path.abspath(recem_criado):
                log.info("Apagando backup automático antigo %s", caminho)
                os.remove(caminho)

    def restaurar(self, origem):
        """Substitui todo o conteúdo do banco pelo de um backup, que é verificado antes."""
        resultado = integridade.verificar_arquivo(origem)
        if resultado["estrutura"]:
            raise RuntimeError("O arquivo escolhido não serve: " + "; ".join(resultado["estrutura"]))
        log.warning("Restaurando o banco a partir de %s", origem)
        self.con.commit()
        fonte = sqlite3.connect(origem)
        try:
            fonte.backup(self.con)
        finally:
            fonte.close()
        aplicar_esquema(self.con)                # backups antigos podem não ter as colunas novas
        return resultado

    # ------------------------- integridade -------------------------
    def verificar_integridade(self):
        return integridade.verificar(self.con)

    def selar(self):
        """Grava o hash SHA-256 do arquivo (ver integridade.py)."""
        return integridade.selar(self.con, self.caminho)

    def fechar(self):
        self.con.close()

    def agrupar_brincos(self, coluna, so_em_estoque=False):
        """Quantidade de brincos por valor de uma coluna: [(valor, quantidade), ...]."""
        if coluna not in ("status", "tipo", "lote", "local", "cor"):   # nunca monta SQL com texto livre
            raise ValueError(f"coluna não permitida: {coluna}")
        filtro = "WHERE status='ativo'" if so_em_estoque else ""
        return self.con.execute(
            f"SELECT COALESCE(NULLIF({coluna}, ''), '(sem)') AS valor, COUNT(*) AS n FROM brincos {filtro} "
            f"GROUP BY valor ORDER BY n DESC, valor").fetchall()

    def contagens(self):
        """(brincos cadastrados, leituras gravadas)"""
        return (self.con.execute("SELECT COUNT(*) FROM brincos").fetchone()[0],
                self.con.execute("SELECT COUNT(*) FROM leituras").fetchone()[0])
