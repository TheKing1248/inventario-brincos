"""Relatórios pedidos pela tela ou emitidos sozinhos: quando gerar, em que pasta salvar."""

from inventario import caminhos, relatorios
from inventario.interface.util import mostrar_arquivo

PADROES = {"relatorio_sessao_auto": True, "relatorio_geral_auto": True, "confirmar_relatorio": True,
           "abrir_relatorio": True}


def opcao(app, chave):
    return app.config.get(chave, PADROES[chave])


def pasta(app):
    return app.config.get("pasta_relatorios") or caminhos.PASTA_RELATORIOS_PADRAO


def _salvar(app, html, nome, abrir_depois):
    destino = relatorios.salvar(html, pasta(app), nome)
    if opcao(app, "abrir_relatorio") if abrir_depois is None else abrir_depois:
        mostrar_arquivo(destino, selecionar=False)
    return destino


def gerar_sessao(app, sessao_id, verificacao=None, abrir_depois=None):
    return _salvar(app, relatorios.relatorio_sessao(app.db, sessao_id, verificacao), f"sessao_{sessao_id}", abrir_depois)


def gerar_contagem(app, contagem_id, abrir_depois=None):
    return _salvar(app, relatorios.relatorio_contagem(app.db, contagem_id), f"contagem_{contagem_id}", abrir_depois)


def gerar_venda(app, venda_id, abrir_depois=None):
    return _salvar(app, relatorios.relatorio_venda(app.db, venda_id), f"venda_{venda_id}", abrir_depois)


def gerar_geral(app, verificacao=None, selo=None, abrir_depois=None):
    html = relatorios.relatorio_geral(app.db, app.inicio_uso, app.sessoes_do_uso, verificacao, selo,
                                      app.config.get("ultimo_backup"))
    return _salvar(app, html, "situacao_geral", abrir_depois)
