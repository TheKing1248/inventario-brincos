"""Os manejos e os perfis na troca com o celular (o arquivo, a verificação e o resto estão em celular.py).

Regras:
    - o manejo é reconhecido pela chave dele: importar de novo não duplica;
    - manejo só chega finalizado, e o que está em andamento aqui não é afetado;
    - o animal é achado pelo brinco ou pela marca de fogo; se não existe aqui, o perfil é criado com a data do campo;
    - animal que já passou nesta etapa da IATF, ou que aqui consta como macho, fica de fora dela e é contado em sem_efeito;
    - a troca de brinco entra antes do resto, porque depois dela o celular chama o animal pelo brinco novo. A que não
      serve aqui (o brinco já é de outro animal, ou já foi trocado neste computador) não entra, fica anotada no
      histórico do animal, e as leituras do brinco novo neste arquivo continuam sendo dele;
    - o manejo em que nenhum animal pôde entrar não é gravado, mas a chave dele é, para o celular parar de mandar;
    - lote: se o animal mudou de lote ou de fazenda aqui depois, fica onde está, e isso também é anotado;
    - as listas de manejo guardadas vêm e vão, reconhecidas pela chave (ver conjuntos.py);
    - perfil: campo vazio nunca apaga, e o que mudou nos dois lados espera a escolha na tela (ver divergencias.py).
      O número do brinco e a marca de fogo entram em quem ainda não tem.
"""

import logging
from datetime import date

from inventario import conjuntos
from inventario import identificacao as ID
from inventario import manejo as M
from inventario import rebanho as R
from inventario.armazenamento import celular
from inventario.armazenamento import divergencias as D
from inventario.bastao.protocolo import extrair_tag, problema_da_linha

log = logging.getLogger("inventario.app")

HISTORICO = 20                      # manejos de cada animal que vão para o celular
CAMPOS_DO_PERFIL = ("categoria", "sexo", "nascimento", "raca")


# ------------------------- computador -> celular -------------------------
def exportar(banco):
    """O que o celular precisa para lançar manejos: as IATFs em andamento, com quem passou em cada etapa, o
    histórico de cada animal, o que já foi digitado (para sugerir) e as chaves do que já chegou."""
    iatfs = [{"chave": p["chave"], "nome": p["nome"], "dias": M.dias_de(p), "d0": p["d0"],
              "etapas": {str(d): sorted(M.na_etapa(banco, p["id"], d)) for d in M.dias_de(p)}}
             for p in M.protocolos(banco)]
    historico = {}
    for animal_id, in banco.con.execute("SELECT DISTINCT animal_id FROM manejo_animais"):
        historico[str(animal_id)] = [{"data": m["data"], "texto": M.descrever(m, m["valor"])}
                                     for m in M.do_animal(banco, animal_id)[:HISTORICO]]
    return {"conjuntos": conjuntos.listar(banco), "conjuntos_apagados": conjuntos.apagados(banco), "iatfs": iatfs, "manejos_do_animal": historico,
            "manejos_feitos": feitos(banco),
            "manejos_recebidos": [r[0] for r in banco.con.execute(
                "SELECT chave FROM manejos UNION SELECT chave FROM manejos_apagados")],
            "sugestoes": {"produtos": {t: M.valores_usados(banco, "produto", t) for t in M.TIPOS},
                          **{f"{c}s": M.valores_usados(banco, c) for c in ("dose", "motivo", "nome")},
                          "semens": M.valores_usados(banco, "semen"), "inseminadores": M.valores_usados(banco, "inseminador")}}


def feitos(banco):
    """Todos os manejos finalizados, para o Histórico do celular mostrar o mesmo que o daqui. Campo opcional: o
    aplicativo anterior a ele o ignora. O lote é o dia de curral (os feitos juntos têm o mesmo); os animais vão como
    [número, valor], sem repetir nome de campo, porque são muitos."""
    animais = {}
    for manejo_id, animal_id, valor in banco.con.execute("SELECT manejo_id, animal_id, valor FROM manejo_animais ORDER BY id"):
        animais.setdefault(manejo_id, []).append([animal_id, valor or ""])
    return [{"chave": m["chave"], "lote": m["lote"] or "", "tipo": m["tipo"], "titulo": M.titulo(m), "produto": m["produto"] or "",
             "data": m["data"], "fazenda": m["fazenda"] or "", "animais": animais[m["id"]]}
            for m in sorted(M.listar(banco), key=lambda m: m["id"]) if m["fim"] and m["id"] in animais]


# ------------------------- celular -> computador -------------------------
def importar(banco, conteudo, ultimo_animal, total, trocas):
    """Roda dentro da transação de celular.importar: um erro desfaz o arquivo inteiro.
    ultimo_animal: o maior número de animal antes deste arquivo; acima dele, foi este arquivo que cadastrou.
    trocas: o que importar_trocas devolveu."""
    protocolos = {p.get("chave"): p for p in conteudo.get("iatfs") or ()}
    lugares = []
    for m in _em_ordem(conteudo):
        if m.get("tipo") == M.LUGAR:
            if gravado := _gravar_manejo(banco, m, protocolos):
                lugares.append((gravado, m["animais"]))
        elif m.get("tipo") != M.TROCA:
            _importar_manejo(banco, m, protocolos, total, trocas)
    _importar_lugares(banco, lugares, total, trocas)
    for p in conteudo.get("perfis") or ():
        _importar_perfil(banco, p, ultimo_animal, total, trocas)
    for c in conteudo.get("conjuntos") or ():
        try:
            if not isinstance(c, dict) or not D.CHAVE.match(str(c.get("chave") or "")):
                raise M.ErroManejo("sem chave")
            conjuntos.receber(banco, c)
        except M.ErroManejo as e:
            total["ignoradas"] += 1
            log.warning("Lista de manejos do celular ignorada (%s): %r", e, c)


def importar_trocas(banco, conteudo, total):
    """As trocas de brinco, na ordem em que foram feitas. Devolve as que não entraram: {brinco novo: (animal, quando)}.
    As de um manejo que já chegou também estão nela: o celular ainda chama o animal pelo brinco novo."""
    abertos, itens, recusadas, lidos = [], [], {}, set()
    for m in _em_ordem(conteudo):
        if m.get("tipo") != M.TROCA:
            continue
        gravado = _gravar_manejo(banco, m, {})
        if gravado:
            abertos.append(gravado)
        itens += [(gravado, m, i) for i in m.get("animais") or ()]
    for manejo, m, item in sorted(itens, key=lambda t: str(t[2].get("feito_em") or "")):
        if manejo is None:
            _lembrar_troca(banco, m, item, recusadas)
        elif _importar_troca(banco, manejo, item, recusadas, total):
            lidos.add(manejo["id"])
    for manejo in abertos:
        _concluir(banco, manejo, total, manejo["id"] in lidos)
    return recusadas


def _importar_lugares(banco, lugares, total, trocas):
    """Os lotes, na ordem em que foram postos: um animal pode ter passado por mais de um no mesmo trabalho."""
    vistos, lidos = {manejo["id"]: set() for manejo, _animais in lugares}, set()
    itens = [(manejo, item) for manejo, animais in lugares for item in animais]
    for manejo, item in sorted(itens, key=lambda par: str(par[1].get("feito_em") or "")):
        if _importar_animal(banco, manejo, item, vistos[manejo["id"]], total, trocas):
            lidos.add(manejo["id"])
    for manejo, _animais in lugares:
        _concluir(banco, manejo, total, manejo["id"] in lidos)


def _em_ordem(conteudo):
    return sorted(conteudo.get("manejos") or (), key=lambda m: m.get("inicio") or "")


def _recusar(motivo):
    raise celular.ErroCelular(f"Um manejo chegou {motivo}. Nada foi importado. Envie de novo do celular.")


def _dia_valido(texto):
    try:
        return date.fromisoformat(texto or "").isoformat() == texto
    except (TypeError, ValueError):
        return False


def _importar_manejo(banco, m, protocolos, total, trocas):
    manejo = _gravar_manejo(banco, m, protocolos)
    if manejo is None:
        return
    vistos = set(M.na_etapa(banco, manejo["iatf_id"], manejo["dia"])) if manejo["tipo"] == M.IATF else set()
    lidos = [_importar_animal(banco, manejo, item, vistos, total, trocas) for item in m["animais"]]
    _concluir(banco, manejo, total, any(lidos))


def _concluir(banco, manejo, total, lido):
    """lido: algum animal chegou sem erro, mesmo que não tenha entrado."""
    if not M.manejo(banco, manejo["id"])["animais"]:
        if lido:                                    # mandar de novo daria no mesmo, e repetiria o aviso no histórico
            banco.con.execute("INSERT OR IGNORE INTO manejos_apagados VALUES (?)", (manejo["chave"],))
        M.apagar_vazio(banco, manejo)
        return
    total["manejos"] += 1
    if manejo["tipo"] == M.IATF and manejo["dia"] == M.dias_de(M.protocolo(banco, manejo["iatf_id"]))[-1] \
            and not M.faltando(banco, manejo["id"]):
        M.encerrar_iatf(banco, manejo["iatf_id"])


def _gravar_manejo(banco, m, protocolos):
    """O manejo gravado, ainda sem os animais, ou None se ele já chegou ou não tem nenhum."""
    chave, tipo = m.get("chave") or "", m.get("tipo")
    if not D.CHAVE.match(chave) or tipo not in M.TIPOS:
        _recusar("sem identificação")
    if not (_dia_valido(m.get("data")) and celular._data_valida(m.get("inicio")) and celular._data_valida(m.get("fim"))):
        _recusar("sem data")
    if banco.con.execute("SELECT 1 FROM manejos WHERE chave=? UNION SELECT 1 FROM manejos_apagados WHERE chave=?",
                         (chave, chave)).fetchone():
        return None
    if not m.get("animais"):
        return None
    valores = {c: celular._limpo(m.get(c)) for c in M.CAMPOS}
    campo, _recado = M.OBRIGATORIO.get(tipo, (None, ""))
    if campo and not valores[campo]:
        _recusar("incompleto")
    fazenda_id, _nome = celular._fazenda(banco, M.TIPOS[tipo], m, "O manejo")
    iatf_id = dia = None
    if tipo == M.IATF:
        iatf_id, dia = _protocolo(banco, protocolos.get(m.get("iatf")) or {"chave": m.get("iatf")}), m.get("dia")
        if dia not in M.dias_de(M.protocolo(banco, iatf_id)):
            _recusar("com uma etapa que não existe na IATF")
    hoje = date.today().isoformat()
    manejo_id = banco.con.execute(
        f"INSERT INTO manejos (chave, tipo, {', '.join(M.CAMPOS)}, iatf_id, dia, fazenda_id, categoria, data, inicio, fim, lote, na_lista) "
        f"VALUES ({','.join('?' * (len(M.CAMPOS) + 11))})",
        (chave, tipo, *valores.values(), iatf_id, dia, fazenda_id, celular._limpo(m.get("categoria")), min(m["data"], hoje),
         m["inicio"], m["fim"], m["lote"] if D.CHAVE.match(str(m.get("lote") or "")) else chave,
         int(tipo != M.TROCA))).lastrowid
    return M.manejo(banco, manejo_id)


def _protocolo(banco, p):
    """O id da IATF. Cria a que começou no campo."""
    existe = banco.con.execute("SELECT id FROM iatf WHERE chave=?", (p.get("chave"),)).fetchone()
    if existe:
        return existe["id"]
    dias = p.get("dias")
    if not D.CHAVE.match(p.get("chave") or "") or not _dia_valido(p.get("d0")) or not isinstance(dias, list):
        _recusar("de uma IATF que não está neste computador")
    try:
        dias = M.ler_dias(",".join(map(str, dias)))
    except M.ErroManejo:
        _recusar("com as etapas da IATF erradas")
    return banco.con.execute("INSERT INTO iatf (chave, nome, dias, d0, criado_em) VALUES (?,?,?,?,?)", (
        p["chave"], celular._limpo(p.get("nome")) or "IATF do celular", ",".join(map(str, dias)), p["d0"],
        M.agora())).lastrowid


def _quando(manejo, item):
    quando = celular._ate_agora(item["feito_em"])
    # lançado depois: vale o dia em que foi feito
    return quando if quando[:10] == manejo["data"] else f"{manejo['data']} 12:00:00"


def _nao_aplicado(banco, animal_id, texto, quando, total):
    total["sem_efeito"] += 1
    R.anotar(banco, animal_id, texto, quando)
    log.warning("Animal %s: %s", animal_id, texto)


def _ler_troca(item):
    """(chip, brinco numerado, marca de fogo, brinco novo) de uma troca, ou None se ela tem erro."""
    chip, visual, novo, bruto = (str(item.get(c) or "") for c in ("chip", "visual", "valor", "linha_do_bastao"))
    marca = celular._limpo(item.get("marca_fogo"))
    if (not celular._data_valida(item.get("feito_em")) or not ID.chave_valida(novo) or chip and extrair_tag(chip) != chip
            or visual and not ID.e_visual(visual) or not (chip or visual or marca) or novo in (chip, visual)
            or bruto and (problema_da_linha(bruto) or extrair_tag(bruto) != novo)):
        return None
    return chip, visual, marca, novo


def _lembrar_troca(banco, m, item, recusadas):
    """Uma troca que já tinha chegado: se ela não vale aqui, o brinco novo continua levando ao animal que o recebeu lá."""
    if (lida := _ler_troca(item)) is None:
        return
    chip, visual, marca, novo = lida
    entrou = banco.con.execute("SELECT 1 FROM manejo_animais i JOIN manejos m ON m.id=i.manejo_id WHERE m.chave=? AND i.valor=?",
                               (m["chave"], novo)).fetchone()
    if entrou:
        return
    animal_id = celular._achar_animal(banco, chip, visual, marca, item.get("animal"), recusadas, item["feito_em"])
    if animal_id is not None:
        recusadas[novo] = (animal_id, item["feito_em"])


def _importar_troca(banco, manejo, item, recusadas, total):
    """Devolve False se ela tem erro."""
    lida = _ler_troca(item)
    if (lida is None or manejo["motivo"] not in M.MOTIVOS_DA_TROCA
            or manejo["nome"] != (M.NUMERO if ID.e_visual(lida[3]) else M.CHIP)):
        total["ignoradas"] += 1
        log.warning("Troca de brinco do celular ignorada: %r", item)
        return False
    chip, visual, marca, novo = lida
    quando, qual = _quando(manejo, item), "visual" if ID.e_visual(novo) else "chip"
    try:
        animal_id = celular._achar_animal(banco, chip, visual, marca, item.get("animal"), recusadas, item["feito_em"])
        if animal_id is None:                       # cadastrado no campo, antes de perder o brinco
            animal_id = R.identificar_animal(banco, manejo["fazenda_id"], chip=chip or None, visual=visual or None,
                                             marca_fogo=marca, categoria=manejo["categoria"], quando=quando)["animal_id"]
            total["animais"] += 1
    except R.ErroRebanho as e:
        total["sem_efeito"] += 1
        log.warning("Troca de brinco do celular, animal de fora (%s): %r", e, item)
        return True
    a, antigo = R.animal(banco, animal_id), visual if qual == "visual" else chip
    try:
        M.conferir_animal(manejo, a)
        if (a[qual] or "") not in (antigo, novo):
            raise R.ErroRebanho("o brinco dele já tinha mudado neste computador")
        M.gravar_animal(banco, manejo, animal_id, antigo, quando, valor=novo)
    except R.ErroRebanho as e:
        if a[qual] != novo:
            recusadas[novo] = (animal_id, item["feito_em"])
            _nao_aplicado(banco, animal_id, f"Troca para o brinco {ID.formatar(novo)}, feita no celular, não entrou: {e}", quando, total)
    return True


def _importar_animal(banco, manejo, item, vistos, total, trocas):
    """Devolve False se a linha tem erro. O animal que não pode entrar no manejo não é um erro."""
    chip, visual, bruto = item.get("chip") or "", item.get("visual") or "", item.get("linha_do_bastao") or ""
    marca = celular._limpo(item.get("marca_fogo"))
    if (not celular._data_valida(item.get("feito_em")) or chip and extrair_tag(chip) != chip or visual and not ID.e_visual(visual)
            or bruto and (problema_da_linha(bruto) or extrair_tag(bruto) != chip)):
        total["ignoradas"] += 1
        log.warning("Manejo do celular, animal ignorado: %r", item)
        return False
    valor = ""
    if manejo["tipo"] in M.COM_VALOR:
        try:
            valor = M.ler_valor(manejo["tipo"], item.get("valor"))
        except M.ErroManejo:
            total["ignoradas"] += 1
            log.warning("Manejo do celular, animal sem o peso ou o resultado: %r", item)
            return False
    quando, perfil_novo = _quando(manejo, item), ""
    so_femea = manejo["tipo"] in M.SO_FEMEA
    try:
        animal_id = celular._achar_animal(banco, chip, visual, marca, item.get("animal"), trocas, item["feito_em"])
        if animal_id is None:
            feito = R.identificar_animal(
                banco, manejo["fazenda_id"], chip=chip or None, visual=visual or None, marca_fogo=marca,
                categoria=manejo["categoria"], sexo="F" if so_femea else "", quando=celular._ate_agora(item["feito_em"]))
            animal_id = feito["animal_id"]
            total["animais"] += 1
            # para "Tirar deste manejo" poder tirar também o perfil, só quando ele tem um brinco e mais nada
            perfil_novo = feito["brincos"][0][1] if chip and not visual and not marca else ""
        if so_femea and R.animal(banco, animal_id)["sexo"] == "M":
            raise R.ErroRebanho("Manejo de fêmea em animal que consta como macho")
    except R.ErroRebanho as e:                      # por exemplo, um brinco que aqui consta como vendido
        total["sem_efeito"] += 1
        log.warning("Manejo do celular, animal de fora (%s): %r", e, item)
        return True
    if animal_id in vistos:
        total["sem_efeito"] += 1
        return True
    vistos.add(animal_id)
    if manejo["tipo"] == M.LUGAR and _mudou_de_lugar(banco, animal_id, manejo, item, quando):
        _nao_aplicado(banco, animal_id, f"Lote {manejo['nome']}, posto no celular, não entrou: o animal já tinha mudado neste computador",
                      quando, total)
        return True
    if manejo["tipo"] == M.LUGAR and (situacao := R.animal(banco, animal_id)["situacao"]) != "rebanho":
        _nao_aplicado(banco, animal_id, f"Lote {manejo['nome']}, posto no celular, não entrou: aqui o animal consta como {situacao}",
                      quando, total)
        return True
    M.gravar_animal(banco, manejo, animal_id, chip or visual, quando, perfil_novo, valor)
    return True


def _mudou_de_lugar(banco, animal_id, manejo, item, quando):
    """O animal foi posto noutro lote ou noutra fazenda aqui, sem o celular saber?"""
    a = R.animal(banco, animal_id)
    if a["fazenda_id"] != manejo["fazenda_id"] and banco.con.execute(
            "SELECT 1 FROM eventos_animal WHERE animal_id=? AND tipo=? AND data>?", (animal_id, R.TRANSFERENCIA, quando)).fetchone():
        return True
    antes = item.get("lote_antes")
    return antes is not None and (a["lote"] or "").casefold() not in (celular._limpo(antes).casefold(), manejo["nome"].casefold())


def _importar_perfil(banco, p, ultimo_animal, total, trocas):
    chip, visual, marca = p.get("chip") or "", p.get("visual") or "", celular._limpo(p.get("marca_fogo"))
    if not celular._data_valida(p.get("alterado_em")):
        total["ignoradas"] += 1
        return
    antes, alterado_em = D.valores_de_antes(p), celular._ate_agora(p["alterado_em"])
    # se o número ou a marca foi o que mudou, o animal está aqui com o de antes
    animal_id = celular._achar_animal(banco, chip, antes.get("visual", visual), antes.get("marca_fogo", marca), p.get("animal"),
                                      trocas, p["alterado_em"])
    if animal_id is None:
        animal_id = celular._achar_animal(banco, "", visual, marca, p.get("animal"))
    if animal_id is None:                           # fica no celular até o animal existir aqui
        total["sem_efeito"] += 1
        return
    a, mudou = R.animal(banco, animal_id), False
    campos = {c: celular._limpo(p.get(c)) for c in CAMPOS_DO_PERFIL}
    if visual and ("visual" in antes or not a["visual"]):
        campos["visual"] = visual
    if marca and ("marca_fogo" in antes or not a["marca_fogo"]):
        campos["marca_fogo"] = marca
    ja_mandou = D.receber(banco, p, D.ANIMAL, animal_id, {c: v for c, v in campos.items() if v})
    if ja_mandou is None:
        return
    gravar, perguntar = {}, {}
    for c, v in campos.items():
        do_arquivo = a[c] if animal_id > ultimo_animal else ""
        fazer = D.o_que_fazer(v, a[c], (antes.get(c), ja_mandou.get(c), do_arquivo))
        if fazer:
            (gravar if fazer == "gravar" else perguntar)[c] = v
    categoria = gravar.get("categoria") or perguntar.get("categoria") or ""
    if ("categoria" in perguntar or "sexo" in perguntar) and R.SEXO_DA_CATEGORIA.get(categoria.capitalize()):
        # a categoria diz o sexo: os dois são uma pergunta só, para não sobrar uma "vaca macho"
        gravar.pop("categoria", None)
        gravar.pop("sexo", None)
        perguntar.pop("sexo", None)
        perguntar["categoria"] = categoria
    for c, v in perguntar.items():
        total["divergencias"] += D.guardar(banco, D.ANIMAL, animal_id, c, v, alterado_em, a[c], a["atualizado_em"])
    passos = []                                     # cada um vale sozinho: recusar o número não perde a categoria
    if "visual" in gravar:
        passos.append((("visual",), lambda: _por_numero(banco, a, gravar["visual"])))
    if "marca_fogo" in gravar:
        passos.append((("marca_fogo",), lambda: _por_marca(banco, a, gravar["marca_fogo"])))
    ficha = {c: gravar[c] for c in CAMPOS_DO_PERFIL if c in gravar}
    if ficha:
        passos.append((ficha, lambda: R.corrigir_animal(banco, animal_id, **ficha)))
    for alterados, passo in passos:
        try:
            mudou = bool(passo()) or mudou
        except R.ErroRebanho as e:
            # o celular vai parar de mandar: sem a pergunta, o que foi escrito lá se perderia
            log.warning("Perfil do celular não mudou o animal %s: %s", animal_id, e)
            for c in alterados:
                total["divergencias"] += D.guardar(banco, D.ANIMAL, animal_id, c, gravar[c], alterado_em, a[c] or "",
                                                   a["atualizado_em"])
        else:
            for c in alterados:
                D.encerrar(banco, D.ANIMAL, animal_id, c)
    total["perfis"] += mudou


def _por_numero(banco, a, visual):
    """O número num animal que não tinha, ou a correção do que só mudou no celular."""
    if not a["visual"]:
        return R.completar_identificacao(banco, a["id"], visual)
    R.trocar_numero(banco, a["id"], visual)
    return True


def _por_marca(banco, a, marca):
    if not a["marca_fogo"]:
        return R.completar_identificacao(banco, a["id"], None, marca)
    return R.corrigir_animal(banco, a["id"], marca_fogo=marca)
