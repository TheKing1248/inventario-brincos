"""O que a página pode pedir ao programa.

Só os métodos marcados com @acao podem ser chamados pela página; qualquer outro nome é recusado."""


class Recado(ValueError):
    """Pedido recusado; a mensagem é para o usuário e aparece na tela."""


def acao(metodo):
    metodo.e_acao = True
    return metodo


def executar(alvo, nome, dados):
    metodo = getattr(alvo, nome, None)
    if not getattr(metodo, "e_acao", False):
        raise LookupError(f"ação desconhecida: {type(alvo).__name__}.{nome}")
    return metodo(**(dados or {}))
