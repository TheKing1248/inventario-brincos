"""Regras do módulo Rebanho: animais, fazendas, brincos aplicados e a linha do tempo de cada animal.

Ideias centrais:
    * Identificar um animal e dar saída no brinco são a MESMA ação: ao gravar o animal, os brincos dele
      saem do estoque com a situação "aplicado" e ficam ligados a ele. Tudo numa transação.
    * O histórico nunca é sobrescrito. O que acontece com o animal vira um evento com data
      (tabela eventos_animal). Mudar de fazenda não troca um campo: cria um evento de transferência.
      A coluna animais.fazenda_id é só o "onde está agora", e a verificação de integridade confere
      se ela bate com o último movimento.
    * Corrigir um dado da ficha é permitido, e a correção fica anotada na linha do tempo.

Nada aqui depende da interface: dá para usar e testar sem abrir janela.
"""

import logging

from inventario import identificacao as ID
from inventario import idade as IDADE
from inventario.armazenamento.banco import agora, contendo
from inventario.estoque import APLICADO_NO_ANIMAL

log = logging.getLogger("inventario.rebanho")

SEXOS = {"M": "Macho", "F": "Fêmea"}
# a categoria já diz o sexo
SEXO_DA_CATEGORIA = {"Bezerro": "M", "Bezerra": "F", "Garrote": "M", "Novilha": "F", "Vaca": "F", "Boi": "M",
                     "Tourinho": "M", "Touro": "M"}
CATEGORIAS = tuple(SEXO_DA_CATEGORIA)
ORIGENS = ("Nascido na fazenda", "Comprado")
SITUACOES = ("rebanho", "morto", "vendido", "desaparecido")
NOMES_DA_BAIXA = {"morto": "Morreu", "vendido": "Vendido", "desaparecido": "Sumiu"}

# tipos de evento da linha do tempo
ENTRADA = "entrada"
IDENTIFICACAO = "identificacao"
TRANSFERENCIA = "transferencia"
CORRECAO = "correcao"
CONTAGEM = "contagem"
MANEJO = "manejo"
BAIXA = "baixa"
NOMES_EVENTOS = {ENTRADA: "Entrada", IDENTIFICACAO: "Identificação", TRANSFERENCIA: "Transferência",
                 CORRECAO: "Correção da ficha", CONTAGEM: "Contagem", MANEJO: "Manejo", BAIXA: "Situação"}

# campos da ficha que podem ser editados (a fazenda só muda por transferência)
SO_NA_FICHA = ("peso_nascer", "partos", "pai", "mae", "desmame", "chifre", "rgn", "rgd", "registro", "sisbov")     # como no Fertili
CAMPOS_ANIMAL = ("marca_fogo", "nome", "sexo", "raca", "categoria", "nascimento", "pelagem", "origem",
                 "pasto", "lote", "numero_fertili", "observacao", *SO_NA_FICHA)
ROTULOS = {"marca_fogo": "marca de fogo", "nome": "nome", "sexo": "sexo", "raca": "raça", "categoria": "categoria",
           "nascimento": "nascimento", "pelagem": "pelagem", "origem": "origem", "pasto": "pasto", "lote": "lote",
           "numero_fertili": "número no Fertili", "observacao": "observação",
           "peso_nascer": "peso ao nascer", "partos": "partos", "pai": "pai", "mae": "mãe", "desmame": "desmame",
           "chifre": "chifre", "rgn": "RGN", "rgd": "RGD", "registro": "categoria de registro", "sisbov": "SISBOV"}


class ErroRebanho(ValueError):
    """Operação recusada; a mensagem é para o usuário."""


# ------------------------- fazendas -------------------------
def listar_fazendas(banco):
    return banco.con.execute(
        """SELECT f.*, (SELECT COUNT(*) FROM animais a WHERE a.fazenda_id=f.id AND a.situacao='rebanho') AS animais
           FROM fazendas f ORDER BY f.nome COLLATE NOCASE""").fetchall()


def fazenda(banco, fazenda_id):
    return banco.con.execute("SELECT * FROM fazendas WHERE id=?", (fazenda_id,)).fetchone()


def fazenda_chamada(banco, nome):
    """A fazenda com este nome, sem ligar para maiúsculas, ou None.
    Comparado aqui porque o SQLite não sabe que "Ã" e "ã" são a mesma letra."""
    procurado = nome.casefold()
    return next((f for f in banco.con.execute("SELECT * FROM fazendas") if f["nome"].casefold() == procurado), None)


def salvar_fazenda(banco, nome, municipio="", observacao="", fazenda_id=None):
    """Cria (fazenda_id=None) ou altera uma fazenda. Devolve o id."""
    nome = " ".join((nome or "").split())
    if not nome:
        raise ErroRebanho("Informe o nome da fazenda.")
    outra = fazenda_chamada(banco, nome)
    if outra and outra["id"] != fazenda_id:
        raise ErroRebanho(f"Já existe uma fazenda chamada “{outra['nome']}”.")
    with banco.transacao():
        if fazenda_id is None:
            fazenda_id = banco.con.execute(
                "INSERT INTO fazendas (nome, municipio, observacao, criado_em) VALUES (?,?,?,?)",
                (nome, (municipio or "").strip(), (observacao or "").strip(), agora())).lastrowid
            log.info("Fazenda %s criada: %r", fazenda_id, nome)
        else:
            banco.con.execute("UPDATE fazendas SET nome=?, municipio=?, observacao=? WHERE id=?",
                              (nome, (municipio or "").strip(), (observacao or "").strip(), fazenda_id))
            log.info("Fazenda %s alterada: %r", fazenda_id, nome)
    return fazenda_id


# ------------------------- consultas de animais -------------------------
_SELECT_ANIMAL = """
    SELECT a.*, f.nome AS fazenda,
           (SELECT ab.tag FROM animal_brincos ab WHERE ab.animal_id=a.id AND ab.retirado_em IS NULL
                                                   AND ab.tag NOT LIKE 'V-%' LIMIT 1) AS chip,
           (SELECT ab.tag FROM animal_brincos ab WHERE ab.animal_id=a.id AND ab.retirado_em IS NULL
                                                   AND ab.tag LIKE 'V-%' LIMIT 1) AS visual
    FROM animais a LEFT JOIN fazendas f ON f.id=a.fazenda_id"""


def animal(banco, animal_id):
    return banco.con.execute(_SELECT_ANIMAL + " WHERE a.id=?", (animal_id,)).fetchone()


def animal_do_brinco(banco, tag):
    """O animal que está com este brinco agora, ou None."""
    linha = banco.con.execute("SELECT animal_id FROM animal_brincos WHERE tag=? AND retirado_em IS NULL",
                              (tag,)).fetchone()
    return animal(banco, linha["animal_id"]) if linha else None


def buscar_animais(banco, texto="", fazenda_id=None, situacao="rebanho"):
    """Animais que combinam com o texto (chip, número do brinco, marca de fogo, nome, raça, lote, pasto)."""
    onde, params = [], []
    if fazenda_id:
        onde.append("a.fazenda_id=?")
        params.append(fazenda_id)
    if situacao:
        onde.append("a.situacao=?")
        params.append(situacao)
    texto = (texto or "").strip()
    if texto:
        numero = ID.normalizar_numero(texto)
        campos = ("marca_fogo", "nome", "raca", "lote", "pasto", "categoria", "numero_fertili")
        onde.append("(" + " OR ".join(f"a.{c} LIKE ? ESCAPE '\\'" for c in campos) + """ OR CAST(a.id AS TEXT)=?
                        OR ?<>'' AND EXISTS (
                            SELECT 1 FROM animal_brincos ab WHERE ab.animal_id=a.id AND ab.retirado_em IS NULL
                                                              AND ab.tag LIKE ? ESCAPE '\\'))""")
        params += [contendo(texto)] * len(campos) + [texto, numero, contendo(numero)]
    sql = _SELECT_ANIMAL + (" WHERE " + " AND ".join(onde) if onde else "") + " ORDER BY a.id DESC"
    return banco.con.execute(sql, params).fetchall()


def contar(banco):
    """(animais no rebanho, total de animais cadastrados)."""
    linha = banco.con.execute("SELECT SUM(situacao='rebanho'), COUNT(*) FROM animais").fetchone()
    return linha[0] or 0, linha[1]


def valores_usados(banco, coluna):
    """Valores já digitados numa coluna da ficha (raça, lote, pasto…), para sugerir nas listas."""
    if coluna not in CAMPOS_ANIMAL:
        raise ValueError(coluna)
    return [r[0] for r in banco.con.execute(
        f"SELECT DISTINCT {coluna} FROM animais WHERE {coluna}<>'' ORDER BY {coluna} COLLATE NOCASE")]


def linha_do_tempo(banco, animal_id):
    """Os eventos do animal, do mais recente para o mais antigo, com os nomes das fazendas."""
    return banco.con.execute(
        """SELECT e.*, fo.nome AS fazenda_origem, fd.nome AS fazenda_destino
           FROM eventos_animal e LEFT JOIN fazendas fo ON fo.id=e.fazenda_origem_id
                                 LEFT JOIN fazendas fd ON fd.id=e.fazenda_destino_id
           WHERE e.animal_id=? ORDER BY e.data DESC, e.id DESC""", (animal_id,)).fetchall()


def fazendas_por_onde_passou(banco, animal_id):
    """[{fazenda, pasto, desde, ate}], da atual para a mais antiga; 'ate' é None na fazenda atual."""
    movimentos = banco.con.execute(
        """SELECT e.data, e.pasto, f.nome FROM eventos_animal e JOIN fazendas f ON f.id=e.fazenda_destino_id
           WHERE e.animal_id=? ORDER BY e.id""", (animal_id,)).fetchall()
    passagens = []
    for i, m in enumerate(movimentos):
        proximo = movimentos[i + 1]["data"] if i + 1 < len(movimentos) else None
        passagens.append({"fazenda": m["nome"], "pasto": m["pasto"], "desde": m["data"], "ate": proximo})
    return passagens[::-1]


def brincos_do_animal(banco, animal_id):
    """Todos os brincos que o animal tem ou já teve, o atual primeiro."""
    return banco.con.execute(
        "SELECT * FROM animal_brincos WHERE animal_id=? ORDER BY retirado_em IS NOT NULL, colocado_em DESC, id DESC",
        (animal_id,)).fetchall()


# ------------------------- conferência dos dados do perfil -------------------------
def conferir_perfil(campos, atual=None):
    """Arruma e confere categoria, sexo e nascimento, que dependem um do outro. Só olha o que mudou:
    campos traz os valores novos; atual, a ficha como está. Devolve os campos prontos para gravar."""
    prontos = dict(campos)
    valor = lambda c: prontos.get(c, (atual[c] if atual is not None else "") or "")
    mudou = lambda c: c in prontos and prontos[c] != ((atual[c] if atual is not None else "") or "")
    if "sexo" in prontos:
        prontos["sexo"] = prontos["sexo"].upper()[:1]
        if prontos["sexo"] not in ("", *SEXOS):
            raise ErroRebanho("Sexo inválido: use M ou F.")
    if mudou("categoria"):
        prontos["categoria"] = next((c for c in CATEGORIAS if c.lower() == prontos["categoria"].lower()),
                                    prontos["categoria"])
    if mudou("categoria") or mudou("sexo"):
        categoria, sexo = valor("categoria"), valor("sexo")
        if categoria == "Bezerro" and sexo == "F":          # quem fala "bezerro" para os dois
            prontos["categoria"] = categoria = "Bezerra"
        certo = SEXO_DA_CATEGORIA.get(categoria)
        if certo and not sexo:
            prontos["sexo"] = certo
        elif certo and sexo != certo:
            raise ErroRebanho(f"{categoria} é {SEXOS[certo].lower()}. Confira a categoria e o sexo.")
    if mudou("nascimento"):
        try:
            prontos["nascimento"] = IDADE.normalizar(prontos["nascimento"])
        except ValueError as e:
            raise ErroRebanho(str(e)) from e
    return prontos


def conferir_marca(banco, marca, animal_id=None):
    """O número de fogo aponta para um animal só: recusa o que já está em outro animal do rebanho."""
    outro = marca and banco.con.execute(
        "SELECT id FROM animais WHERE UPPER(marca_fogo)=UPPER(?) AND situacao='rebanho' AND id IS NOT ? LIMIT 1",
        (marca, animal_id)).fetchone()
    if outro:
        raise ErroRebanho(f"A marca de fogo {marca} já está no animal nº {outro['id']}.")


# ------------------------- identificar (criar) um animal -------------------------
def _evento(banco, animal_id, tipo, descricao, data, origem=None, destino=None, pasto=""):
    return banco.con.execute(
        """INSERT INTO eventos_animal (animal_id, data, tipo, descricao, fazenda_origem_id, fazenda_destino_id,
                                       pasto, criado_em) VALUES (?,?,?,?,?,?,?,?)""",
        (animal_id, data, tipo, descricao, origem, destino, pasto or "", agora())).lastrowid


def brincos_retirados(banco):
    """{brinco: animal} dos que algum animal já teve e perdeu; se passou por mais de um, o último."""
    return dict(banco.con.execute("SELECT tag, animal_id FROM animal_brincos WHERE retirado_em IS NOT NULL ORDER BY id"))


def mudar_situacao(banco, animal_id, situacao, data="", motivo=""):
    """Dá baixa no animal (morto, vendido, desaparecido) ou o traz de volta ao rebanho. O brinco continua com ele.
    data: AAAA-MM-DD, vazia = hoje."""
    atual = animal(banco, animal_id)
    if atual is None or situacao not in SITUACOES:
        raise ErroRebanho("Escolha a situação do animal.")
    if atual["situacao"] == situacao:
        return
    if situacao == "rebanho":
        conferir_marca(banco, atual["marca_fogo"], animal_id)
    quando, motivo = agora(), " ".join((motivo or "").split())
    if data and data != quando[:10]:
        quando = f"{data} 12:00:00"
    with banco.transacao():
        banco.con.execute("UPDATE animais SET situacao=?, atualizado_em=? WHERE id=?", (situacao, agora(), animal_id))
        _evento(banco, animal_id, BAIXA, " · ".join(p for p in (NOMES_DA_BAIXA.get(situacao, "Voltou ao rebanho"), motivo) if p), quando)
    log.info("Animal %s: %s", animal_id, situacao)


def anotar(banco, animal_id, descricao, quando=None):
    """Um aviso no histórico do animal, sem mudar nada nele."""
    return _evento(banco, animal_id, CORRECAO, descricao, quando or agora())


def conferir_brinco(banco, tag):
    """Diz se o brinco pode ser posto num animal. Devolve 'estoque' (está no estoque) ou 'novo'
    (não está cadastrado: será cadastrado na hora). Levanta ErroRebanho se não puder."""
    if not ID.chave_valida(tag):
        raise ErroRebanho("Identificação de brinco inválida.")
    b = banco.brinco(tag)
    if b is None:
        return "novo"
    if b["status"] == "ativo":
        return "estoque"
    if b["status"] == APLICADO_NO_ANIMAL:
        dono = animal_do_brinco(banco, tag)
        raise ErroRebanho(f"{ID.formatar(tag)} já está no animal nº {dono['id'] if dono else '?'}.")
    raise ErroRebanho(f"{ID.formatar(tag)} consta como {b['status']} no estoque. "
                      "Devolva-o ao estoque (modo Entrada) antes de usar.")


def identificar_animal(banco, fazenda_id, chip=None, visual=None, quando=None, **dados):
    """Cria um animal, liga os brincos a ele e dá saída neles no estoque ("aplicado"). Devolve um dict
    com 'animal_id' e 'brincos' ([(tag, 'estoque' ou 'novo')]), que serve para desfazer.

    É preciso pelo menos uma identificação: chip, brinco numerado ou marca de fogo.
    `quando` é a data em que isso aconteceu no campo; sem ela, agora."""
    campos = {k: " ".join(str(dados.get(k) or "").split()) for k in CAMPOS_ANIMAL}
    campos = conferir_perfil(campos)
    if fazenda(banco, fazenda_id) is None:
        raise ErroRebanho("Escolha a fazenda onde o animal está.")
    tags = [t for t in (chip, visual) if t]
    if chip and ID.e_visual(chip):
        raise ErroRebanho("O campo do chip recebeu um brinco numerado.")
    if visual and not ID.e_visual(visual):
        raise ErroRebanho("O campo do brinco numerado recebeu um chip.")
    if not tags and not campos["marca_fogo"]:
        raise ErroRebanho("Informe pelo menos uma identificação: chip, brinco numerado ou marca de fogo.")
    conferir_marca(banco, campos["marca_fogo"])
    origens = [(t, conferir_brinco(banco, t)) for t in tags]
    quando = quando or agora()
    with banco.transacao():
        colunas = ", ".join(campos)
        animal_id = banco.con.execute(
            f"INSERT INTO animais ({colunas}, fazenda_id, situacao, criado_em, atualizado_em) "
            f"VALUES ({', '.join('?' for _ in campos)}, ?, 'rebanho', ?, ?)",
            (*campos.values(), fazenda_id, quando, quando)).lastrowid
        for tag, _origem in origens:
            banco.salvar_brinco(tag, pelo_rebanho=True, status=APLICADO_NO_ANIMAL)
            banco.con.execute("INSERT INTO animal_brincos (animal_id, tag, colocado_em) VALUES (?,?,?)",
                              (animal_id, tag, quando))
        _evento(banco, animal_id, ENTRADA, campos["origem"] or "Entrada no rebanho", quando,
                destino=fazenda_id, pasto=campos["pasto"])
        partes = [ID.formatar(t) for t in tags] + ([f"marca de fogo {campos['marca_fogo']}"]
                                                   if campos["marca_fogo"] else [])
        _evento(banco, animal_id, IDENTIFICACAO, ", ".join(partes), quando)
    log.info("Animal %s identificado: %s (fazenda %s)", animal_id, partes, fazenda_id)
    return {"animal_id": animal_id, "brincos": origens}


def desfazer_identificacao(banco, feito):
    """Apaga um animal recém-identificado e devolve os brincos ao que eram (ao estoque, ou fora do
    cadastro se tinham sido criados junto). Só vale enquanto o animal não tiver outros eventos."""
    animal_id = feito["animal_id"]
    if animal(banco, animal_id) is None:
        raise ErroRebanho(f"O animal nº {animal_id} já foi apagado.")
    outros = banco.con.execute(
        "SELECT COUNT(*) FROM eventos_animal WHERE animal_id=? AND tipo NOT IN (?,?)",
        (animal_id, ENTRADA, IDENTIFICACAO)).fetchone()[0]
    if outros or banco.con.execute("SELECT 1 FROM contagem_itens WHERE animal_id=? UNION SELECT 1 FROM venda_animais WHERE animal_id=?",
                                   (animal_id, animal_id)).fetchone():
        raise ErroRebanho(f"O animal nº {animal_id} já tem histórico (transferência, contagem, manejo ou correção) "
                          "e não pode mais ser apagado por aqui.")
    with banco.transacao():
        banco.con.execute("DELETE FROM eventos_animal WHERE animal_id=?", (animal_id,))
        banco.con.execute("DELETE FROM animal_brincos WHERE animal_id=?", (animal_id,))
        banco.con.execute("DELETE FROM animais WHERE id=?", (animal_id,))
        # o próximo animal pode receber este mesmo número: o que veio do celular sobre este não pode passar para ele
        for tabela in ("divergencias", "edicoes_recebidas"):
            banco.con.execute(f"DELETE FROM {tabela} WHERE tipo='animal' AND alvo=?", (str(animal_id),))
        for tag, origem in feito["brincos"]:
            if origem == "novo":
                banco.con.execute("DELETE FROM brincos WHERE tag=?", (tag,))
            else:
                banco.salvar_brinco(tag, pelo_rebanho=True, status="ativo")
    log.info("Identificação do animal %s desfeita; brincos %s", animal_id, feito["brincos"])


def completar_identificacao(banco, animal_id, visual=None, marca_fogo=""):
    """Põe o brinco numerado e a marca de fogo num animal que só tinha o chip (perfil criado num manejo)."""
    a = animal(banco, animal_id)
    if a is None:
        raise ErroRebanho("Animal não encontrado.")
    marca_fogo = " ".join((marca_fogo or "").split())
    if not visual and not marca_fogo:
        raise ErroRebanho("Informe o número do brinco ou a marca de fogo.")
    if visual and a["visual"]:
        raise ErroRebanho(f"O animal nº {animal_id} já tem o brinco {ID.formatar(a['visual'])}.")
    if marca_fogo and a["marca_fogo"]:
        raise ErroRebanho(f"O animal nº {animal_id} já tem a marca de fogo {a['marca_fogo']}.")
    conferir_marca(banco, marca_fogo, animal_id)
    origem = conferir_brinco(banco, visual) if visual else None
    quando, partes = agora(), []
    with banco.transacao():
        if visual:
            banco.salvar_brinco(visual, pelo_rebanho=True, status=APLICADO_NO_ANIMAL)
            banco.con.execute("INSERT INTO animal_brincos (animal_id, tag, colocado_em) VALUES (?,?,?)",
                              (animal_id, visual, quando))
            partes.append(ID.formatar(visual))
        if marca_fogo:
            banco.con.execute("UPDATE animais SET marca_fogo=? WHERE id=?", (marca_fogo, animal_id))
            partes.append(f"marca de fogo {marca_fogo}")
        banco.con.execute("UPDATE animais SET atualizado_em=? WHERE id=?", (quando, animal_id))
        evento_id = _evento(banco, animal_id, IDENTIFICACAO, ", ".join(partes), quando)
    log.info("Animal %s completado: %s", animal_id, partes)
    return {"animal_id": animal_id, "completou": evento_id, "marca": bool(marca_fogo),
            "brincos": [(visual, origem)] if visual else []}


def desfazer_complemento(banco, feito):
    """Tira o que completar_identificacao pôs."""
    animal_id = feito["animal_id"]
    with banco.transacao():
        for tag, origem in feito["brincos"]:
            banco.con.execute("DELETE FROM animal_brincos WHERE animal_id=? AND tag=? AND retirado_em IS NULL",
                              (animal_id, tag))
            if origem == "novo":
                banco.con.execute("DELETE FROM brincos WHERE tag=?", (tag,))
            else:
                banco.salvar_brinco(tag, pelo_rebanho=True, status="ativo")
        if feito["marca"]:
            banco.con.execute("UPDATE animais SET marca_fogo='' WHERE id=?", (animal_id,))
        banco.con.execute("DELETE FROM eventos_animal WHERE id=?", (feito["completou"],))
        banco.con.execute("UPDATE animais SET atualizado_em=? WHERE id=?", (agora(), animal_id))
    log.info("Complemento do animal %s desfeito", animal_id)


# ------------------------- ficha: correções -------------------------
def corrigir_animal(banco, animal_id, **novos):
    """Altera dados da ficha. Cada mudança fica anotada na linha do tempo. Devolve a lista do que mudou."""
    atual = animal(banco, animal_id)
    if atual is None:
        raise ErroRebanho("Animal não encontrado.")
    valores = conferir_perfil({c: " ".join(str(novos[c] or "").split()) for c in CAMPOS_ANIMAL if c in novos}, atual)
    mudancas = {c: valores[c] for c in CAMPOS_ANIMAL if c in valores and valores[c] != (atual[c] or "")}
    if not mudancas:
        return []
    if "marca_fogo" in mudancas and not mudancas["marca_fogo"] and not atual["chip"] and not atual["visual"]:
        raise ErroRebanho("O animal ficaria sem nenhuma identificação.")
    if "marca_fogo" in mudancas:
        conferir_marca(banco, mudancas["marca_fogo"], animal_id)
    descricao = "; ".join(f"{ROTULOS[c]}: “{atual[c] or ''}” → “{v}”" for c, v in mudancas.items())
    with banco.transacao():
        sets = ", ".join(f"{c}=?" for c in mudancas)
        banco.con.execute(f"UPDATE animais SET {sets}, atualizado_em=? WHERE id=?",
                          (*mudancas.values(), agora(), animal_id))
        _evento(banco, animal_id, CORRECAO, descricao, agora())
    log.info("Animal %s corrigido: %s", animal_id, descricao)
    return list(mudancas)


def trocar_numero(banco, animal_id, visual):
    """Corrige o brinco numerado do animal. O antigo sai dele e fica fora do estoque, como removido."""
    if not ID.e_visual(visual):
        raise ErroRebanho("Número de brinco inválido.")
    trocar_brinco(banco, animal_id, visual, "Número corrigido")


def trocar_brinco(banco, animal_id, novo, motivo, situacao="removido", quando=None):
    """Põe um brinco no lugar do que o animal tinha, do mesmo tipo: chip por chip, número por número. O antigo
    continua no histórico dele, com a data e o motivo, e fica fora do estoque, na situação dada.
    Devolve {antigo, situacao_antiga, origem}, para desfazer, ou None se ele já está com este brinco."""
    a = animal(banco, animal_id)
    if a is None:
        raise ErroRebanho("Animal não encontrado.")
    antigo = a["visual" if ID.e_visual(novo) else "chip"] or ""
    if novo == antigo:
        return None
    origem, quando = conferir_brinco(banco, novo), quando or agora()
    escrito = lambda tag: ID.formatar(tag) if tag else ""
    with banco.transacao():
        if antigo:
            banco.con.execute("UPDATE animal_brincos SET retirado_em=?, motivo=? WHERE animal_id=? AND tag=? "
                              "AND retirado_em IS NULL", (quando, motivo, animal_id, antigo))
            banco.salvar_brinco(antigo, pelo_rebanho=True, status=situacao)
        banco.salvar_brinco(novo, pelo_rebanho=True, status=APLICADO_NO_ANIMAL)
        banco.con.execute("INSERT INTO animal_brincos (animal_id, tag, colocado_em) VALUES (?,?,?)",
                          (animal_id, novo, quando))
        banco.con.execute("UPDATE animais SET atualizado_em=? WHERE id=?", (agora(), animal_id))
        evento_id = _evento(banco, animal_id, CORRECAO, f"brinco: “{escrito(antigo)}” → “{escrito(novo)}” ({motivo.lower()})", quando)
    log.info("Animal %s: brinco %r trocado por %r (%s)", animal_id, antigo, novo, motivo)
    return {"antigo": antigo, "origem": origem, "evento": evento_id}


def desfazer_troca(banco, animal_id, novo, feito):
    """Volta ao brinco de antes. Só vale enquanto o novo ainda está no animal."""
    a = animal(banco, animal_id)
    if a is None or novo not in (a["chip"], a["visual"]):
        raise ErroRebanho("O brinco deste animal já foi trocado de novo.")
    antigo = feito["antigo"]
    if not antigo and not a["marca_fogo"] and not (a["chip"] and a["visual"]):
        raise ErroRebanho("O animal ficaria sem nenhuma identificação.")
    with banco.transacao():
        banco.con.execute("DELETE FROM animal_brincos WHERE animal_id=? AND tag=? AND retirado_em IS NULL", (animal_id, novo))
        if feito["origem"] == "novo":
            banco.con.execute("DELETE FROM brincos WHERE tag=?", (novo,))
        else:
            banco.salvar_brinco(novo, pelo_rebanho=True, status="ativo")
        if antigo:
            conferir = banco.brinco(antigo)
            if conferir is not None and conferir["status"] in ("ativo", APLICADO_NO_ANIMAL):
                raise ErroRebanho(f"{ID.formatar(antigo)} já voltou a ser usado.")
            banco.con.execute("UPDATE animal_brincos SET retirado_em=NULL, motivo='' WHERE id=(SELECT MAX(id) FROM animal_brincos "
                              "WHERE animal_id=? AND tag=?)", (animal_id, antigo))
            banco.salvar_brinco(antigo, pelo_rebanho=True, status=APLICADO_NO_ANIMAL)
        banco.con.execute("DELETE FROM eventos_animal WHERE id=?", (feito["evento"],))
        banco.con.execute("UPDATE animais SET atualizado_em=? WHERE id=?", (agora(), animal_id))


def mudar_de_lote(banco, animal_id, fazenda_id, lote, quando=None):
    """Põe o animal num lote da fazenda, transferindo-o se ele está em outra. Devolve o que serve para desfazer."""
    a = animal(banco, animal_id)
    with banco.transacao():
        transferencia = transferir(banco, animal_id, fazenda_id, quando=quando) if a["fazenda_id"] != fazenda_id else None
        banco.con.execute("UPDATE animais SET lote=?, atualizado_em=? WHERE id=?", (lote, agora(), animal_id))
    return {"lote": a["lote"] or "", "transferencias": [transferencia] if transferencia else []}


def desfazer_lote(banco, animal_id, lote, feito):
    """Volta ao lote de antes, se o animal ainda está no que foi posto. A fazenda também volta, se ele não teve outro
    movimento depois."""
    if (animal(banco, animal_id)["lote"] or "").casefold() != lote.casefold():
        return
    with banco.transacao():
        for evento_id in reversed(feito["transferencias"]):
            if evento_id != _ultimo_movimento(banco, animal_id):
                break
            desfazer_transferencia(banco, evento_id)
        banco.con.execute("UPDATE animais SET lote=?, atualizado_em=? WHERE id=?", (feito["lote"], agora(), animal_id))


# ------------------------- transferência entre fazendas -------------------------
def transferir(banco, animal_id, fazenda_destino_id, pasto="", quando=None):
    """Leva o animal para outra fazenda (ou outro pasto da mesma). Devolve o id do evento criado,
    ou None se ele já estava nessa fazenda e nesse pasto."""
    a = animal(banco, animal_id)
    if a is None:
        raise ErroRebanho("Animal não encontrado.")
    if a["situacao"] != "rebanho":
        raise ErroRebanho(f"O animal nº {animal_id} consta como {a['situacao']}.")
    destino = fazenda(banco, fazenda_destino_id)
    if destino is None:
        raise ErroRebanho("Escolha a fazenda de destino.")
    pasto = " ".join((pasto or "").split())
    if a["fazenda_id"] == fazenda_destino_id and (not pasto or pasto == (a["pasto"] or "")):
        return None
    quando = quando or agora()
    with banco.transacao():
        evento_id = _evento(banco, animal_id, TRANSFERENCIA, "", quando, origem=a["fazenda_id"],
                            destino=fazenda_destino_id, pasto=pasto)
        banco.con.execute("UPDATE animais SET fazenda_id=?, pasto=?, atualizado_em=? WHERE id=?",
                          (fazenda_destino_id, pasto, agora(), animal_id))
    log.info("Animal %s transferido: fazenda %s -> %s (pasto %r)", animal_id, a["fazenda_id"],
             fazenda_destino_id, pasto)
    return evento_id


def _ultimo_movimento(banco, animal_id):
    return banco.con.execute("SELECT MAX(id) FROM eventos_animal WHERE animal_id=? AND fazenda_destino_id IS NOT NULL",
                             (animal_id,)).fetchone()[0]


def desfazer_transferencia(banco, evento_id):
    """Apaga uma transferência recém-feita e devolve o animal para onde estava. Só vale se ela ainda
    for o último movimento do animal."""
    e = banco.con.execute("SELECT * FROM eventos_animal WHERE id=? AND tipo=?", (evento_id, TRANSFERENCIA)).fetchone()
    if e is None:
        raise ErroRebanho("Transferência não encontrada.")
    if _ultimo_movimento(banco, e["animal_id"]) != evento_id:
        raise ErroRebanho("O animal já teve outro movimento depois dessa transferência.")
    anterior = banco.con.execute(
        "SELECT * FROM eventos_animal WHERE animal_id=? AND fazenda_destino_id IS NOT NULL AND id<>? "
        "ORDER BY id DESC LIMIT 1", (e["animal_id"], evento_id)).fetchone()
    with banco.transacao():
        banco.con.execute("DELETE FROM eventos_animal WHERE id=?", (evento_id,))
        banco.con.execute("UPDATE animais SET fazenda_id=?, pasto=?, atualizado_em=? WHERE id=?",
                          (anterior["fazenda_destino_id"], anterior["pasto"], agora(), e["animal_id"]))
    log.info("Transferência %s do animal %s desfeita", evento_id, e["animal_id"])


def descrever_evento(e):
    """Texto de um evento para a linha do tempo."""
    if e["tipo"] == TRANSFERENCIA:
        if e["fazenda_origem_id"] == e["fazenda_destino_id"]:
            return f"{e['fazenda_destino']}: mudou para o pasto {e['pasto'] or '(sem pasto)'}"
        texto = f"{e['fazenda_origem'] or '?'} → {e['fazenda_destino'] or '?'}"
        return texto + (f" (pasto {e['pasto']})" if e["pasto"] else "")
    if e["tipo"] == ENTRADA:
        onde = e["fazenda_destino"] or "?"
        return f"{e['descricao']} · {onde}" + (f" (pasto {e['pasto']})" if e["pasto"] else "")
    return e["descricao"]


def resumo(a):
    """Uma linha que identifica o animal: nº, brincos e marca de fogo."""
    partes = [f"nº {a['id']}"]
    partes += [ID.formatar(t) for t in (a["chip"], a["visual"]) if t]
    if a["marca_fogo"]:
        partes.append(f"marca {a['marca_fogo']}")
    return " · ".join(partes)


def achar_animais(banco, texto):
    """Animais que o texto digitado identifica por inteiro: os 15 dígitos do chip, o número do brinco
    numerado (de qualquer cor) ou a marca de fogo. Só os que estão no rebanho."""
    limpo = ID.normalizar_numero(texto)
    if not limpo:
        return []
    return banco.con.execute(
        _SELECT_ANIMAL + """ WHERE a.situacao='rebanho' AND (normalizar(a.marca_fogo)=? OR EXISTS (
               SELECT 1 FROM animal_brincos ab WHERE ab.animal_id=a.id AND ab.retirado_em IS NULL
                                                 AND (ab.tag=? OR ab.tag LIKE ? ESCAPE '\\')))
           ORDER BY a.id""", (limpo, limpo, "V-" + contendo("-" + limpo)[:-1])).fetchall()
