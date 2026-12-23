"""Ponte com o Fertili 360, o sistema web onde os lançamentos vão parar. Nada aqui acessa o site.

Dois caminhos:

    confrontar   lê a lista de Bovinos exportada de lá em CSV e mostra o que não bate com este banco
    pendentes    os manejos que ainda não foram lançados lá, em blocos prontos para colar na tela de
                 importação do Fertili, com as colunas na ordem dela

Os dois sistemas se ligam pelo chip. O número de controle de lá não serve para isso, porque pode se repetir;
ele fica guardado no perfil (numero_fertili) porque é o que a importação pede na coluna Animal.

Os nomes das colunas foram vistos nas telas do Fertili em 22/12/2026. Ainda não houve colagem nem arquivo
exportado de verdade, então a leitura aceita variações e recusa o que não reconhece.
"""

import csv
import io
import logging
import re
import unicodedata
from collections import Counter
from datetime import date

from inventario import idade
from inventario import manejo as M
from inventario import rebanho as R
from inventario.armazenamento.banco import agora

log = logging.getLogger("inventario.app")


class ErroFertili(ValueError):
    """Arquivo recusado; a mensagem é para o usuário."""


# ======================= confronto =======================
SO_AQUI, SO_LA, REPETIDO, DIFERENTE = "so_aqui", "so_la", "repetido", "diferente"
FINAL_DO_CHIP = 7                   # na tela, o Fertili corta o chip: "...0175742"
COLUNAS = {"numero": ("numero", "numero de controle", "numeracao", "n de controle"),
           "chip": ("eid", "brinco eletronico", "identificacao eletronica"), "sexo": ("sexo",),
           "nascimento": ("nascimento", "data de nascimento"), "situacao": ("situacao",)}


def _simples(texto):
    sem_acento = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", sem_acento.lower()).split())


def ler_bovinos(caminho):
    """A lista exportada, como [{numero, chip, sexo, nascimento}], só com os animais vivos."""
    with open(caminho, "rb") as f:
        bruto = f.read()
    if bruto[:2] == b"PK":
        raise ErroFertili("Este arquivo é do Excel. No Fertili, escolha “Exportar em .csv”.")
    try:
        texto = bruto.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = bruto.decode("cp1252", errors="replace")
    primeira = texto.split("\n", 1)[0]
    linhas = list(csv.reader(io.StringIO(texto, newline=""), delimiter=max(";,\t", key=primeira.count)))
    cabecalho = [_simples(c) for c in linhas[0]] if linhas else []
    onde = {campo: next((cabecalho.index(n) for n in nomes if n in cabecalho), None) for campo, nomes in COLUNAS.items()}
    if onde["numero"] is None or onde["chip"] is None:
        raise ErroFertili("Não achei as colunas Número e EID. Exporte a lista de Bovinos do Fertili em .csv.")
    animais = []
    for linha in linhas[1:]:
        ler = lambda campo: linha[onde[campo]].strip() if onde[campo] is not None and onde[campo] < len(linha) else ""
        if not ler("numero") and not ler("chip") or ler("situacao") and _simples(ler("situacao")) not in ("vivo", "viva", "ativo", "ativa"):
            continue
        chip = ler("chip")
        if re.search(r"\d[.,]?\d*E\+?\d+$", chip, re.I):        # o Excel trocou o chip por 9,01025E+14
            raise ErroFertili("Os chips deste arquivo foram arredondados pelo Excel. Exporte de novo do Fertili e não "
                              "abra o arquivo antes de trazer.")
        animais.append({"numero": ler("numero"), "chip": re.sub(r"\D", "", chip),
                        "sexo": {"m": "M", "f": "F"}.get(_simples(ler("sexo"))[:1], ""), "nascimento": ler("nascimento")})
    if not animais:
        raise ErroFertili("O arquivo não tem nenhum animal.")
    return animais


def _nascimento_difere(daqui, de_la):
    """Compara só até onde os dois têm precisão: 03/2025 combina com 15/03/2025."""
    a, b = idade.ler(daqui), idade.ler(de_la)
    if a is None or b is None:
        return False
    partes = {"ano": 1, "mes": 2, "dia": 3}
    n = min(partes[a[1]], partes[b[1]])
    return a[0].timetuple()[:n] != b[0].timetuple()[:n]


def confrontar(banco, de_la, fazenda_id=None):
    """(diferenças, números a guardar). Cada diferença é {tipo, animal_id, numero, chip, texto}.

    fazenda_id: a fazenda da lista exportada. Só ela conta para "está aqui e não está lá"."""
    daqui = R.buscar_animais(banco)
    por_chip, por_final = {}, {}
    for a in daqui:
        if a["chip"]:
            por_chip[a["chip"]] = a
            por_final.setdefault(a["chip"][-FINAL_DO_CHIP:], []).append(a)
    # o chip que o animal já perdeu: lá ele ainda está com o antigo
    por_id = {a["id"]: a for a in daqui}
    antigos = {t: por_id[i] for t, i in R.brincos_retirados(banco).items() if i in por_id and t not in por_chip}
    unicos = lambda campo: {v: grupo[0] for v, grupo in _agrupar(daqui, campo).items() if len(grupo) == 1}
    por_numero, por_marca = unicos("numero_fertili"), unicos("marca_fogo")
    numeros = Counter(l["numero"].upper() for l in de_la if l["numero"])
    chips = Counter(l["chip"] for l in de_la if l["chip"])
    diferencas, guardar, achados = [], {}, set()

    def anotar(tipo, texto, linha=None, a=None):
        diferencas.append({"tipo": tipo, "animal_id": a["id"] if a else None, "texto": texto,
                           "numero": linha["numero"] if linha else a["numero_fertili"] or a["marca_fogo"],
                           "chip": (linha["chip"] if linha else "") or (a["chip"] if a else "") or ""})

    for l in de_la:
        numero, chip = l["numero"].upper(), l["chip"]
        if numeros[numero] > 1:
            anotar(REPETIDO, f"Número em {numeros[numero]} animais no Fertili", l)
        if chips[chip] > 1:
            anotar(REPETIDO, f"Chip em {chips[chip]} animais no Fertili", l)
        a = por_chip.get(chip)
        if a is None and FINAL_DO_CHIP <= len(chip) < 15:
            mesmos = [x for x in por_final.get(chip[-FINAL_DO_CHIP:], ()) if x["chip"].endswith(chip)]
            a = mesmos[0] if len(mesmos) == 1 else None
        if a is None and chip in antigos:
            a = antigos[chip]
            achados.add(a["id"])
            anotar(DIFERENTE, f"Lá está com o chip antigo. O de agora: {a['chip'] or 'nenhum'}", l, a)
            continue
        if a is None and numeros[numero] == 1:              # o número só vale quando não se repete em nenhum lado
            a = por_numero.get(numero) or por_marca.get(numero)
            if a is not None and chip and a["chip"]:
                anotar(DIFERENTE, f"Chip aqui: {a['chip']}", l, a)
                achados.add(a["id"])
                continue
        if a is None:
            anotar(SO_LA, "Está no Fertili e não está aqui", l)
            continue
        achados.add(a["id"])
        if a["sexo"] and l["sexo"] and a["sexo"] != l["sexo"]:
            anotar(DIFERENTE, f"Aqui é {R.SEXOS[a['sexo']].lower()}, lá é {R.SEXOS[l['sexo']].lower()}", l, a)
        if _nascimento_difere(a["nascimento"], l["nascimento"]):
            anotar(DIFERENTE, f"Nascimento aqui: {a['nascimento']}; lá: {l['nascimento']}", l, a)
        if a["numero_fertili"] and numero and a["numero_fertili"].upper() != numero:
            anotar(DIFERENTE, f"Número do Fertili guardado aqui: {a['numero_fertili']}", l, a)
        elif numero and not a["numero_fertili"] and numeros[numero] == 1 and chips[chip] < 2:
            guardar[a["id"]] = l["numero"]
    for a in daqui:
        if a["id"] not in achados and (not fazenda_id or a["fazenda_id"] == fazenda_id):
            anotar(SO_AQUI, "Está aqui e não está no Fertili", None, a)
    return diferencas, guardar


def _agrupar(animais, campo):
    grupos = {}
    for a in animais:
        if a[campo]:
            grupos.setdefault(a[campo].upper(), []).append(a)
    return grupos


def guardar_numeros(banco, numeros):
    """Põe no perfil o número de controle de lá: {animal_id: número}. Só em quem ainda não tem."""
    guardados = 0
    with banco.transacao():
        for animal_id, numero in numeros.items():
            if not R.animal(banco, animal_id)["numero_fertili"]:
                R.corrigir_animal(banco, animal_id, numero_fertili=numero)
                guardados += 1
    return guardados


# ======================= lançamentos =======================
IMPLANTE, REMOCAO, INSEMINACAO = "Aplicações de Implantes", "Remoções de Implantes", "Inseminações"
SANITARIO, PESAGENS, GESTACAO = "Manejos Sanitários", "Pesagens", "Diagnósticos de Gestação"
CASTRACAO, DESMAME, CIO, ABORTO = "Castrações", "Desmames", "Detecções de Cio", "Abortos"
PARTOS, MONTAS, ESCORES, TONUS = "Partos", "Montas Naturais", "Escores Corporais", "Tônus Uterinos"
OVARIOS, GENETICA, ORDENHAS = "Avaliações Ovarianas", "Manejos de Genética", "Ordenhas"
BRINCO = "Alterações de Brinco Eletrônico"


COLUNAS_DA_TELA = {
    INSEMINACAO: ("Animal", "Data", "Sêmen", "Inseminador", "Muco", "Marca de Bastão", "Observação"),
    SANITARIO: ("Animal", "Data", "Procedimento Sanitário", "Observação"),
    PESAGENS: ("Animal", "Data Peso", "Peso (kg)", "Observação"),
    GESTACAO: ("Animal", "Data", "Resultado", "Exposição", "Período Gestacional"),
    PARTOS: ("Animal", "Data", "Cria 1", "Cria 2", "Observação"), MONTAS: ("Animal", "Data", "Touro"),
    ESCORES: ("Animal", "Data", "Escore", "Observação"), TONUS: ("Animal", "Data", "Escore"),
    OVARIOS: ("Animal", "Data", "Ovário Esquerdo", "Ovário Direito"),
    GENETICA: ("Animal", "Data", "Procedimento", "Escore", "Observação"),
    ORDENHAS: ("Animal", "Data", "Primeira Ordenha (kg)", "Segunda Ordenha (kg)", "Terceira Ordenha (kg)"),
    BRINCO: ("Animal", "Data", "Número", "Observação"),
    **dict.fromkeys((IMPLANTE, REMOCAO, CASTRACAO, DESMAME, CIO, ABORTO), ("Animal", "Data", "Observação"))}


POR_NOME = {"castra": CASTRACAO, "desma": DESMAME, "cio": CIO, "aborto": ABORTO}       # o tipo outro, pelo começo do nome
POR_TIPO = {M.PESAGEM: PESAGENS, M.DIAGNOSTICO: GESTACAO, M.PARTO: PARTOS, M.MONTA: MONTAS, M.ESCORE: ESCORES,
            M.TONUS: TONUS, M.OVARIOS: OVARIOS, M.GENETICA: GENETICA, M.ORDENHA: ORDENHAS,
            M.LUGAR: None, M.MUCO: None}        # o muco vai junto com a inseminação (ver _linha)


def tela_de(banco, m):
    """A tela de importação do Fertili para este manejo; None quando ele só entra à mão."""
    if m["tipo"] == M.IATF:
        dias = M.dias_de(M.protocolo(banco, m["iatf_id"]))
        if m["dia"] == dias[-1]:
            return INSEMINACAO
        if m["dia"] == 0:
            return IMPLANTE
        return REMOCAO if len(dias) == 3 else None      # com mais etapas, não dá para saber em qual sai o implante
    if m["tipo"] == M.OUTRO:
        nome = _simples(m["nome"])
        return next((tela for inicio, tela in POR_NOME.items() if nome.startswith(inicio)), None)
    if m["tipo"] == M.TROCA:
        return BRINCO if m["nome"] == M.CHIP else None
    return POR_TIPO.get(m["tipo"], SANITARIO)


def _linha(tela, m, item, muco=("", "")):
    """As colunas da tela, na ordem dela, sem a primeira (Status), que é do Fertili."""
    animal, data = item["numero_fertili"], f"{date.fromisoformat(m['data']):%d/%m/%Y}"
    resto = " · ".join(p for p in (m["produto"], m["dose"], m["observacao"]) if p)
    if tela == INSEMINACAO:
        return animal, data, m["semen"], m["inseminador"], *muco, resto
    if tela == SANITARIO:
        cura = m["tipo"] == M.CURA
        extra = (m["produto"] if cura else "", m["dose"], "" if cura else m["motivo"], m["observacao"])
        return animal, data, m["motivo"] if cura else m["produto"], " · ".join(p for p in extra if p)
    if tela == PESAGENS:
        return animal, data, item["valor"], m["observacao"]
    if tela == GESTACAO:
        resultado, _, dias = item["valor"].partition(" ")
        return animal, data, resultado, "", dias.removesuffix(" dias")
    if tela == MONTAS:
        return animal, data, m["produto"]
    if tela in (PARTOS, ESCORES, TONUS, OVARIOS, GENETICA, ORDENHAS):
        partes = M.partes_do_valor(m["tipo"], item["valor"])
        return (animal, data, *((m["produto"],) if tela == GENETICA else ()), *partes,
                *((m["observacao"],) if "Observação" in COLUNAS_DA_TELA[tela] else ()))
    if tela == BRINCO:
        return animal, data, item["valor"], f"Brinco {m['motivo'].lower()}"
    return animal, data, resto


def _muco(banco, m, item):
    """O muco e a marca de bastão anotados neste animal no mesmo trabalho da inseminação."""
    juntos = [x for x in M.do_trabalho(banco, m) if x["tipo"] == M.MUCO]
    achado = next(iter(M.itens_do_animal(banco, juntos, item["animal_id"]).values()), None) if juntos else None
    return M.partes_do_valor(M.MUCO, achado["valor"]) if achado else ("", "")


def _itens_da_inseminacao(banco, m):
    """{animal_id: item da inseminação feita no mesmo trabalho deste muco}. Vazio se m não é de muco."""
    if m["tipo"] != M.MUCO:
        return {}
    return {i["animal_id"]: i for x in M.do_trabalho(banco, m) if tela_de(banco, x) == INSEMINACAO for i in M.itens(banco, x["id"])}


def pendentes(banco):
    """Um bloco por manejo finalizado que ainda tem animal por lançar, o mais antigo primeiro.

    [{id, tela, linhas, itens, sem_numero, repetidos}]. Quem está sem número do Fertili, ou com um número que
    está em mais de um animal, fica fora do bloco e continua pendente. tela None: só à mão, sem linhas.
    O muco que ainda vai na linha da inseminação não aparece de novo num bloco próprio."""
    repetidos = {n for n, grupo in _agrupar(R.buscar_animais(banco, situacao=None), "numero_fertili").items() if len(grupo) > 1}
    blocos = []
    for m in reversed(M.listar(banco)):
        itens = [i for i in reversed(M.itens(banco, m["id"])) if not i["fertili_em"]] if m["fim"] else []
        inseminados = _itens_da_inseminacao(banco, m) if itens else {}
        itens = [i for i in itens if i["animal_id"] not in inseminados or inseminados[i["animal_id"]]["fertili_em"]]
        if not itens:
            continue
        tela = tela_de(banco, m)
        com = [i for i in itens if i["numero_fertili"]]
        prontos = [i for i in com if i["numero_fertili"].upper() not in repetidos]
        blocos.append({"id": m["id"], "tela": tela, "itens": [i["id"] for i in (prontos if tela else itens)],
                       "linhas": [_linha(tela, m, i, _muco(banco, m, i) if tela == INSEMINACAO else ("", "")) for i in prontos] if tela else [],
                       "sem_numero": len(itens) - len(com), "repetidos": len(com) - len(prontos)})
    return blocos


def para_colar(linhas):
    """O bloco como a área de transferência de uma planilha: colunas por tab, uma linha por animal."""
    return "\n".join("\t".join(" ".join(str(v).split()) for v in linha) for linha in linhas)


def lancados(banco):
    """Os manejos que já têm animal lançado lá, o mais novo primeiro: [{id, tela, itens}]."""
    blocos = []
    for m in M.listar(banco):
        itens = [i for i in M.itens(banco, m["id"]) if i["fertili_em"]]
        inseminados = _itens_da_inseminacao(banco, m) if itens else {}
        itens = [i["id"] for i in itens if i["animal_id"] not in inseminados]
        if itens:
            blocos.append({"id": m["id"], "tela": tela_de(banco, m), "itens": itens})
    return blocos


def marcar_lancados(banco, itens, lancado=True):
    """Anota que estes animais de um manejo já foram lançados lá, para não lançar duas vezes.
    O muco vai na linha da inseminação, e por isso é marcado e desmarcado com ela."""
    marcados = set(itens)
    mucos = [i["id"] for m in M.listar(banco) if m["tipo"] == M.MUCO
             for inseminados in [_itens_da_inseminacao(banco, m)] for i in M.itens(banco, m["id"])
             if i["animal_id"] in inseminados and inseminados[i["animal_id"]]["id"] in marcados]
    with banco.transacao():
        banco.con.executemany("UPDATE manejo_animais SET fertili_em=? WHERE id=?",
                              [(agora() if lancado else "", i) for i in (*itens, *mucos)])
    log.info("Fertili: %d lançamento(s) %s", len(itens), "marcados" if lancado else "desmarcados")
