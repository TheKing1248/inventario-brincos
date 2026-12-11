"""Estrutura do banco SQLite e atualização de bancos antigos.

Tabelas:
    brincos   cadastro: um registro por brinco; status 'ativo' = em estoque
              (tipos e chaves dos brincos: ver inventario/identificacao.py)
    sessoes   cada sessão de Entrada, Saída ou Conferência
    leituras  todas as leituras feitas, com o resultado que causaram (nunca são apagadas)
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
"""

# Colunas acrescentadas depois da primeira versão: (tabela, coluna, definição)
MIGRACOES = [
    ("sessoes", "modo", "TEXT DEFAULT 'conferencia'"),
    ("leituras", "resultado", "TEXT DEFAULT ''"),
    ("brincos", "tipo", "TEXT DEFAULT 'eletronico'"),
    ("brincos", "cor", "TEXT DEFAULT ''"),
    ("sessoes", "interrupcoes", "INTEGER DEFAULT 0"),   # vezes que a sessão foi retomada após travamento
]


def aplicar_esquema(con):
    """Cria as tabelas que faltam e acrescenta colunas novas em bancos antigos."""
    con.executescript(ESQUEMA)
    for tabela, coluna, definicao in MIGRACOES:
        colunas = [r[1] for r in con.execute(f"PRAGMA table_info({tabela})")]
        if coluna not in colunas:
            con.execute(f"ALTER TABLE {tabela} ADD COLUMN {coluna} {definicao}")
    con.commit()
