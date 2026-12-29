# Inventário de Brincos
Totalmente vibecodado, no modelo mais top da Claude, aproveite

Programa para Mac que faz o inventário de brincos de identificação de gado. Ele é feito em Python, com interface gráfica e banco de dados local, e trabalha com dois tipos de brinco:

- **Brincos eletrônicos (com chip):** lidos com um bastão RFID, por Bluetooth LE ou pelo cabo USB. O número do chip aparece na tela no momento da leitura. Testado com o **bastão PecFort CT**, azul e branco ([detalhes](docs/PROTOCOLO_DO_BASTAO.md)).
- **Brincos visuais (sem chip):** numerados a laser e de várias cores, digitados com cor e número.

![Tela de Entrada](docs/imagens/entrada.png)

**A tela inteira muda de cor a cada leitura**, com o número do brinco gigante: dá para trabalhar no curral sem chegar perto do computador.

![As cores de cada resultado](docs/imagens/cores.png)

O programa abre com **três botões**, um para cada modo, e o menu mostra só as tarefas do modo escolhido:

![Tela inicial](docs/imagens/inicio.png)

- **Estoque de brincos:** os brincos que ainda não estão no gado. Entrada, saída, conferência e a lista de todos eles.
- **Manejo com gado:** os animais que já têm brinco. Contagem, manejo, troca de brinco, a lista e a ficha de cada um. Cada brinco aplicado representa um animal, com chip, brinco numerado e marca de fogo, a fazenda onde está, as fazendas por onde passou e todo o histórico. Identificar o animal já dá saída no brinco. Tem também a **contagem do rebanho** para o balanço: escolhe-se a fazenda e o lote e passa-se o bastão. Ver [docs/REBANHO.md](docs/REBANHO.md).
- **Manejo:** IATF com a data de cada etapa (D0, D8, D10), remédio, vacina, cura, pesagem, diagnóstico de gestação, parto, monta natural, escore corporal, tônus, ovários, muco, genética, ordenha, cio, aborto, castração, desmame e qualquer outro. São os tipos de informação que o Fertili 360 guarda de cada animal. Escolhe-se uma lista (por exemplo, "Compra de gado": lote, vacinas e brinco de mosca) ou um manejo só e passa-se o bastão: cada animal recebe tudo de uma vez. A lista pode mudar no meio, e o brinco perdido ou estragado é trocado sem perder o histórico. Tudo fica no perfil do animal, junto com categoria, sexo e idade. Ver [docs/MANEJO.md](docs/MANEJO.md).
- **Pontos da fazenda:** cochos de água, de ração e de sal, porteiras, currais, represas, poços, cercas e o que mais for marcado no campo com o GPS do celular. Aparecem num mapa que funciona sem internet e numa lista, com filtro por tipo e por fazenda, e saem para o Google Earth ou para o Excel. Ver [docs/PONTOS.md](docs/PONTOS.md).
- **Celular no campo:** o aplicativo Android faz as mesmas tarefas no curral. O estoque e o rebanho vão para ele, e o que foi feito no campo volta para cá, onde este banco decide o que entra. Ver [docs/INTEGRACAO_COM_O_CELULAR.md](docs/INTEGRACAO_COM_O_CELULAR.md).

O uso é pensado para o curral: você escolhe a tarefa e vai lendo os brincos em sequência, **sem confirmar nada no computador**. Cada resultado tem uma cor e um som.

| Tela | O que cada leitura faz |
|---|---|
| **Entrada** | coloca o brinco no estoque (e cadastra se for novo) |
| **Saída** | tira o brinco do estoque com o motivo escolhido (removido, vendido, morto, perdido) |
| **Conferência** | marca o brinco como presente; ao finalizar, mostra o que está **faltando** e deixa resolver de uma vez os lidos que não estão no estoque |
| **Brincos** | só mostra o brinco, sem mudar o estoque |

Brinco sem chip se digita na mesma tela, sem abrir janela e sem clicar: o cursor já fica no campo do número.

| Resultado da conferência | Identificar animais |
|---|---|
| ![Resultado](docs/imagens/resultado.png) | ![Identificar](docs/imagens/identificar.png) |
| **Contagem do rebanho** | **Lista de animais** |
| ![Contagem](docs/imagens/contagem.png) | ![Animais](docs/imagens/animais.png) |
| **Celular:** leva o rebanho e traz as contagens, com o arquivo conferido | |
| ![Celular](docs/imagens/celular.png) | |
| **Diferenças:** celular e computador não batem, e você escolhe o que manter | |
| ![Diferenças](docs/imagens/diferencas.png) | |

**Manejo:** montar a lista, passar o bastão, mudar a lista no meio e trocar o brinco

![Manejo](docs/imagens/manejo.png)

**Pontos da fazenda:** o mapa e a ficha de cada ponto (coordenadas inventadas)

![Pontos da fazenda](docs/imagens/pontos.png)

## Recursos

- Conexão automática com o bastão, por **Bluetooth ou cabo USB**, e reconexão sozinha se ele desligar. Pelo cabo, é só ligar.
- **Conferência do código verificador** de cada leitura: um número que se corrompeu no caminho é recusado, com aviso para passar o bastão de novo.
- Abre nos três botões, e cada modo volta para a última tela usada nele, ou para o trabalho que ficou aberto; só pergunta algo se o programa caiu no meio de uma sessão ou se o banco tem problema.
- **Hora do bastão acertada sozinha** e bateria na tela, por Bluetooth, e opção de **apagar as leituras guardadas no bastão**, com confirmação.
- Lista de brincos com busca, edição e consulta pelo bastão.
- Importação e exportação de planilhas (CSV que abre direto no Excel).
- **Integração com o celular:** tela própria (ícone do celular, no alto) para sincronizar direto por Bluetooth ou, por arquivo, levar o estoque e o rebanho e trazer entradas, saídas, conferências, contagens, manejos, perfis e pontos do aplicativo Android. O que mudou nos dois lados vira uma pergunta na tela, com os dois valores e as datas. O banco é copiado antes de cada importação. Todo arquivo é conferido com SHA-256, e o corrompido é recusado. Ver [docs/INTEGRACAO_COM_O_CELULAR.md](docs/INTEGRACAO_COM_O_CELULAR.md).
- **Exportar perfis e manejos** num pacote de planilhas conferido com SHA-256, para levar a outro sistema. Ver [docs/MANEJO.md](docs/MANEJO.md), seção 5.
- **Fertili 360:** compara o rebanho com a lista exportada de lá e prepara cada manejo para copiar e colar na tela de importação dele. O programa não acessa o site.
- **Baixa de animal** (morte, venda ou desaparecimento), com data e motivo, e volta ao rebanho se foi engano.
- Histórico de sessões, que podem ser reabertas.
- Relatórios em HTML:
  - de cada sessão;
  - ao fechar o programa, com a situação geral e todos os brincos.
- Integridade do banco, verificada ao abrir, a cada sessão e ao fechar:
  - `PRAGMA integrity_check` do SQLite;
  - checagem da consistência dos dados;
  - selo SHA-256 do arquivo.
- Backup verificado numa pasta escolhida, inclusive automático, e restauração de backup.
- **Recuperação após travamento:** retoma a sessão de onde parou, sem perder leituras.
- Modo debug, que mostra tudo o que o programa faz: dados do Bluetooth, comandos SQL e ações.
- Telas em HTML numa janela própria do Mac, sem navegador, internet nem servidor.
- 377 testes automatizados.
- Cada versão é publicada em **Releases** com o instalador `.dmg` e o hash SHA-256 dele (lista completa em `SHA256SUMS.txt`).
- Aplicativo para macOS (`.app` num `.dmg`) e versões numeradas, geradas por um comando só: [docs/VERSOES_E_EMPACOTAMENTO.md](docs/VERSOES_E_EMPACOTAMENTO.md). Histórico em [VERSOES.md](VERSOES.md).

## Instalação e uso

**Requisitos:**
- macOS;
- Python 3.10 ou mais novo;
- um bastão leitor BLE. O cabo USB é opcional e não exige instalar nada (testado com o PecFort CT, descrito em [docs/PROTOCOLO_DO_BASTAO.md](docs/PROTOCOLO_DO_BASTAO.md)).

1. Baixe o projeto.
2. Dê dois cliques em **`Iniciar Inventário.command`**. Na primeira vez ele cria o ambiente (`.venv`) e instala as dependências.
3. Na primeira execução, o macOS pede permissão de Bluetooth para o **Terminal**. Aceite.

O programa precisa ser aberto pelo Terminal (o atalho já faz isso), porque é o Terminal que tem a permissão de Bluetooth do macOS.

Para usar um Python específico:

```bash
INVENTARIO_PYTHON=/caminho/do/python3.13 ./Iniciar\ Inventário.command
```

## Documentação

| Documento | Conteúdo |
|---|---|
| [Manual do usuário](docs/MANUAL_DO_USUARIO.md) | como usar cada tela e cada recurso, passo a passo |
| [Arquitetura](docs/ARQUITETURA.md) | como o software funciona por dentro: módulos, fluxo de uma leitura, threads, banco de dados |
| [Protocolo do bastão](docs/PROTOCOLO_DO_BASTAO.md) | como o bastão foi investigado, o formato dos dados que ele envia por Bluetooth e por cabo USB, e o cálculo do código de verificação |
| [Data, hora e comandos do bastão](docs/DATA_E_HORA_DO_BASTAO.md) | como acertar o relógio do bastão, os outros comandos dele e o simulador |
| [Integridade, backup e recuperação](docs/INTEGRIDADE_E_RECUPERACAO.md) | como os dados são protegidos contra corrupção, perda e travamentos |
| [Histórico do desenvolvimento](docs/HISTORICO_DO_DESENVOLVIMENTO.md) | tudo o que foi feito, em ordem: decisões, problemas encontrados e correções |
| [Módulo Rebanho](docs/REBANHO.md) | animais, fazendas, histórico, tela de campo e transferência |
| [Manejo](docs/MANEJO.md) | perfil do animal, IATF, remédios, vacinas, cura e o pacote para outro sistema |
| [Pontos da fazenda](docs/PONTOS.md) | os cochos, porteiras e cercas marcados com o GPS do celular: uso, regras e formato |
| [Revisão geral](docs/REVISAO_GERAL.md) | o pente fino de 22/12/2026: defeitos achados, correções e limites conhecidos |
| [Testes](docs/TESTES.md) | o que os testes automatizados cobrem e como rodá-los |

## Estrutura

```
Iniciar Inventário.command   atalho para abrir (cria o ambiente na primeira vez)
requirements.txt             dependências com versões fixas
inventario/                  código do programa
testes/                      testes automatizados
ferramentas/                 diagnóstico de bastões BLE desconhecidos
docs/                        documentação
dados/                       criado ao usar: banco, configuração, logs, relatórios (fora do git)
```

## Testes

```bash
.venv/bin/python -m unittest discover -s testes -t .
```
