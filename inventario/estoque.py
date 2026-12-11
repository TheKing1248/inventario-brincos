"""Regras de negócio do estoque: o que cada leitura faz em cada modo.

Um brinco está "em estoque" quando sua situação (status) é 'ativo'.

Modos:
    entrada      cada brinco lido entra no estoque (é cadastrado, se ainda não existir)
    saida        cada brinco lido sai do estoque (a situação vira o motivo escolhido)
    conferencia  só registra; ao final compara o que foi lido com o que deveria estar no estoque

Nada aqui depende da interface: dá para usar e testar estas funções sem abrir janela.
"""

import logging

log = logging.getLogger("inventario.estoque")

STATUS = ("ativo", "removido", "vendido", "morto", "perdido")
MOTIVOS_SAIDA = ("removido", "vendido", "morto", "perdido")
MODOS = ("entrada", "saida", "conferencia")

# Resultados possíveis de uma leitura
ADICIONADO = "adicionado"          # entrada: brinco novo cadastrado no estoque
READICIONADO = "readicionado"      # entrada: brinco que estava fora voltou ao estoque
JA_NO_ESTOQUE = "ja_no_estoque"    # entrada: já estava no estoque
REMOVIDO = "removido"              # saída: saiu do estoque
JA_FORA = "ja_fora"                # saída: já estava fora do estoque
ENCONTRADO = "encontrado"          # conferência: está no estoque
INATIVO = "inativo"                # conferência: cadastrado, mas consta fora do estoque
NAO_CADASTRADO = "nao_cadastrado"  # saída/conferência: brinco desconhecido
JA_LIDO = "ja_lido"                # qualquer modo: já lido nesta sessão

# Descrição de cada resultado, para relatórios
DESCRICOES = {
    ADICIONADO: "Adicionado ao estoque",
    READICIONADO: "Voltou ao estoque",
    JA_NO_ESTOQUE: "Já estava no estoque",
    REMOVIDO: "Removido do estoque",
    JA_FORA: "Já estava fora do estoque",
    ENCONTRADO: "Encontrado no estoque",
    INATIVO: "Consta fora do estoque",
    NAO_CADASTRADO: "Não cadastrado",
    JA_LIDO: "Leitura repetida",
}
NOMES_MODOS = {"entrada": "Entrada", "saida": "Saída", "conferencia": "Conferência"}

# Resultados que contam no contador de cada modo
EFEITO_DO_MODO = {
    "entrada": (ADICIONADO, READICIONADO),
    "saida": (REMOVIDO,),
    "conferencia": (ENCONTRADO,),
}


def processar_leitura(banco, sessao_id, tag, modo="conferencia", tipo_chip="", bruto="",
                      motivo_saida="removido", lote="", local=""):
    """Aplica a leitura de um brinco conforme o modo, grava no banco e devolve
    (resultado, brinco_atualizado_ou_None). Não pede confirmação.

    A mudança no estoque e o registro da leitura são gravados juntos (numa transação):
    uma queda no meio não deixa um brinco entrar ou sair do estoque sem registro."""
    with banco.transacao():
        resultado = _aplicar_leitura(banco, sessao_id, tag, modo, tipo_chip, bruto, motivo_saida, lote, local)
    return resultado, banco.brinco(tag)


def _aplicar_leitura(banco, sessao_id, tag, modo, tipo_chip, bruto, motivo_saida, lote, local):
    repetida = banco.ja_lido_na_sessao(sessao_id, tag)
    b = banco.brinco(tag)
    if repetida:
        resultado = JA_LIDO
    elif modo == "entrada":
        if b is None:
            banco.salvar_brinco(tag, lote=lote, local=local, status="ativo")
            resultado = ADICIONADO
        elif b["status"] != "ativo":
            extra = {k: v for k, v in (("lote", lote), ("local", local)) if v}
            banco.salvar_brinco(tag, status="ativo", **extra)
            resultado = READICIONADO
        else:
            resultado = JA_NO_ESTOQUE
    elif modo == "saida":
        if b is None:
            resultado = NAO_CADASTRADO
        elif b["status"] == "ativo":
            banco.salvar_brinco(tag, status=motivo_saida or "removido")
            resultado = REMOVIDO
        else:
            resultado = JA_FORA
    else:
        if b is None:
            resultado = NAO_CADASTRADO
        elif b["status"] != "ativo":
            resultado = INATIVO
        else:
            resultado = ENCONTRADO
    log.info("Leitura %s (sessão %s, modo %s) -> %s", tag, sessao_id, modo, resultado)
    banco.inserir_leitura(sessao_id, tag, tipo_chip, bruto, repetida, resultado)
    return resultado


def definir_situacao(banco, tags, status="ativo", lote="", local=""):
    """Cadastra (se preciso) e define a situação dos brincos.
    Lote e local só são alterados quando informados."""
    extra = {k: v for k, v in (("lote", lote), ("local", local)) if v and v.strip()}
    with banco.transacao():
        for tag in tags:
            banco.salvar_brinco(tag, status=status, **extra)
    log.info("%d brinco(s) definidos como %s %s", len(tags), status, extra or "")
