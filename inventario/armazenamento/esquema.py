"""Estrutura do banco SQLite e atualização de bancos antigos.

Tabelas:
    brincos   cadastro: um registro por brinco; status 'ativo' = em estoque
              (tipos e chaves dos brincos: ver inventario/identificacao.py)
    sessoes   cada sessão de Entrada, Saída ou Conferência
    leituras  todas as leituras feitas, com o resultado que causaram (nunca são apagadas)
    temperaturas  as que vieram junto da leitura, em qualquer tela (só chip que mede temperatura)

Módulo Rebanho (regras em inventario/rebanho.py):
    fazendas        cadastro das fazendas
    animais         um registro por animal; guarda a fazenda ATUAL (o histórico está nos eventos)
    animal_brincos  quais brincos cada animal tem ou já teve; o brinco atual é o que tem retirado_em vazio
    eventos_animal  a linha do tempo: entrada, identificação, transferência, correção… Nunca é sobrescrita.
    contagens       cada contagem do rebanho (balanço): fazenda, lote, quem contou, observações e totais
    contagem_itens  o que foi lido em cada contagem e, ao finalizar, a lista de quem faltou
                    (regras em inventario/contagem.py)
"""

ESQUEMA = """
CREATE TABLE IF NOT EXISTS brincos (
    id             INTEGER PRIMARY KEY,
    tag            TEXT NOT NULL UNIQUE,      -- chave: 15 dígitos (chip) ou V-COR-NÚMERO (visual)
    tipo           TEXT DEFAULT 'eletronico', -- eletronico (chip) ou visual (laser, sem chip)
    cor            TEXT DEFAULT '',           -- cor do brinco visual
    numero_visual  TEXT DEFAULT '',
    descricao      TEXT DEFAULT '',
    lote           TEXT DEFAULT '',
    local          TEXT DEFAULT '',
    status         TEXT DEFAULT 'ativo',      -- ativo (em estoque), removido, vendido, morto, perdido
    observacao     TEXT DEFAULT '',
    criado_em      TEXT NOT NULL,
    atualizado_em  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessoes (
    id        INTEGER PRIMARY KEY,
    nome      TEXT NOT NULL,
    modo      TEXT DEFAULT 'conferencia',     -- conferencia, entrada, saida
    local     TEXT DEFAULT '',
    inicio    TEXT NOT NULL,
    fim       TEXT
);
CREATE TABLE IF NOT EXISTS leituras (
    id         INTEGER PRIMARY KEY,
    sessao_id  INTEGER REFERENCES sessoes(id),
    tag        TEXT NOT NULL,
    tipo_chip  TEXT DEFAULT '',
    lido_em    TEXT NOT NULL,
    bruto      TEXT DEFAULT '',
    repetida   INTEGER DEFAULT 0,
    resultado  TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS ix_leituras_sessao ON leituras(sessao_id, tag);
CREATE INDEX IF NOT EXISTS ix_leituras_tag ON leituras(tag, lido_em);
CREATE TABLE IF NOT EXISTS temperaturas (
    id           INTEGER PRIMARY KEY,
    tag          TEXT NOT NULL,
    temperatura  REAL NOT NULL,               -- em °C, como o bastão mandou
    lido_em      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_temperaturas_tag ON temperaturas(tag);
CREATE TABLE IF NOT EXISTS fazendas (
    id          INTEGER PRIMARY KEY,
    nome        TEXT NOT NULL UNIQUE,
    municipio   TEXT DEFAULT '',
    observacao  TEXT DEFAULT '',
    criado_em   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS animais (
    id             INTEGER PRIMARY KEY,
    marca_fogo     TEXT DEFAULT '',
    nome           TEXT DEFAULT '',
    sexo           TEXT DEFAULT '',           -- M, F ou vazio
    raca           TEXT DEFAULT '',
    categoria      TEXT DEFAULT '',
    nascimento     TEXT DEFAULT '',           -- texto livre: 15/03/2025, 03/2025 ou 2025
    pelagem        TEXT DEFAULT '',
    origem         TEXT DEFAULT '',           -- nascido ou comprado
    fazenda_id     INTEGER REFERENCES fazendas(id),   -- onde está AGORA
    pasto          TEXT DEFAULT '',
    lote           TEXT DEFAULT '',
    situacao       TEXT DEFAULT 'rebanho',    -- rebanho, vendido, morto, desaparecido
    observacao     TEXT DEFAULT '',
    criado_em      TEXT NOT NULL,
    atualizado_em  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS animal_brincos (
    id           INTEGER PRIMARY KEY,
    animal_id    INTEGER NOT NULL REFERENCES animais(id),
    tag          TEXT NOT NULL,               -- chave do brinco (tabela brincos)
    colocado_em  TEXT NOT NULL,
    retirado_em  TEXT,                        -- vazio = é o brinco atual do animal
    motivo       TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS ix_animal_brincos_tag ON animal_brincos(tag);
CREATE INDEX IF NOT EXISTS ix_animal_brincos_animal ON animal_brincos(animal_id);
CREATE TABLE IF NOT EXISTS eventos_animal (
    id                  INTEGER PRIMARY KEY,
    animal_id           INTEGER NOT NULL REFERENCES animais(id),
    data                TEXT NOT NULL,
    tipo                TEXT NOT NULL,        -- entrada, identificacao, transferencia, correcao…
    descricao           TEXT DEFAULT '',
    fazenda_origem_id   INTEGER REFERENCES fazendas(id),
    fazenda_destino_id  INTEGER REFERENCES fazendas(id),
    pasto               TEXT DEFAULT '',
    manejo_id           INTEGER,              -- reservado para os manejos em lote
    criado_em           TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_eventos_animal ON eventos_animal(animal_id, data);
CREATE TABLE IF NOT EXISTS contagens (
    id           INTEGER PRIMARY KEY,
    nome         TEXT NOT NULL,
    fazenda_id   INTEGER NOT NULL REFERENCES fazendas(id),
    lote         TEXT DEFAULT '',             -- vazio = a fazenda inteira
    responsavel  TEXT DEFAULT '',
    observacao   TEXT DEFAULT '',
    inicio       TEXT NOT NULL,
    fim          TEXT,                        -- vazio = contagem em andamento
    esperados    INTEGER,                     -- os totais são gravados ao finalizar
    contados     INTEGER,
    faltando     INTEGER,
    de_fora      INTEGER,
    sem_animal   INTEGER
);
CREATE TABLE IF NOT EXISTS contagem_itens (
    id           INTEGER PRIMARY KEY,
    contagem_id  INTEGER NOT NULL REFERENCES contagens(id),
    animal_id    INTEGER,                     -- vazio quando o chip lido não está em nenhum animal
    tag          TEXT DEFAULT '',
    lido_em      TEXT NOT NULL,
    resultado    TEXT NOT NULL,               -- contado, outro_lote, outra_fazenda, sem_animal, faltando
    detalhe      TEXT DEFAULT '',
    evento_id    INTEGER                      -- o evento que esta leitura pôs na linha do tempo do animal
);
CREATE INDEX IF NOT EXISTS ix_contagem_itens ON contagem_itens(contagem_id, animal_id);
"""

# Colunas acrescentadas depois da primeira versão: (tabela, coluna, definição)
MIGRACOES = [
    ("sessoes", "modo", "TEXT DEFAULT 'conferencia'"),
    ("leituras", "resultado", "TEXT DEFAULT ''"),
    ("brincos", "tipo", "TEXT DEFAULT 'eletronico'"),
    ("brincos", "cor", "TEXT DEFAULT ''"),
    ("sessoes", "interrupcoes", "INTEGER DEFAULT 0"),   # vezes que a sessão foi retomada após travamento
    # quando a situação mudou; vazio: vale atualizado_em, que também muda quando se edita a ficha
    ("brincos", "situacao_em", "TEXT"),
]

VERSAO_DO_ESQUEMA = 1       # aumente ao mudar tabelas ou colunas
MAIS_NOVO = "este banco foi gravado por uma versão mais nova do programa. Atualize o programa para usá-lo"


def versao_do_banco(con):
    return con.execute("PRAGMA user_version").fetchone()[0]


def aplicar_esquema(con):
    """Cria as tabelas que faltam e acrescenta colunas novas em bancos antigos.

    Recusa um banco de versão mais nova: esta não conhece as regras dele e poderia estragá-lo."""
    if versao_do_banco(con) > VERSAO_DO_ESQUEMA:
        raise RuntimeError(MAIS_NOVO)
    con.executescript(ESQUEMA)
    for tabela, coluna, definicao in MIGRACOES:
        colunas = [r[1] for r in con.execute(f"PRAGMA table_info({tabela})")]
        if coluna not in colunas:
            con.execute(f"ALTER TABLE {tabela} ADD COLUMN {coluna} {definicao}")
    con.execute(f"PRAGMA user_version={VERSAO_DO_ESQUEMA}")
    con.commit()
