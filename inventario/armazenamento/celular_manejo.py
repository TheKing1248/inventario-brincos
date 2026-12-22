"""Os manejos e os perfis na troca com o celular (o arquivo, a verificação e o resto estão em celular.py).

Regras:
    - o manejo é reconhecido pela chave dele: importar de novo não duplica;
    - manejo só chega finalizado, e o que está em andamento aqui não é afetado;
    - o animal é achado pelo brinco ou pela marca de fogo; se não existe aqui, o perfil é criado com a data do campo;
    - animal que já passou nesta etapa da IATF, ou que aqui consta como macho, fica de fora dela e é contado em sem_efeito;
    - perfil: campo vazio nunca apaga, e o que mudou nos dois lados espera a escolha na tela (ver divergencias.py).
      O número do brinco e a marca de fogo entram em quem ainda não tem.
"""

import logging
from datetime import date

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
    return {"iatfs": iatfs, "manejos_do_animal": historico,
            "manejos_recebidos": [r[0] for r in banco.con.execute(
                "SELECT chave FROM manejos UNION SELECT chave FROM manejos_apagados")],
            "sugestoes": {"produtos": {t: M.valores_usados(banco, "produto", t) for t in M.TIPOS},
                          **{f"{c}s": M.valores_usados(banco, c) for c in ("dose", "motivo", "nome")},
                          "semens": M.valores_usados(banco, "semen"), "inseminadores": M.valores_usados(banco, "inseminador")}}


# ------------------------- celular -> computador -------------------------
def importar(banco, conteudo, ultimo_animal, total):
    """Roda dentro da transação de celular.importar: um erro desfaz o arquivo inteiro.
    ultimo_animal: o maior número de animal antes deste arquivo; acima dele, foi este arquivo que cadastrou."""
    protocolos = {p.get("chave"): p for p in conteudo.get("iatfs") or ()}
    for m in sorted(conteudo.get("manejos") or (), key=lambda m: m.get("inicio") or ""):
        _importar_manejo(banco, m, protocolos, total)
    for p in conteudo.get("perfis") or ():
        _importar_perfil(banco, p, ultimo_animal, total)


def _recusar(motivo):
    raise celular.ErroCelular(f"Um manejo chegou {motivo}. Nada foi importado. Envie de novo do celular.")


def _dia_valido(texto):
    try:
        return date.fromisoformat(texto or "").isoformat() == texto
    except (TypeError, ValueError):
        return False


def _importar_manejo(banco, m, protocolos, total):
    chave, tipo = m.get("chave") or "", m.get("tipo")
    if not D.CHAVE.match(chave) or tipo not in M.TIPOS:
        _recusar("sem identificação")
    if not (_dia_valido(m.get("data")) and celular._data_valida(m.get("inicio")) and celular._data_valida(m.get("fim"))):
        _recusar("sem data")
    if banco.con.execute("SELECT 1 FROM manejos WHERE chave=? UNION SELECT 1 FROM manejos_apagados WHERE chave=?",
                         (chave, chave)).fetchone():
        return
    if not m.get("animais"):
        return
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
        f"INSERT INTO manejos (chave, tipo, {', '.join(M.CAMPOS)}, iatf_id, dia, fazenda_id, categoria, data, inicio, fim) "
        f"VALUES ({','.join('?' * (len(M.CAMPOS) + 9))})",
        (chave, tipo, *valores.values(), iatf_id, dia, fazenda_id, celular._limpo(m.get("categoria")), min(m["data"], hoje),
         m["inicio"], m["fim"])).lastrowid
    manejo = M.manejo(banco, manejo_id)
    vistos = set(M.na_etapa(banco, iatf_id, dia)) if tipo == M.IATF else set()
    for item in m["animais"]:
        _importar_animal(banco, manejo, item, vistos, total)
    if M.manejo(banco, manejo_id)["animais"]:
        total["manejos"] += 1
        if tipo == M.IATF and dia == M.dias_de(M.protocolo(banco, iatf_id))[-1] and not M.faltando(banco, manejo_id):
            M.encerrar_iatf(banco, iatf_id)
    else:
        M.apagar_vazio(banco, manejo)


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


def _importar_animal(banco, manejo, item, vistos, total):
    chip, visual, bruto = item.get("chip") or "", item.get("visual") or "", item.get("linha_do_bastao") or ""
    marca = celular._limpo(item.get("marca_fogo"))
    if (not celular._data_valida(item.get("feito_em")) or chip and extrair_tag(chip) != chip or visual and not ID.e_visual(visual)
            or bruto and (problema_da_linha(bruto) or extrair_tag(bruto) != chip)):
        total["ignoradas"] += 1
        log.warning("Manejo do celular, animal ignorado: %r", item)
        return
    valor = ""
    if manejo["tipo"] in M.COM_VALOR:
        try:
            valor = M.ler_valor(manejo["tipo"], item.get("valor"))
        except M.ErroManejo:
            total["ignoradas"] += 1
            log.warning("Manejo do celular, animal sem o peso ou o resultado: %r", item)
            return
    quando, perfil_novo = celular._ate_agora(item["feito_em"]), ""
    if quando[:10] != manejo["data"]:               # lançado depois: vale o dia em que foi feito
        quando = f"{manejo['data']} 12:00:00"
    so_femea = manejo["tipo"] in M.SO_FEMEA
    try:
        animal_id = celular._achar_animal(banco, chip, visual, marca, item.get("animal"))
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
        return
    if animal_id in vistos:
        total["sem_efeito"] += 1
        return
    vistos.add(animal_id)
    M.gravar_animal(banco, manejo, animal_id, chip or visual, quando, perfil_novo, valor)


def _importar_perfil(banco, p, ultimo_animal, total):
    chip, visual, marca = p.get("chip") or "", p.get("visual") or "", celular._limpo(p.get("marca_fogo"))
    if not celular._data_valida(p.get("alterado_em")):
        total["ignoradas"] += 1
        return
    antes, alterado_em = D.valores_de_antes(p), celular._ate_agora(p["alterado_em"])
    # se o número ou a marca foi o que mudou, o animal está aqui com o de antes
    animal_id = celular._achar_animal(banco, chip, antes.get("visual", visual), antes.get("marca_fogo", marca), p.get("animal"))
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
