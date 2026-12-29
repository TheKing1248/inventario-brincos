"""Interface gráfica: telas em HTML dentro de uma janela própria do computador (pywebview).

Não há navegador, internet nem servidor: a página é entregue inteira à janela, e as duas pontas
conversam por chamadas diretas.

    janela.py      cria a janela, trata o fechamento e os sinais do sistema; é onde o programa começa
    ponte.py       liga a página ao programa: tudo o que mexe no banco roda numa thread só
    inicio.py      preparação ao abrir (dados, integridade, recuperação) e o que perguntar se algo deu errado
    programa.py    coordenação: página na tela, sessões, destino das leituras do bastão, fechamento
    paginas/       o que cada página mostra e o que cada botão faz, sem nada de aparência
    janelas.py     o mesmo para as fichas e janelinhas que abrem por cima da página
    emissao.py     relatórios: quando gerar, onde salvar
    backup.py      backup e restauração pedidos pela tela
    textos.py      cor, som e frase de cada resultado
    util.py        datas, sons, abrir pasta
    web/           a aparência: página, estilos, comportamento e a fonte Archivo

As telas não decidem nada: mostram o que programa.estado() devolve e pedem ações pelo nome (acoes.py).
Por isso os testes exercitam as telas sem abrir janela.
"""
