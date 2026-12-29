# Pontos da fazenda

Os lugares marcados no campo com o GPS do celular: cochos, porteiras, currais, cercas. O [aplicativo Android](https://github.com/TheKing1248/app-bastao) marca; este programa recebe, mostra no mapa, corrige e exporta.

![Mapa e ficha de um ponto](imagens/pontos.png)

As coordenadas das imagens e dos exemplos são inventadas.

## Como usar

1. **No celular**, abra **Pontos da fazenda**, fique ao lado do lugar e toque no botão dele. Tela verde: marcado.
2. **Sincronize** por Bluetooth ou por arquivo, como sempre: [INTEGRACAO_COM_O_CELULAR.md](INTEGRACAO_COM_O_CELULAR.md).
3. **Aqui**, clique em **Ver os pontos** depois da troca, ou em **Pontos da fazenda** na tela inicial.

- **Mapa:** arraste para andar e use a roda do mouse, **+** e **−** para aproximar. **Ver tudo** volta ao começo. Ele tem escala e norte e funciona sem internet, por isso não mostra foto de satélite.
- **Lista:** os mesmos pontos, com a data e a precisão. Marque vários para apagar de uma vez.
- **Filtros:** clique num tipo para ver só ele, ou escolha a fazenda.
- **Ficha:** clique num ponto para mudar o tipo, a observação ou a fazenda, ou para apagar. **Ver no Google Maps** abre o lugar no navegador, e aí precisa de internet.
- **•••:** exporta o que está na tela para o **Google Earth** (`.kml`) ou para o **Excel** (`.csv`).

## Regras

Ficam em `inventario/pontos.py`.

- **Tipos com botão no celular:** cocho de água, cocho de ração, cocho de sal, porteira, curral, represa, poço e cerca. **Outros:** bomba d'água, caixa d'água, casa, cerca quebrada, galpão, mata-burro, nascente e ponte. Qualquer outro nome é aceito.
- **O lugar não muda aqui.** Para corrigir, marque outro ponto no celular e apague o errado.
- **Este banco é o principal.** Depois de enviado, o ponto só muda aqui, e a mudança vai ao celular na próxima troca.
- **Importar de novo não duplica:** cada ponto tem uma chave. O apagado fica guardado, só com a marca de apagado, para não voltar.
- **Ponto com erro** (coordenada, data ou precisão impossível) fica de fora e é contado no aviso. Os outros entram.
- **Fazenda criada no campo** é cadastrada. A que não existe mais aqui deixa o ponto sem fazenda.
- **Precisão** é o erro que o próprio GPS estima. O celular só marca com até 50 metros e avisa quando passa de 10.

## Tabela `pontos`

| Coluna | Conteúdo |
|---|---|
| `chave` | a mesma no computador e no celular |
| `tipo`, `observacao` | o que é, e o que foi escrito |
| `fazenda_id` | vazio = sem fazenda |
| `latitude`, `longitude` | graus, WGS 84 |
| `precisao` | em metros |
| `marcado_em`, `recebido_em`, `alterado_em` | no campo, na importação e na última mudança feita aqui |
| `apagado` | 1 = apagado |

## Limites

- A cerca é um ponto, e não uma linha. O programa não mede distância nem área.
- Falta conferir num celular de verdade, com o GPS dele: até aqui, só simulação.
