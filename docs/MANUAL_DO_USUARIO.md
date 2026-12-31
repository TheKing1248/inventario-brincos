# Manual do usuário

## 1. Abrindo o programa

| Sistema | Como abrir |
|---|---|
| macOS | dois cliques em **`Iniciar Inventário.command`**, ou no aplicativo instalado |
| Windows | dois cliques em **`iniciar-windows.bat`** |
| Linux | `bash iniciar-linux.sh`, no Terminal |

A instalação em cada sistema está na [página inicial](../README.md#instalar-e-usar-no-macos-no-windows-e-no-linux). Onde este manual diz **Cmd**, use **Ctrl** no Windows e no Linux.

> **Por que pelo Terminal?** No macOS, só programas com permissão de Bluetooth podem falar com o bastão. Essa permissão é dada ao app Terminal, não ao Python. Por isso o atalho abre o programa por ele. Não feche a janela do Terminal enquanto usa o programa.

Por um instante a tela mostra o carregamento: ela confere o selo do banco, abre o banco e verifica a integridade. Se estiver tudo certo, aparecem os três botões da tela inicial, sem perguntar nada.

### Se o programa tinha fechado sozinho

Se a última execução foi interrompida no meio de uma sessão (travamento, queda de energia, computador desligado), a tela de abertura para e mostra qual sessão estava aberta, quantos brincos já estavam salvos e qual foi o último gravado. Você escolhe:

- **Continuar de onde parou** (ou **Enter**): volta no mesmo modo, com as mesmas opções. É só continuar lendo.
- **Finalizar essa sessão:** encerra a sessão e, se for conferência, mostra o que está faltando.

Nenhuma leitura que apareceu na tela se perde. Se o último brinco lido antes da queda não for o que a tela mostra, leia-o de novo.

### Se o banco tiver problema

A tela de abertura também para se o banco estiver com defeito, e oferece **Restaurar um backup…**.

## 2. A tela

![Tela inicial](imagens/inicio.png)

O programa abre com três botões:

- **Estoque de brincos:** os brincos que ainda não estão no gado.
- **Manejo com gado:** os animais que já têm brinco.
- **Pontos da fazenda:** os cochos, porteiras e cercas marcados com o GPS do celular.

O modo abre na última tela usada nele. Se um manejo, uma contagem ou uma sessão ficou aberta, o botão avisa e leva direto para ela. **Início**, no alto à esquerda, volta aos três botões (Cmd+0). Ler um brinco na tela inicial só mostra a ficha dele.

No alto fica o **menu** do modo, com uma palavra para cada tarefa. O teclado também serve: **Cmd+1** em diante, na ordem do menu.

| | Estoque de brincos | Manejo com gado |
|---|---|---|
| Cmd+1 | **Entrada** | **Contagem** |
| Cmd+2 | **Saída** | **Manejo** |
| Cmd+3 | **Conferência** | **Trocar brinco** |
| Cmd+4 | **Brincos** | **Animais** |
| Cmd+5 | | **Identificar** |
| Cmd+6 | | **Transferir** |
| Cmd+7 | | **Vender** |

![Tela de Entrada](imagens/entrada.png)

**Pontos da fazenda** tem uma tela só, e por isso não está na tabela. Ver [PONTOS.md](PONTOS.md).

As telas do gado têm o seu próprio guia: [REBANHO.md](REBANHO.md), [MANEJO.md](MANEJO.md) para os manejos e [VENDA.md](VENDA.md) para a venda com balança. O restante deste manual trata do estoque.

**A leitura do bastão vai para a tela que está aberta.** Em Entrada, o brinco entra; em Saída, ele sai; em Brincos, o programa só mostra o brinco e não muda nada.

**A tela inteira é a resposta.** A cada leitura ela muda de cor e mostra o número do brinco bem grande. À direita fica o contador. Embaixo, as últimas leituras; clique numa delas para editar o cadastro ou apagá-la. **Ver todas** abre a lista completa.

### O bastão

No alto, à direita, ficam dois botões iguais: **Bastão** e **Balança**. Cada um diz se está ligado; o do bastão mostra a bateria, e o da balança, o peso. Clique nele para ver a situação, a bateria e o sinal, conectar, escolher outro ou desconectar. O programa conecta sozinho ao último bastão usado e tenta de novo se ele desligar. O botão fica amarelo se o bastão cair ou estiver com 20% de bateria ou menos. A balança só mostra a bateria se ela informar, e o sinal só aparece no Mac.

**Hora e bateria:** ao conectar por Bluetooth, o programa acerta sozinho a data e a hora do bastão pelas do computador e mostra a bateria ao lado de **Conectado**. Pelo cabo, ele só recebe as leituras.

**Apagar as leituras guardadas no bastão:** o bastão guarda na memória dele o que foi lido. Para esvaziá-la, conecte por Bluetooth e escolha **Bastão**, **Apagar as leituras do bastão…**. O aviso mostra quantas leituras serão apagadas. **Não dá para desfazer:** o que ainda não foi copiado se perde. O que já está no programa continua.

![Aviso antes de apagar as leituras do bastão](imagens/apagar_guardadas.png)

**Temperatura:** se o chip do brinco mandar a temperatura, ela aparece na tela junto da leitura e fica guardada. Na ficha do animal, em **Brincos**, aparece a última. Ela não substitui o termômetro: ainda não foi comparada com um.

**Pelo cabo USB:** ligue o bastão ao computador com um cabo que passe dados (alguns só carregam). Não há nada para escolher: no alto aparece **Bastão no cabo**. Se tirar o cabo, o programa segue pelo Bluetooth.

**"Leitura com erro":** cada leitura traz um código que confere o número, como os dois últimos dígitos do CPF. Se o número se corromper no caminho, a conta não bate, o programa avisa em vermelho e **não grava nada**. Passe o bastão de novo no mesmo brinco.

### O celular

O **ícone do celular**, no alto à direita, abre a troca com o aplicativo Android.

**Sincronizar** faz tudo por Bluetooth, sem arquivo. No celular, toque em **••• → Sincronizar por Bluetooth**. Confira se os 4 números são os mesmos nas duas telas, clique em **É este** e toque em **Permitir** no celular. O programa traz o que foi feito no campo e depois leva o rebanho atualizado. Verde: os dois lados conferiram e gravaram. Amarelo com "Entrou, mas o rebanho não foi": a conexão caiu no meio; sincronize de novo, que nada se repete. O bastão pode continuar conectado.

**Por arquivo:** **Levar arquivo** grava o arquivo para o celular, com os animais e os brincos, e **Trazer arquivo** recebe as entradas, saídas, conferências, contagens, manejos e pontos feitos no campo. O programa confere o arquivo inteiro antes de usar. Se ele se corrompeu no caminho, a tela fica vermelha e nada muda: envie de novo. Ver [INTEGRACAO_COM_O_CELULAR.md](INTEGRACAO_COM_O_CELULAR.md).

**Escolher o que manter:** se a mesma informação mudou no celular e no computador, a tela fica amarela. Clique em **Escolher o que manter**. Aparece uma diferença por vez: o brinco ou o animal, o valor e a data de cada lado. Clique no que deve ficar. **Escolher depois** passa para a próxima; até a escolha, vale o que está no computador, e a tela **Celular** continua mostrando quantas faltam. No fim, sincronize de novo, ou leve o arquivo, para o celular ficar igual.

### O botão •••

No canto direito. Os primeiros itens são os da tela aberta (vários em sequência, planilha, continuar a anterior…). Os outros são sempre os mesmos:

| Item | Para que serve |
|---|---|
| **Backup…** | fazer e restaurar backup (seção 7). Também abre pelo cartão **Backup** da tela do celular |
| **Relatórios…** | gerar e configurar relatórios (seção 6) |
| **Sessões anteriores** | tudo o que já foi feito (seção 5) |
| **Som a cada leitura** | liga e desliga o som |
| **Modo debug** | tudo o que o programa faz (seção 8) |

### As listas

- **Abrir:** clique na linha.
- **Marcar:** clique na caixa à esquerda. **Shift**+clique marca as seguidas; **Cmd+A**, todas as da lista; **Esc** desmarca. As ações dos marcados aparecem embaixo.
- **Ordenar:** clique no título de uma coluna. Clique de novo para inverter.
- Coluna sem nenhum valor não aparece.

## 3. Entrada, Saída e Conferência

As três telas são iguais: passe o bastão nos brincos em sequência, sem confirmar nada, e clique em **Finalizar** no fim. A cor da tela e o som dizem o resultado, mesmo de longe:

![As cores de cada resultado](imagens/cores.png)

| Cor | Som | Significa |
|---|---|---|
| verde | Glass | deu certo: adicionado, voltou ao estoque, encontrado |
| roxo | Glass | saiu do estoque |
| amarelo | Tink | repetido: já lido nesta sessão, já estava no estoque, já estava fora |
| azul | Hero | brinco não cadastrado |
| vermelho | Basso | problema: consta como fora do estoque numa conferência, está num animal do rebanho, ou erro |

### Entrada

Para brincos que chegaram. Para dar **lote** e **local** aos brincos novos, clique em **Lote e local**. É opcional. O que você escolher fica escrito ali e vale para as próximas leituras.

- **Brinco novo:** é cadastrado e entra no estoque.
- **Brinco que estava fora** (vendido, removido…): volta ao estoque.
- **Brinco que já estava no estoque:** aviso amarelo, nada muda.

### Saída

Escolha antes o **motivo**, embaixo: removido, vendido, morto ou perdido.

- **Brinco no estoque:** sai com o motivo escolhido.
- **Brinco que já estava fora:** aviso amarelo.
- **Brinco não cadastrado:** aviso vermelho, nada é removido.

### Conferência

Para contar o estoque. Leia todos os brincos e clique em **Finalizar**. O programa mostra quantos faltam:

![Resultado da conferência](imagens/resultado.png)

- **Faltando:** no estoque, mas não lidos;
- **Encontrados:** no estoque e lidos;
- **Fora do estoque:** lidos, mas desconhecidos ou cadastrados como vendido, perdido etc.

No botão **•••**: **Continuar lendo** volta para a mesma conferência, se faltou passar algum brinco; **Ver relatório** e **Exportar para planilha…** guardam o resultado; **Filtrar por lote…** restringe a um lote, local ou tipo de brinco.

Se algum brinco lido não estiver no estoque, aparece o botão **Resolver N fora do estoque**. Os brincos já vêm todos marcados, e você escolhe **Pôr no estoque**, **Marcar como perdidos** ou **Deixar como está**. **Concluir** fecha o resultado.

### Sessões

Cada sequência de leituras é uma **sessão**, que começa sozinha na primeira leitura e termina em **Finalizar**.

- **Olhar outra tela não encerra a sessão.** Você pode abrir Brincos ou Saída no meio de uma Entrada e voltar. A Entrada só é finalizada se você ler um brinco em Saída ou em Conferência.
- **Continuar a anterior** (no botão •••): aparece quando não há sessão aberta. Reabre a última sessão daquele modo, e as próximas leituras entram nela. Use quando finalizou sem querer.
- **Ver relatório:** aparece depois de finalizar.

## 4. Brincos sem chip: digitar

Os brincos numerados a laser não são lidos pelo bastão. Em Entrada, Saída e Conferência, o cursor já fica no campo **Digitar número**: não é preciso clicar em nada.

1. Digite o **número** e aperte **Enter**. O brinco é registrado e o campo fica pronto para o próximo.
2. Para trocar a **cor**, use as setas **↑** e **↓**, ou clique na cor para ver todas. A cor vale para os próximos brincos.

| Tecla | O que faz |
|---|---|
| **Enter** (o comum ou o do teclado numérico) | registra o brinco |
| **↑** e **↓** | trocam a cor |
| **F4** | vários em sequência |
| **Cmd+Z** | apaga a última leitura |

O brinco digitado vale o mesmo que um brinco lido pelo bastão, e os dois aparecem na mesma lista.

- **Chip digitado:** se o bastão falhar, digite os 15 dígitos do chip no mesmo campo. O programa reconhece sozinho que é um chip.
- **Número com letra:** o número pode ter letras, como R08. Tanto faz maiúscula ou minúscula.
- **Mesmo número em cores diferentes** são brincos diferentes. Ele aparece como **"Azul nº 0077"** e é guardado como `V-AZUL-0077`.

### Vários em sequência

Para uma sequência de brincos da mesma cor, como do 0001 ao 0100, aperte **F4** ou use **••• → Inserir vários em sequência…**. Digite o primeiro número, o último e a cor. A janela mostra quantos brincos serão inseridos. Aperte **Enter**.

- Os zeros à esquerda são mantidos: de 0098 a 0102 saem 0098, 0099, 0100, 0101 e 0102.
- As letras da frente são mantidas: de **R08** a **R50** saem 43 brincos. No último número, a letra pode ser omitida.
- O máximo é de 5.000 por vez. Se a faixa não fizer sentido, a tela explica o motivo e nada é gravado.

### Apagar uma leitura errada

- **Cmd+Z** ou **Apagar última** apaga a última leitura;
- para apagar outra, clique nela, embaixo ou em **Ver todas**, e em **Apagar esta leitura**.

O brinco volta a ser o que era antes da leitura. Se tinha sido cadastrado por ela, sai do cadastro. Só dá para apagar o que foi lido nesta sessão desde que o programa foi aberto; para o resto, use a tela Brincos.

## 5. Brincos e sessões anteriores

### Brincos

![Tela Brincos](imagens/brincos.png)

Todos os brincos cadastrados. A busca acha por número, descrição, lote, local ou cor, e os botões ao lado mostram **Todos**, **Em estoque**, **Em animais** ou **Fora**.

- **Consultar com o bastão:** com esta tela aberta, passe o bastão num brinco para vê-lo na lista. O estoque não muda.
- **Editar:** clique no brinco.
- **Adicionar brincos:** use a tela Entrada, ou **••• → Cadastrar um brinco…** para preencher a ficha à mão.
- **Excluir:** marque os brincos na caixa à esquerda e clique em **Excluir…**. O programa pede confirmação. As leituras antigas deles continuam guardadas. Um brinco que está num animal não pode ser excluído.

### Planilhas

No botão **•••** da tela Brincos:

- **Exportar:** gera um CSV separado por `;`, com acentos corretos, que abre direto no Excel.
- **Importar:** aceita CSV separado por `;`, `,` ou tabulação. As colunas são reconhecidas pelo nome no cabeçalho: brinco, número, descrição, lote, local, situação, cor, tipo, observação. Sem cabeçalho, a primeira coluna é tratada como o número do brinco.
  - Uma linha sem chip, mas com número e cor da lista, vira brinco visual.
  - A importação é "tudo ou nada": se der erro no meio, nada é gravado.
- **Do celular:** o arquivo do aplicativo Android entra pela tela **Celular**, e não por aqui.

### Sessões anteriores

Em **••• → Sessões anteriores**. Clique numa sessão e escolha: **Ver** (na conferência, mostra o que faltou), **Ver relatório** ou **Continuar esta sessão**, para voltar a ler nela.

## 6. Relatórios

Os relatórios são arquivos HTML. Abrem no navegador e podem ser impressos ou salvos como PDF (Arquivo → Imprimir → Salvar como PDF).

- **Relatório da sessão** (botão **Ver relatório**, depois de finalizar):
  - tipo, horários, duração e local;
  - resumo por resultado;
  - todos os brincos lidos;
  - na conferência, os faltantes e os não cadastrados;
  - resultado da verificação de integridade;
  - se a sessão foi retomada após um travamento.
- **Relatório da situação geral** (quando você pedir, ou ao fechar o programa):
  - totais;
  - sessões feitas nesse uso;
  - quantidades por situação, tipo, lote, local e cor;
  - **lista de todos os brincos cadastrados**;
  - integridade, selo SHA-256 e último backup.

- **Romaneio da venda** (botão **Ver romaneio**, depois de finalizar, ou em Vendas feitas): comprador, preço, totais e um animal por linha, com o peso e o valor.

Nem finalizar uma sessão nem fechar o programa fazem pergunta.

Em **••• → Relatórios…** você gera relatórios na hora e escolhe a pasta (padrão: `dados/relatorios`). Ligue **Emitir relatórios sozinho** se quiser que eles saiam sem pedir, ao finalizar cada sessão e ao fechar o programa.

## 7. Backup e banco de dados

Em **••• → Backup…**, ou no cartão **Backup** da tela do ícone do celular, que mostra a data do último. O **Início** avisa quando o último backup tem 7 dias ou mais.

- **Fazer backup agora:** uma cópia verificada, com nome `inventario_backup_…`. Na primeira vez, escolha a pasta (pen drive, iCloud, Google Drive…). Essas cópias **nunca são apagadas**.
- **Fazer sozinho ao fechar o programa:** nome `inventario_auto_…`; guarda os 30 mais recentes e apaga os mais antigos. Se ele falhar (pen drive desligado, por exemplo), o programa avisa antes de fechar.
- **Restaurar…:** escolha o arquivo; ele é verificado antes. Uma cópia do banco atual é guardada em `dados/antes_de_restaurar/` e só então o conteúdo é substituído.
- **Detalhes do banco de dados:** onde está o arquivo, a última verificação, o selo SHA-256 e o botão **Verificar agora**.

Detalhes técnicos em [Integridade, backup e recuperação](INTEGRIDADE_E_RECUPERACAO.md).

## 8. Modo debug

Em **••• → Modo debug**. Abre uma janela que mostra, ao vivo, tudo o que o programa faz:

- **Bastão:** busca e conexão por Bluetooth e pelo cabo, cada pacote recebido;
- **Banco (SQL):** cada comando executado;
- **Programa:** cada leitura, decisão, troca de modo, backup, relatório.

Dá para filtrar por nível (DEBUG, INFO, WARNING, ERROR), categoria e texto; **Pausar**, **Limpar**, **Salvar cópia…** e **Abrir o arquivo** (`dados/inventario.log`). Fechar a janela desliga o modo debug.

## 9. Onde ficam os dados

Tudo fica na pasta `dados/`, ao lado do programa:

| Arquivo | O que é |
|---|---|
| `inventario.db` | o banco de dados (SQLite) |
| `inventario.db.selo` | o selo SHA-256 do último fechamento |
| `config.json` | suas preferências |
| `sessao_em_andamento.json` | contexto da sessão, para recuperação após travamento |
| `inventario.log` | registro de tudo o que aconteceu (até 3 arquivos de 1 MB) |
| `travamentos.log` | rastro técnico de falhas graves |
| `relatorios/` | relatórios HTML |
| `antes_de_restaurar/` | cópias do banco feitas antes de cada restauração |

## 10. Problemas comuns

| Problema | O que fazer |
|---|---|
| Bastão não conecta | Ligue o bastão, deixe-o perto do Mac e clique em **Bastão → Conectar**, no alto. Confira se o Bluetooth do Mac está ligado e se o Terminal tem permissão de Bluetooth (Ajustes do Sistema → Privacidade e Segurança → Bluetooth). |
| Bastão no cabo, mas o botão não diz "No cabo" | Ligue o bastão e troque o cabo por um que também transfira dados. Se você usou **Bastão → Desconectar**, clique em **Bastão → Conectar**. |
| "Leitura com erro" repetidas vezes | Aproxime o bastão do Mac, ou use o cabo. Com o bastão conectado, clique nele no alto e em **Ver o que o bastão manda**: ali aparece o motivo de cada recusa. |
| "O programa já está aberto em outra janela" | Já existe uma cópia aberta. Use essa (só uma pode usar o banco por vez). |
| "O banco de dados tem problemas" | Abra **••• → Backup… → Restaurar…** e escolha o backup mais recente. |
| A abertura para em "Problema nos dados" | O arquivo do banco está ilegível ou com defeito. Clique em **Restaurar um backup…** ali mesmo e escolha o backup mais recente. Os arquivos com defeito ficam guardados em `dados/banco_com_defeito_<data>/`. |
| "Já estava no estoque" ao digitar um brinco novo | Esse número já existe nessa cor. Confira a cor escolhida, ou procure o brinco na tela Brincos. |
| Li um brinco e o estoque não mudou | Confira qual tela está aberta. Em Brincos, a leitura só mostra o brinco. Para mudar o estoque, abra Entrada ou Saída. |
| Fechei a janela do Terminal sem querer | O programa fecha direito sozinho (verifica, sela e marca o fechamento). Só o relatório geral não é emitido, a menos que **Emitir relatórios sozinho** esteja ligado. |
