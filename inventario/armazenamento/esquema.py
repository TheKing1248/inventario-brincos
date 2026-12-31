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
    iatf            cada protocolo de IATF: nome, dias das etapas (0,8,10) e a data do D0
    manejos         cada manejo feito num dia: o que foi, o produto, a dose, e a etapa se for de IATF
    manejo_animais  os animais que passaram em cada manejo (regras em inventario/manejo.py)
    manejo_telas    as listas de manejos usadas em cada trabalho
    conjuntos       as listas guardadas, para começar um trabalho com elas
    manejos_apagados  as chaves dos que foram apagados aqui, para o celular não os trazer de volta

    vendas          cada venda de gado: comprador, preço, data (regras em inventario/venda.py)
    pesagens        pesagens de animais sem número, com os pesos em pesagem_pesos (regras em inventario/pesagem.py)
    venda_animais   os animais de cada venda, com o peso de cada um

Troca com o celular:
    divergencias        o que o celular e este banco dizem diferente, e o que foi escolhido (ver divergencias.py)
    edicoes_recebidas   as edições do celular que já chegaram, para ele parar de mandar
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
CREATE TABLE IF NOT EXISTS iatf (
    id            INTEGER PRIMARY KEY,
    chave         TEXT NOT NULL UNIQUE,       -- a mesma em qualquer computador ou celular
    nome          TEXT NOT NULL,
    dias          TEXT NOT NULL,              -- as etapas, em dias a partir do D0: 0,8,10
    d0            TEXT NOT NULL,              -- AAAA-MM-DD
    encerrado_em  TEXT,                       -- vazio = em andamento
    criado_em     TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS manejos (
    id          INTEGER PRIMARY KEY,
    chave       TEXT NOT NULL UNIQUE,
    tipo        TEXT NOT NULL,                -- ver TIPOS em inventario/manejo.py
    nome        TEXT DEFAULT '',              -- só no tipo outro
    iatf_id     INTEGER REFERENCES iatf(id),
    dia         INTEGER,                      -- a etapa da IATF: 0, 8, 10
    produto     TEXT DEFAULT '',
    dose        TEXT DEFAULT '',
    motivo      TEXT DEFAULT '',              -- do que o animal foi tratado ou curado
    observacao  TEXT DEFAULT '',
    fazenda_id  INTEGER REFERENCES fazendas(id),   -- onde entram os animais sem perfil
    categoria   TEXT DEFAULT '',              -- a categoria dos animais sem perfil
    data        TEXT NOT NULL,                -- AAAA-MM-DD: o dia em que foi feito
    inicio      TEXT NOT NULL,
    fim         TEXT                          -- vazio = em andamento
);
CREATE TABLE IF NOT EXISTS manejo_animais (
    id           INTEGER PRIMARY KEY,
    manejo_id    INTEGER NOT NULL REFERENCES manejos(id),
    animal_id    INTEGER NOT NULL REFERENCES animais(id),
    tag          TEXT DEFAULT '',             -- o brinco lido
    feito_em     TEXT NOT NULL,
    perfil_novo  TEXT DEFAULT '',             -- se esta leitura criou o perfil: de onde veio o brinco (estoque, novo)
    evento_id    INTEGER,                     -- o evento na linha do tempo do animal
    UNIQUE (manejo_id, animal_id)
);
CREATE TABLE IF NOT EXISTS manejo_telas (
    lote     TEXT NOT NULL,                   -- o trabalho: ver manejos.lote
    manejos  TEXT NOT NULL,                   -- os ids dos manejos da lista: 4,5,7
    usada    INTEGER NOT NULL DEFAULT 0,      -- 1 = algum animal passou com ela
    PRIMARY KEY (lote, manejos)
);
CREATE TABLE IF NOT EXISTS conjuntos (
    chave      TEXT PRIMARY KEY,              -- a mesma no computador e no celular
    nome       TEXT NOT NULL DEFAULT '',      -- vazio = aparece pelo que contém
    itens      TEXT NOT NULL,                 -- os manejos dele, em JSON: ver inventario/conjuntos.py
    apagado    INTEGER NOT NULL DEFAULT 0,    -- 1 = apagado; a linha fica, para ele não voltar do celular
    criado_em  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS manejos_apagados (
    chave TEXT PRIMARY KEY                    -- não volta quando o celular sincronizar de novo
);
CREATE INDEX IF NOT EXISTS ix_manejo_animais ON manejo_animais(animal_id);
CREATE TABLE IF NOT EXISTS vendas (
    id           INTEGER PRIMARY KEY,
    chave        TEXT NOT NULL UNIQUE,        -- a mesma no computador e no celular
    fazenda_id   INTEGER REFERENCES fazendas(id),
    comprador    TEXT NOT NULL DEFAULT '',
    documento    TEXT NOT NULL DEFAULT '',    -- GTA, nota: o que foi escrito
    preco        TEXT NOT NULL DEFAULT '',    -- arroba:32000:50, kg:1050, cabeca:350000: ver inventario/preco.py
    data         TEXT NOT NULL,               -- AAAA-MM-DD
    observacao   TEXT NOT NULL DEFAULT '',
    inicio       TEXT NOT NULL,
    fim          TEXT                         -- vazio = venda em andamento
);
CREATE TABLE IF NOT EXISTS venda_animais (
    id           INTEGER PRIMARY KEY,
    venda_id     INTEGER NOT NULL REFERENCES vendas(id),
    animal_id    INTEGER NOT NULL REFERENCES animais(id),
    tag          TEXT NOT NULL DEFAULT '',    -- o brinco lido; vazio = animal digitado
    kg           TEXT NOT NULL DEFAULT '',    -- 402,5; vazio = ainda sem peso
    da_balanca   INTEGER NOT NULL DEFAULT 0,  -- 0 = peso digitado
    passou_em    TEXT NOT NULL,
    perfil_novo  TEXT NOT NULL DEFAULT '',    -- de onde veio o brinco do perfil criado na leitura: novo ou estoque
    UNIQUE (venda_id, animal_id)
);
CREATE INDEX IF NOT EXISTS ix_venda_animais ON venda_animais(animal_id);
CREATE TABLE IF NOT EXISTS pesagens (
    id           INTEGER PRIMARY KEY,
    chave        TEXT NOT NULL UNIQUE,        -- a mesma no computador e no celular
    nome         TEXT NOT NULL DEFAULT '',
    inicio       TEXT NOT NULL,
    fim          TEXT                         -- vazio = pesagem em andamento
);
CREATE TABLE IF NOT EXISTS pesagem_pesos (
    id           INTEGER PRIMARY KEY,
    pesagem_id   INTEGER NOT NULL REFERENCES pesagens(id),
    kg           TEXT NOT NULL,               -- 402,5
    da_balanca   INTEGER NOT NULL DEFAULT 0,  -- 0 = peso digitado
    pesado_em    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_pesagem_pesos ON pesagem_pesos(pesagem_id);
CREATE TABLE IF NOT EXISTS divergencias (
    id             INTEGER PRIMARY KEY,
    tipo           TEXT NOT NULL,             -- brinco ou animal
    alvo           TEXT NOT NULL,             -- a chave do brinco, ou o número do animal
    campo          TEXT NOT NULL,             -- situacao, descricao, categoria…
    do_celular     TEXT NOT NULL,
    celular_em     TEXT NOT NULL,             -- quando mudou no celular
    do_computador  TEXT NOT NULL,             -- o valor daqui, que vale até a escolha
    computador_em  TEXT NOT NULL,             -- a última mudança desta ficha aqui
    origem         TEXT DEFAULT '',           -- a sessão do celular, se veio de uma leitura
    criada_em      TEXT NOT NULL,
    escolha        TEXT DEFAULT '',           -- vazio = falta escolher; celular, computador, substituida, sem_diferenca
    resolvida_em   TEXT
);
CREATE INDEX IF NOT EXISTS ix_divergencias ON divergencias(tipo, alvo, campo);
CREATE TABLE IF NOT EXISTS edicoes_recebidas (
    chave        TEXT PRIMARY KEY,
    tipo         TEXT NOT NULL,               -- brinco ou animal
    alvo         TEXT NOT NULL,
    valores      TEXT NOT NULL,               -- os campos que vieram, em JSON
    recebida_em  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pontos (
    id           INTEGER PRIMARY KEY,
    chave        TEXT NOT NULL UNIQUE,        -- a mesma no computador e no celular
    tipo         TEXT NOT NULL,               -- Cocho de água, Porteira… ou o que foi escrito: ver inventario/pontos.py
    observacao   TEXT NOT NULL DEFAULT '',
    fazenda_id   INTEGER REFERENCES fazendas(id),   -- vazio = sem fazenda
    latitude     REAL NOT NULL,               -- graus, WGS 84; negativa ao sul
    longitude    REAL NOT NULL,               -- graus, WGS 84; negativa a oeste
    precisao     REAL NOT NULL,               -- em metros, dita pelo GPS do celular
    marcado_em   TEXT NOT NULL,
    recebido_em  TEXT NOT NULL,
    alterado_em  TEXT,                        -- a última mudança feita aqui
    apagado      INTEGER NOT NULL DEFAULT 0   -- 1 = apagado; a linha fica, para ele não voltar do celular
);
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
    ("animais", "numero_fertili", "TEXT DEFAULT ''"),   # o número de controle dele no Fertili 360
    ("manejos", "semen", "TEXT DEFAULT ''"),            # só na inseminação, a última etapa da IATF
    ("manejos", "inseminador", "TEXT DEFAULT ''"),
    ("manejo_animais", "valor", "TEXT DEFAULT ''"),       # o peso em kg, ou Prenha / Vazia
    ("manejo_animais", "fertili_em", "TEXT DEFAULT ''"),  # quando foi lançado no Fertili 360; vazio = ainda não
    ("manejos", "lote", "TEXT DEFAULT ''"),               # igual nos manejos feitos juntos, no mesmo trabalho
    ("manejo_animais", "antes", "TEXT DEFAULT ''"),       # no lote e na troca de brinco: como era, em JSON, para desfazer
    ("manejos", "na_lista", "INTEGER DEFAULT 1"),         # 1 = o próximo animal também recebe
    # o que mais a ficha do animal tem no Fertili 360: rebanho.SO_NA_FICHA
    *(("animais", c, "TEXT DEFAULT ''") for c in ("peso_nascer", "partos", "pai", "mae", "desmame", "chifre", "rgn", "rgd",
                                                  "registro", "sisbov")),
]

VERSAO_DO_ESQUEMA = 7       # aumente ao mudar tabelas ou colunas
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
