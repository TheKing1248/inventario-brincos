"""Cor, som e frase de cada resultado. A cor é só um nome; o tom exato fica em web/estilo.css."""

from decimal import ROUND_HALF_UP, Decimal

from inventario import contagem as C
from inventario import estoque as E
from inventario import idade
from inventario import identificacao as ID
from inventario import manejo as M

# cores do painel
ESPERA = "espera"           # nada lido ainda: o tom escuro da própria página
OK = "ok"                   # verde: deu certo
SAIDA = "saida"             # roxo: saiu, foi apagado ou desfeito
REPETIDO = "repetido"       # amarelo: atenção, nada mudou
NOVO = "novo"               # azul: brinco desconhecido ou informação
ERRO = "erro"               # vermelho

MODOS = {  # modo: (nome, palavra do contador)
    "entrada": ("Entrada", "adicionados"),
    "saida": ("Saída", "removidos"),
    "conferencia": ("Conferência", "conferidos"),
}

# resultado da leitura no estoque: (cor, som, frase)
RESULTADOS = {
    E.ADICIONADO: (OK, "ok", "Entrou no estoque"),
    E.READICIONADO: (OK, "ok", "Voltou ao estoque"),
    E.JA_NO_ESTOQUE: (REPETIDO, "repetido", "Já estava no estoque"),
    E.REMOVIDO: (SAIDA, "ok", "Saiu do estoque"),
    E.JA_FORA: (REPETIDO, "repetido", "Já estava fora do estoque"),
    E.ENCONTRADO: (OK, "ok", "Está no estoque"),
    E.INATIVO: (ERRO, "erro", "Consta fora do estoque"),
    E.NAO_CADASTRADO: (NOVO, "novo", "Não cadastrado"),
    E.JA_LIDO: (REPETIDO, "repetido", "Já lido nesta sessão"),
    E.NO_ANIMAL: (ERRO, "erro", "Está num animal, nada mudou"),
}
# resultados de leitura que contam como "feito" no resumo de um lote
COM_EFEITO = (E.ADICIONADO, E.READICIONADO, E.REMOVIDO, E.ENCONTRADO)

# resultado da leitura na contagem do rebanho
CONTAGEM = {
    C.CONTADO: (OK, "ok", "Contado"),
    C.OUTRO_LOTE: (REPETIDO, "novo", "De outro lote"),
    C.OUTRA_FAZENDA: (REPETIDO, "novo", "De outra fazenda"),
    C.SEM_ANIMAL: (ERRO, "erro", "Chip sem animal"),
    C.JA_CONTADO: (REPETIDO, "repetido", "Já contado"),
}

# resultado da leitura num manejo: (cor, som, detalhe). A frase é o próprio manejo ("IATF D8", "Vacina Aftosa")
MANEJO = {
    M.FEITO: (OK, "ok", ""),
    M.PERFIL_NOVO: (OK, "novo", "Animal novo, perfil criado"),
    M.FORA_DO_D0: (REPETIDO, "novo", "Gravado, mas não passou no D0"),
    M.JA_FEITO: (REPETIDO, "repetido", "Já passou, nada mudou"),
}

PERGUNTAS = {M.PESAGEM: "Qual o peso?", M.DIAGNOSTICO: "Prenha ou vazia?", M.PARTO: "Qual a cria?", M.ESCORE: "Qual o escore?",
             M.TONUS: "Qual o tônus?", M.OVARIOS: "Como estão os ovários?", M.MUCO: "Muco e marca de bastão?",
             M.GENETICA: "Qual o resultado?", M.ORDENHA: "Quanto deu a ordenha?"}

SITUACOES = {"ativo": "Em estoque", "aplicado": "Num animal", "removido": "Removido", "vendido": "Vendido",
             "morto": "Morto", "perdido": "Perdido"}


def partes(tag):
    """O brinco como aparece na tela: o que distingue um do outro bem grande, o resto pequeno.

    Chip: os 6 últimos dígitos em destaque. Brinco numerado: o número em destaque, com a cor."""
    visual = ID.decompor_visual(tag)
    if visual:
        return {"prefixo": visual[0], "numero": visual[1], "cor_brinco": visual[0]}
    if tag and len(tag) == 15:
        return {"prefixo": f"{tag[:3]} {tag[3:9]}", "numero": tag[9:], "cor_brinco": ""}
    return {"prefixo": "", "numero": tag or "", "cor_brinco": ""}


def partes_do_animal(a):
    """O animal pelo que se enxerga nele: o brinco numerado; sem ele, a marca de fogo; sem ela, o chip."""
    if a["visual"]:
        return partes(a["visual"])
    if a["marca_fogo"]:
        return {"prefixo": "Marca de fogo", "numero": a["marca_fogo"], "cor_brinco": ""}
    return partes(a["chip"])


def quem_e(a):
    """O que mais ajuda a reconhecer o animal, além do que já está grande na tela: "Vaca · 4 anos · marca 77 · lote Dez"."""
    marca = f"marca {a['marca_fogo']}" if a["marca_fogo"] and a["visual"] else ""
    return "  ·  ".join(p for p in (a["categoria"], idade.por_extenso(a["nascimento"]), marca, a["lote"] and f"lote {a['lote']}") if p)


def em_kg(kg):
    """Decimal('16402.5') -> '16.402,5'"""
    kg = Decimal(str(kg)).quantize(Decimal("0.1"), ROUND_HALF_UP)
    return f"{kg:,.1f}".replace(",", " ").replace(".", ",").replace(" ", ".").removesuffix(",0")


def temperatura(graus):
    return f"{graus:.1f} °C".replace(".", ",")


def resultado_de_apagar(situacao, restam):
    """(frase, cor) do que aconteceu com as leituras guardadas no bastão."""
    if situacao == "sem_resposta":
        return "O bastão não respondeu, e nada foi apagado. Desconecte, conecte de novo e tente outra vez.", ERRO
    if situacao == "sem_confirmacao":
        return "O bastão não confirmou. Veja na tela dele quantas leituras restam.", ERRO
    if restam:
        return f"O bastão ainda tem {plural(restam, 'leitura guardada', 'leituras guardadas')}.", ERRO
    return "As leituras do bastão foram apagadas.", OK


def plural(n, um, varios):
    return f"{n} {um if n == 1 else varios}"


def precisao(metros):
    """4.2 -> '4 m': até onde o ponto pode estar do lugar marcado."""
    return f"{max(1, round(metros))} m"
