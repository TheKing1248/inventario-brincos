"""Verificação de integridade do banco de dados.

Um hash do arquivo, sozinho, não detecta corrupção: o arquivo muda legitimamente a cada leitura
gravada. Por isso a verificação combina três camadas:

1. Estrutura (PRAGMA integrity_check)
   Verificação oficial do SQLite: confere todas as páginas, índices e registros do arquivo.
   É o que realmente detecta um banco corrompido (falha de disco, queda de energia, etc.).

2. Consistência dos dados
   Regras do programa: identificação válida (chip ou visual), situação válida, leitura ligada a uma sessão
   existente, no máximo uma sessão aberta.

3. Selo SHA-256
   Ao fim de cada sessão e ao fechar o programa, o banco é consolidado num único arquivo e o
   hash SHA-256 dele é gravado em inventario.db.selo. Ao abrir o programa, o hash é recalculado:
   se for diferente, o arquivo foi alterado fora do programa (ou o programa não foi fechado
   normalmente). Nesse caso a camada 1 diz se houve dano ou só alteração.
"""

import hashlib
import json
import logging
import os
import sqlite3
from datetime import datetime

from inventario.armazenamento.esquema import MAIS_NOVO, VERSAO_DO_ESQUEMA, aplicar_esquema, versao_do_banco
from inventario.estoque import STATUS
from inventario.identificacao import chave_valida

from inventario.arquivos import gravar_json_atomico

log = logging.getLogger("inventario.sql")

TABELAS_ESSENCIAIS = {"brincos", "sessoes", "leituras"}      # existem desde a primeira versão


def calcular_hash(caminho, bloco=1 << 20):
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for parte in iter(lambda: f.read(bloco), b""):
            h.update(parte)
    return h.hexdigest()


def verificar_estrutura(con):
    """Lista de problemas encontrados pelo SQLite (vazia = íntegro)."""
    try:
        resultado = [r[0] for r in con.execute("PRAGMA integrity_check").fetchall()]
    except sqlite3.DatabaseError as e:          # arquivo ilegível ou que nem é um banco SQLite
        return [f"o arquivo não pôde ser lido como banco de dados ({e})"]
    return [] if resultado == ["ok"] else resultado


def verificar_consistencia(con):
    """Lista de problemas nas regras dos dados (vazia = consistente)."""
    problemas = []
    # a mesma regra de identificação usada no programa, disponível dentro do SQL
    con.create_function("chave_valida", 1, lambda t: int(chave_valida(t)), deterministic=True)
    marcas = ",".join("?" for _ in STATUS)
    consultas = (
        ("brinco(s) com identificação inválida",
         "SELECT COUNT(*) FROM brincos WHERE NOT chave_valida(tag)", ()),
        ("brinco(s) com tipo que não combina com a identificação",
         "SELECT COUNT(*) FROM brincos WHERE (tipo='visual') <> (tag GLOB 'V-*')", ()),
        ("brinco(s) com situação inválida",
         f"SELECT COUNT(*) FROM brincos WHERE status NOT IN ({marcas})", STATUS),
        ("leitura(s) ligadas a uma sessão que não existe",
         "SELECT COUNT(*) FROM leituras WHERE sessao_id IS NOT NULL "
         "AND sessao_id NOT IN (SELECT id FROM sessoes)", ()),
        ("leitura(s) com identificação de brinco inválida",
         "SELECT COUNT(*) FROM leituras WHERE NOT chave_valida(tag)", ()),
        # ---- módulo Rebanho ----
        ("brinco(s) marcados como aplicados sem estar em nenhum animal",
         "SELECT COUNT(*) FROM brincos WHERE status='aplicado' AND tag NOT IN "
         "(SELECT tag FROM animal_brincos WHERE retirado_em IS NULL)", ()),
        ("brinco(s) que estão num animal mas não constam como aplicados",
         "SELECT COUNT(*) FROM animal_brincos ab WHERE ab.retirado_em IS NULL AND NOT EXISTS "
         "(SELECT 1 FROM brincos b WHERE b.tag=ab.tag AND b.status='aplicado')", ()),
        ("brinco(s) ligados a mais de um animal ao mesmo tempo",
         "SELECT COUNT(*) FROM (SELECT tag FROM animal_brincos WHERE retirado_em IS NULL "
         "GROUP BY tag HAVING COUNT(*) > 1)", ()),
        ("vínculo(s) de brinco com um animal que não existe",
         "SELECT COUNT(*) FROM animal_brincos WHERE animal_id NOT IN (SELECT id FROM animais)", ()),
        ("evento(s) de um animal que não existe",
         "SELECT COUNT(*) FROM eventos_animal WHERE animal_id NOT IN (SELECT id FROM animais)", ()),
        ("leitura(s) de contagem ligadas a uma contagem que não existe",
         "SELECT COUNT(*) FROM contagem_itens WHERE contagem_id NOT IN (SELECT id FROM contagens)", ()),
        ("ponto(s) com coordenadas impossíveis",
         "SELECT COUNT(*) FROM pontos WHERE typeof(latitude)<>'real' OR typeof(longitude)<>'real' "
         "OR ABS(latitude)>90 OR ABS(longitude)>180", ()),
        ("ponto(s) de uma fazenda que não existe",
         "SELECT COUNT(*) FROM pontos WHERE fazenda_id IS NOT NULL AND fazenda_id NOT IN (SELECT id FROM fazendas)", ()),
        ("contagem(ns) de uma fazenda que não existe",
         "SELECT COUNT(*) FROM contagens WHERE fazenda_id NOT IN (SELECT id FROM fazendas)", ()),
        ("contagens abertas ao mesmo tempo além da primeira",
         "SELECT MAX(COUNT(*) - 1, 0) FROM contagens WHERE fim IS NULL", ()),
        ("animal(is) numa venda que não existe",
         "SELECT COUNT(*) FROM venda_animais WHERE venda_id NOT IN (SELECT id FROM vendas)", ()),
        ("venda(s) de um animal que não existe",
         "SELECT COUNT(*) FROM venda_animais WHERE animal_id NOT IN (SELECT id FROM animais)", ()),
        ("peso(s) numa pesagem que não existe",
         "SELECT COUNT(*) FROM pesagem_pesos WHERE pesagem_id NOT IN (SELECT id FROM pesagens)", ()),
        ("pesagens abertas ao mesmo tempo além da primeira",
         "SELECT MAX(COUNT(*) - 1, 0) FROM pesagens WHERE fim IS NULL", ()),
        ("vendas abertas ao mesmo tempo além da primeira",
         "SELECT MAX(COUNT(*) - 1, 0) FROM vendas WHERE fim IS NULL", ()),
        ("animal(is) num manejo que não existe",
         "SELECT COUNT(*) FROM manejo_animais WHERE manejo_id NOT IN (SELECT id FROM manejos)", ()),
        ("manejo(s) de um animal que não existe",
         "SELECT COUNT(*) FROM manejo_animais WHERE animal_id NOT IN (SELECT id FROM animais)", ()),
        ("manejo(s) que não estão na linha do tempo do animal",
         "SELECT COUNT(*) FROM manejo_animais m WHERE NOT EXISTS (SELECT 1 FROM eventos_animal e WHERE e.id=m.evento_id "
         "AND e.animal_id=m.animal_id AND e.manejo_id=m.manejo_id)", ()),
        ("etapa(s) de uma IATF que não existe",
         "SELECT COUNT(*) FROM manejos WHERE tipo='iatf' AND iatf_id IS NOT NULL AND iatf_id NOT IN (SELECT id FROM iatf)", ()),
        ("etapa(s) de IATF sem o protocolo ou sem o dia",
         "SELECT COUNT(*) FROM manejos WHERE tipo='iatf' AND (iatf_id IS NULL OR dia IS NULL)", ()),
        ("trabalhos de manejo abertos ao mesmo tempo além do primeiro",
         "SELECT MAX(COUNT(DISTINCT CASE WHEN lote='' THEN chave ELSE lote END) - 1, 0) FROM manejos WHERE fim IS NULL", ()),
        ("animal(is) sem fazenda ou numa fazenda que não existe",
         "SELECT COUNT(*) FROM animais WHERE fazenda_id IS NULL OR fazenda_id NOT IN (SELECT id FROM fazendas)", ()),
        ("animal(is) cuja fazenda atual não bate com o último movimento do histórico",
         "SELECT COUNT(*) FROM animais a WHERE a.fazenda_id IS NOT (SELECT e.fazenda_destino_id FROM eventos_animal e "
         "WHERE e.animal_id=a.id AND e.fazenda_destino_id IS NOT NULL ORDER BY e.id DESC LIMIT 1)", ()),
        ("item(ns) de contagem de um animal que não existe",
         "SELECT COUNT(*) FROM contagem_itens WHERE animal_id IS NOT NULL "
         "AND animal_id NOT IN (SELECT id FROM animais)", ()),
    )
    for descricao, sql, params in consultas:
        n = con.execute(sql, params).fetchone()[0]
        if n:
            problemas.append(f"{n} {descricao}")
    abertas = con.execute("SELECT COUNT(*) FROM sessoes WHERE fim IS NULL").fetchone()[0]
    if abertas > 1:
        problemas.append(f"{abertas} sessões abertas ao mesmo tempo (deveria haver no máximo 1)")
    return problemas


def verificar(con):
    """Verificação completa. Devolve dict com 'estrutura', 'consistencia' e 'ok'."""
    estrutura = verificar_estrutura(con)
    consistencia = verificar_consistencia(con) if not estrutura else []
    ok = not estrutura and not consistencia
    log.info("Verificação de integridade: %s", "OK" if ok else f"PROBLEMAS {estrutura + consistencia}")
    return {"ok": ok, "estrutura": estrutura, "consistencia": consistencia}


def verificar_arquivo(caminho):
    """Verifica outro arquivo de banco (por exemplo, um backup). O arquivo não é alterado.

    As regras são conferidas numa cópia em memória já atualizada: um backup de uma versão antiga não tem
    todas as tabelas, e isso não é defeito."""
    if not os.path.isfile(caminho):
        return _recusado("o arquivo não existe")
    con, copia = sqlite3.connect(caminho), sqlite3.connect(":memory:")
    try:
        estrutura = verificar_estrutura(con)
        if estrutura:
            return _recusado(*estrutura)
        tabelas = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not TABELAS_ESSENCIAIS <= tabelas:
            return _recusado("o arquivo não é um banco do Inventário de Brincos")
        if versao_do_banco(con) > VERSAO_DO_ESQUEMA:
            return _recusado(MAIS_NOVO)
        con.backup(copia)
        aplicar_esquema(copia)
        return verificar(copia)
    except sqlite3.DatabaseError as e:
        return _recusado(f"o arquivo não pôde ser lido ({e})")
    finally:
        con.close()
        copia.close()


def _recusado(*motivos):
    log.warning("Arquivo de banco recusado: %s", motivos)
    return {"ok": False, "estrutura": list(motivos), "consistencia": []}


def caminho_selo(caminho_banco):
    return caminho_banco + ".selo"


def selar(con, caminho_banco):
    """Consolida o banco num único arquivo e grava o hash SHA-256 dele. Devolve o hash."""
    con.commit()
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    hash_ = calcular_hash(caminho_banco)
    dados = {"sha256": hash_, "selado_em": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
             "tamanho": os.path.getsize(caminho_banco)}
    gravar_json_atomico(caminho_selo(caminho_banco), dados)
    log.info("Banco selado: sha256=%s", hash_)
    return hash_


def conferir_selo(caminho_banco):
    """Compara o arquivo com o último selo. Chamar ANTES de abrir o banco.

    Devolve (situacao, selo): situacao é 'ok', 'sem_selo', 'sem_banco' ou 'diferente'.
    """
    if not os.path.exists(caminho_banco):
        return "sem_banco", None
    arquivo_selo = caminho_selo(caminho_banco)
    if not os.path.exists(arquivo_selo):
        return "sem_selo", None
    try:
        with open(arquivo_selo, encoding="utf-8") as f:
            selo = json.load(f)
        selo["sha256"]
    except (OSError, ValueError, KeyError, TypeError):
        # um selo ilegível não pode passar como "tudo certo"
        log.warning("Arquivo de selo ilegível: %s", arquivo_selo)
        return "diferente", None
    # se ficou um -wal com dados, o programa não foi fechado normalmente
    wal = caminho_banco + "-wal"
    if os.path.exists(wal) and os.path.getsize(wal) > 0:
        log.warning("Arquivo -wal com dados pendentes: o programa não foi fechado normalmente")
        return "diferente", selo
    atual = calcular_hash(caminho_banco)
    situacao = "ok" if atual == selo.get("sha256") else "diferente"
    log.info("Selo do banco: %s (esperado %s, atual %s)", situacao, selo.get("sha256"), atual)
    return situacao, selo
