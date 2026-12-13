# Parte 3 — Frontend: módulo Rebanho

Esta parte trata das telas do módulo Rebanho (pasta `inventario/interface/rebanho/`): Identificar animais, Transferir, Contagem, Animais, Fazendas e a ficha do animal. Os 45 achados da auditoria sobre essas telas viraram **40 modificações** depois de juntar os repetidos: **nenhuma crítica, 1 alta, 10 médias e 29 baixas**. Nenhum achado foi refutado; 44 foram confirmados (reproduzidos em banco temporário com a janela escondida, ou provados pela leitura do código) e 1 ficou como plausível. A alta e a maior parte das médias dizem respeito à **Contagem**: leituras do bastão que se perdem sem aviso, placar que mente e resultado que some da tela. Nas baixas predominam acabamento, teclado e textos.

Os caminhos abaixo são relativos a `inventario/`. "Regra" quer dizer os arquivos fora da interface (`inventario/rebanho.py`, `inventario/contagem.py`).

---

## Crítica

Nenhuma.

---

## Alta

### Contagem

#### R-01 — Chip lido com uma ficha ou janela aberta é jogado fora, só com um som

**Onde:** `interface/rebanho/modulo.py:64-66` (e `:59-62`, que guarda a leitura como "repetida" antes de recusá-la)

**O que acontece:** Com qualquer janela do Rebanho aberta (ficha do animal, fazenda, Transferir animais, Contagens anteriores), o chip lido pelo bastão não é gravado nem guardado: toca o som de erro e nada muda na tela. Numa contagem, basta um duplo clique numa linha (abre a ficha) para que todos os animais passados em seguida fiquem de fora e apareçam como "faltando"; com o som desligado, não há sinal nenhum. No Estoque a leitura é gravada mesmo com janela aberta.

**O que mudar:**
1. Se houver contagem em andamento e a aba na tela for Contagem, registrar a leitura mesmo com a janela aberta (chamar `aba_contagem.chip_lido(tag)` antes do teste de `dialogo_aberto`) e atualizar a aba.
2. Nos demais casos, mostrar aviso visível na faixa da aba atual e, se possível, na própria janela aberta: "Leitura ignorada: feche esta janela. O chip X não foi registrado."
3. Quando a leitura for recusada, não gravar `self._ultima`, para que reler o mesmo chip logo depois de fechar a janela valha.

**Conferência:** confirmado. Reproduzido duas vezes por revisores diferentes (contagem com 2 contados, ficha aberta, leitura seguinte: continua 2, só som de erro, nenhuma faixa muda). Os dois revisores divergiram na gravidade (alta e média); reli `modulo.py:56-77` e mantive **alta**, porque a perda é de leituras de contagem no curral, sem aviso na tela.

**Achados:** A016, A162

---

## Média

### Contagem

#### R-02 — Contagem em andamento não aparece fora da aba Contagem

**Onde:** `interface/rebanho/modulo.py:67-77`; `interface/janela_principal.py` (função `sair`)

**O que acontece:** O chip lido vai sempre para a aba que está na tela. Com uma contagem aberta e o usuário em Identificar, o animal lido responde "Esse chip já está no animal…" e não é contado; em Transferir, ele é transferido; em Animais ou Fazendas, abre a ficha. Nenhuma aba indica que há contagem aberta, e fechar o programa também não avisa.

**O que mudar:** Em `ModuloRebanho.atualizar()`, mudar o título da aba enquanto houver contagem aberta (ex.: "Contagem ● em andamento"). Em Identificar, Animais e Fazendas, quando o chip for de animal já identificado e houver contagem aberta, acrescentar à faixa "há contagem em andamento: volte à aba Contagem". Em `sair()`, avisar que a contagem continua aberta.

**Conferência:** confirmado (reproduzido: 2 lidos na Contagem, 3º lido em Identificar, contagem continua com 2).

**Achados:** A017

#### R-03 — Placar mostra mais contados que esperados e diz "todos foram contados"

**Onde:** `interface/rebanho/contagem.py:186-191` e `:310-311`; regra em `contagem.py:87-93` e `:118-128`

**O que acontece:** Os esperados são recalculados a cada atualização, mas quem já foi contado continua contado. Se um animal já contado for transferido ou tiver o lote corrigido durante a contagem, o placar passa a "4 contados de 3 · faltam 0", em verde, com a faixa "TODOS OS 3 ESPERADOS FORAM CONTADOS"; o mesmo número errado vai para Contagens anteriores e para o relatório.

**O que mudar:** Gravar a lista de animais esperados ao iniciar a contagem e usar essa lista até o fim (caminho preferido); ou, no resumo, contar só os itens cujo animal ainda pertence ao conjunto e listar os outros como "saíram durante a contagem". Em qualquer caso, avisar em Transferir, na ficha e em Transferir animais quando o animal fizer parte de uma contagem aberta. Ver "Depende de decisão".

**Conferência:** confirmado (reproduzido: 4 esperados, 2 lidos, 1 transferido, 2 lidos; placar "4 contados de 3", cor verde).

**Achados:** A021

#### R-04 — Contagem com lote digitado errado começa sem aviso e não pode ser cancelada

**Onde:** `interface/rebanho/contagem.py:56` e `:218-236`; regra em `contagem.py:66-79`

**O que acontece:** O campo Lote aceita qualquer texto. Um erro de digitação ("L2" em vez de "L1") abre uma contagem com 0 esperados, em que todo animal lido responde "DE OUTRO LOTE". Não existe botão para cancelar: a única saída é Finalizar, e a contagem errada fica para sempre em Contagens anteriores.

**O que mudar:** Em `iniciar()`, se o número de esperados for 0, pedir confirmação antes de criar ("Nenhum animal consta nesse lote. Iniciar assim mesmo?"), ou tornar a lista de lotes só de escolha. Criar na regra `cancelar(contagem_id)`, que apaga a contagem, os itens e os eventos de contagem numa só transação, com botão "Cancelar contagem" e confirmação. Reabrir a última contagem finalizada é opcional.

**Conferência:** confirmado (reproduzido; não existe função de cancelar nem de reabrir na regra ou na tela).

**Achados:** A023

#### R-05 — Ao finalizar, a lista de quem faltou some da tela

**Onde:** `interface/rebanho/contagem.py:249-252` e `:177-185`; janela Contagens anteriores em `:363-398`

**O que acontece:** Depois de Finalizar, as três listas (Contados, Faltando, Fora do esperado) ficam vazias e sobra uma frase na faixa. Para saber quais animais faltaram é preciso abrir Contagens anteriores e emitir o relatório no navegador. No Estoque é o contrário: finalizar a conferência abre a lista do que falta.

**O que mudar:** Guardar a contagem recém-finalizada como "contagem mostrada" (somente leitura), mantendo as três listas preenchidas e a lista Faltando na frente até a próxima contagem começar. Em Contagens anteriores, o duplo clique passa a abrir as listas daquela contagem; o relatório fica só no botão.

**Conferência:** confirmado (reproduzido: 0 linhas nas listas depois de finalizar). Rebaixado de alta para média porque os dados continuam no banco e saem no relatório.

**Achados:** A060

#### R-06 — Falha ao gravar o relatório da contagem passa em silêncio

**Onde:** `interface/rebanho/contagem.py:255-260` e `:387-389`; `interface/dialogos/relatorios.py:89-101`; `relatorios.py:210`

**O que acontece:** Se a pasta de relatórios estiver num pendrive desconectado ou sem permissão, o usuário responde "Sim" à pergunta do relatório ao finalizar e nada acontece, sem mensagem. Em Contagens anteriores e na janela Relatórios aparece o erro cru do sistema, em inglês ("[Errno 13] Permission denied").

**O que mudar:** Criar em `dialogos/relatorios.py` uma função única de emissão que capture o erro de gravação e mostre: "Não foi possível gravar o relatório em <pasta> (pasta inexistente, sem permissão ou disco desconectado). Escolha outra pasta em Relatórios.", oferecendo gravar na pasta padrão. Usá-la ao finalizar a contagem, ao encerrar sessão, em Contagens anteriores e nos botões da janela Relatórios (inclusive "Abrir pasta"). Na contagem, repetir a falha na faixa de resultado. No fechamento silencioso do programa, manter só o registro no log.

**Conferência:** confirmado pela leitura do código (o caminho não tem tratamento); o cenário do volume desconectado foi executado pelo auditor, não reexecutado na verificação.

**Achados:** A196

### Identificar animais

#### R-07 — "Apagar selecionado" e "Desfazer a selecionada" sem nada marcado agem sobre o último

**Onde:** `interface/rebanho/identificar.py:293-294` (botão em `:106`, teclas Delete/Backspace em `:127-128`); `interface/rebanho/transferir.py:131-132` (botão em `:54`)

**O que acontece:** Sem nenhuma linha marcada, "Apagar selecionado" (e Delete/Backspace na lista) apaga o último animal gravado, e "Desfazer a selecionada" desfaz a última transferência, sem perguntar. Os botões ficam sempre ligados.

**O que mudar:** Nas duas funções, quando `ultimo=False` e não houver seleção, não fazer nada e mostrar "Selecione uma linha na lista". Desligar os dois botões enquanto não houver linha marcada (evento `<<TreeviewSelect>>`). Alternativa: um botão só, como no Estoque (`cadastro_rapido.py:391`), que troca o rótulo entre "Apagar último" e "Apagar selecionado". A mesma solução nas duas abas.

**Conferência:** confirmado (reproduzido nas duas abas: seleção vazia, "Animal nº 2 apagado" e "Transferência do animal nº 2 desfeita"; reli as duas linhas). Rebaixado de alta para média: só atinge registros feitos na sessão, a faixa informa o que foi apagado e dá para refazer.

**Achados:** A014, A015

#### R-08 — Segundo chip lido antes do Enter substitui o primeiro e herda o número digitado

**Onde:** `interface/rebanho/identificar.py:207-224`

**O que acontece:** O operador lê o chip do animal A e digita o brinco 101; antes do Enter o bastão pega o chip do animal B, ao lado no brete. O campo troca de chip com a mesma mensagem e o mesmo som de uma leitura normal, e o Enter grava o brinco 101 no chip do animal B.

**O que mudar:** Em `chip_lido`, se já houver outro chip no campo (ou número/marca digitados), mostrar faixa de aviso com som diferente ("Havia o chip X aguardando; trocado por Y. Confira o número") ou recusar o novo chip até Enter ou Esc. Ver "Depende de decisão".

**Conferência:** confirmado (reproduzido: gravado "chip …002 · Amarelo nº 101").

**Achados:** A018

#### R-09 — Depois de escolher numa lista, o que se digita vai para a lista, e Enter, Esc e Cmd+Z não respondem

**Onde:** `interface/rebanho/identificar.py:117-128` e `:132-138`; `interface/rebanho/transferir.py:59-63`; `interface/rebanho/contagem.py:114-118`

**O que acontece:** Em Identificar, depois de escolher o Lote na lista, o cursor fica na lista. O número digitado em seguida substitui o lote (que passa a valer para todos os próximos animais), o campo do número fica vazio e Enter, Esc e Cmd+Z não fazem nada. Em Transferir, depois de escolher a fazenda de destino, digitar o número e Enter não transfere.

**O que mudar:** Nas três abas, em cada lista de escolha: ao escolher (`<<ComboboxSelected>>`) e ao apertar Enter (`<Return>`/`<KP_Enter>`), devolver o cursor ao campo de trabalho (`self.focar()`) e devolver "break". Ligar Esc e Cmd+Z uma vez para a aba inteira (uma marca própria nos `bindtags` dos filhos da aba), em vez de campo a campo.

**Conferência:** confirmado (as listas não têm nenhuma ligação de tecla no programa em execução). Correção de detalhe: no Tk real o número digitado **substitui** o lote (fica "101"), não se junta a ele ("101L1") como dizia o achado; o efeito é o mesmo.

**Achados:** A231

#### R-10 — Campos Lote e Pasto estreitos: "Desmama 2025" e "Desmama 2026" ficam iguais

**Onde:** `interface/rebanho/identificar.py:47-49`

**O que acontece:** Os campos têm largura fixa e não crescem com a janela. "Desmama 2026" aparece sem o último dígito, mesmo com a janela grande; como o lote vale para todos os animais seguintes, é fácil gravar no lote errado. No tamanho mínimo, Nascimento também é espremido.

**O que mudar:** Largura de pelo menos 16 no Lote e 18 no Pasto; passar Nascimento para a segunda linha (a primeira já não cabe em 1040 px).

**Conferência:** confirmado (medido: campo com 114 px em 1040 e em 1400; foto com "Desmama 202(").

**Achados:** A071

### Ficha do animal

#### R-11 — A situação do animal aparece, mas não há como dar baixa

**Onde:** `interface/rebanho/ficha.py:86`; regra em `rebanho.py` (nenhuma função altera a situação)

**O que acontece:** A ficha mostra "situação: rebanho" e o programa prevê vendido, morto e desaparecido, mas nenhuma tela muda isso. Um animal que morreu ou foi vendido continua esperado em toda contagem e aparece como "faltando" para sempre. A documentação admite a lacuna (`docs/REBANHO.md:161`).

**O que mudar:** Criar "Dar baixa…" na ficha (situação, data, observação), com evento na linha do tempo, destino dos brincos do animal e exclusão de quem saiu das contagens e transferências. Enquanto não existir, escrever na ficha e no manual que a baixa ainda não está disponível. Ver "Depende de decisão".

**Conferência:** confirmado pela leitura do código (só leituras da situação e a gravação inicial).

**Achados:** A068

---

## Baixa

### Contagem

| Código | Onde | O que acontece | O que mudar | Conferência | Achados |
|---|---|---|---|---|---|
| R-12 | `interface/rebanho/contagem.py:119`, `:223`, `:238-261`; regra `contagem.py:43` | Depois de finalizar, Observações e Nome continuam os da contagem encerrada: a próxima nasce com a observação da anterior e com o mesmo nome ("Balanço 2026"). O nome sugerido é calculado só quando o programa abre, então em janeiro continua com o ano velho. Na linha do tempo do animal, contagens de mesmo nome ficam idênticas. | Em `finalizar()`, limpar Observações (manter Responsável) e repor o nome sugerido. Em `atualizar()`, sem contagem aberta e com o campo vazio ou igual à última sugestão, repor `nome_sugerido()`. Tornar a sugestão única (data, fazenda ou sufixo quando já existir) e incluir o número da contagem no texto do evento ("Contado em "Balanço 2026" (contagem nº 2)"). | confirmado (reproduzido, inclusive com relógio simulado na virada do ano) | A022, A073, A224 |
| R-13 | `interface/rebanho/contagem.py:126-132` | Renomear a fazenda durante a contagem deixa o nome antigo no campo travado; mensagens e relatório usam o novo. | Em `atualizar()`, com contagem aberta, repor sempre fazenda e lote a partir do banco, sem tocar em nome, responsável e observações. | confirmado (reproduzido) | A027 |
| R-14 | `interface/rebanho/contagem.py:73`, `:210-212` | As observações só são gravadas quando o cursor sai do campo. Se o programa for encerrado pelo sistema, travar ou faltar energia com o cursor ali, o texto se perde. | Gravar a observação no início de `App.sair()` e a cada leitura registrada; ou gravar 1 segundo depois de cada alteração. | plausível (em janela escondida o texto não é gravado; não foi possível conferir o fechamento em janela real) | A028 |
| R-15 | `interface/rebanho/contagem.py:330`, `:207`, `:314-318`, `:379-380` | (1) Ao apagar um chip sem animal, a faixa diz "esse animal volta a constar como não contado". (2) "Apagar selecionada" fica ligado com a lista Faltando na frente e não faz nada. (3) Em Contagens anteriores, zero aparece em branco em três colunas e como "0" em Faltando; pedir relatório sem linha marcada não avisa. | (1) Escolher o texto conforme o item apagado. (2) Ligar o botão só com linha marcada em Contados ou Fora do esperado. (3) Mostrar "0" em todas as colunas e desligar o botão de relatório sem seleção. | confirmado (os três reproduzidos) | A029 |
| R-16 | `interface/rebanho/contagem.py:100` | No tamanho mínimo da janela (1040x640) a lista mostra menos de 5 linhas; Identificar tem o mesmo aperto. | Depois de iniciar, recolher o quadro "O que vai ser contado" numa linha e pôr o campo de digitação na linha do placar; ou subir a altura mínima da janela para cerca de 720. | confirmado (medido: 139 px de lista) | A072 |
| R-17 | `interface/rebanho/contagem.py:371-377` | Janela Contagens anteriores: a última coluna ("De fora") abre cortada e Lote não mostra "Desmama 2026". | Abrir com 1020x420 (ou reduzir Nome, Início e Fim) e Lote com 120. | confirmado (colunas somam 950 para cerca de 901 px úteis) | A074 |
| R-18 | `interface/rebanho/contagem.py:387-389` | Com "Abrir o relatório no navegador" desmarcado, "Emitir o relatório da selecionada" grava o arquivo e não mostra nada; o usuário clica de novo e cria arquivos repetidos. | Passar `abrir_depois=True` nesse botão, como os outros botões de emissão manual. Nas emissões automáticas com a opção desligada, mostrar "Relatório salvo em <caminho>". | confirmado pelo código (só ocorre com a opção fora do padrão) | A197 |
| R-19 | `interface/rebanho/contagem.py:255`; `interface/dialogos/relatorios.py:13` | O relatório da contagem não obedece a nenhuma opção da janela Relatórios: com todas as caixas desmarcadas, sai um arquivo a cada contagem, sem pergunta. | Criar a opção "Oferecer relatório ao finalizar cada contagem" (`relatorio_contagem_auto`, ligada por padrão) e testá-la em `finalizar()` antes da pergunta. | confirmado pelo código (execução do auditor gerou o arquivo com tudo desligado) | A198 |
| R-20 | `interface/rebanho/contagem.py:168`, `:373`, `:379`; `relatorios.py:182-188` | Durante uma contagem, o botão "Contagens anteriores…" fica desligado: não dá para imprimir a lista parcial de quem falta nem consultar uma contagem antiga. O relatório de contagem aberta, se emitido, não se declara parcial. A janela não tem a coluna "Sem animal". | Manter o botão ligado durante a contagem (a janela só lê) ou criar "Relatório parcial". No relatório de contagem aberta, pôr "PARCIAL" no título e "ainda não lidos" no lugar de "faltando". Acrescentar a coluna "Sem animal". | confirmado pelo código | A203 |
| R-21 | `interface/rebanho/contagem.py:120`, `:225`, `:266`; regra `rebanho.py:204` | Primeiro uso: a aba Contagem manda "Escolha a fazenda" com a lista vazia e não diz onde cadastrar uma. | Sem nenhuma fazenda cadastrada, mostrar "Cadastre a primeira fazenda na aba Fazendas antes de contar" (ou pôr o botão ➕ Nova na aba). Em Identificar, "Cadastre a fazenda no botão ➕ Nova ao lado". | confirmado (reproduzido com banco novo) | A227 |

### Identificar animais e Transferir

| Código | Onde | O que acontece | O que mudar | Conferência | Achados |
|---|---|---|---|---|---|
| R-22 | `interface/rebanho/identificar.py:49`, `:236-239`; `interface/rebanho/ficha.py:45-52`; regra `rebanho.py:196-199` | Nascimento aceita qualquer texto ("31/02/2099 xyz") e vira o padrão dos próximos animais; sexo e categoria não são conferidos (Macho + Vaca passa). Vale também para a ficha. | Definir um formato de nascimento, indicá-lo no rótulo e validar na regra (data existente e não futura). Avisar, sem bloquear, quando sexo e categoria não combinam. Decidir se categoria é livre. Ver "Depende de decisão". | confirmado (reproduzido). Rebaixado de média: o nascimento não entra em nenhum cálculo hoje | A020 |
| R-23 | `interface/rebanho/identificar.py:167`, `:222`, `:228-234`; `docs/REBANHO.md:105` | A faixa diz "Enter grava o animal", mas com "usar marca de fogo" marcado (o padrão) o primeiro Enter só leva o cursor à marca; grava no segundo. O REBANHO.md não conta que chip sem animal lido em Animais/Fazendas vai para Identificar, nem que com ficha aberta a leitura é recusada. | Montar o texto conforme a opção ("Enter segue para a marca de fogo; outro Enter grava"). Completar a linha 105 do REBANHO.md com os dois casos (ajustar o segundo depois do R-01). | confirmado pelo código | A136 |
| R-24 | `interface/rebanho/transferir.py:123` | Mudança só de pasto aparece como "TRANSFERIDO … Santa Rita → Santa Rita", sem citar o pasto. | Quando a fazenda é a mesma, mostrar "PASTO ALTERADO: animal … · Santa Rita, pasto Fundo"; nos outros casos, acrescentar o pasto quando informado. | confirmado (reproduzido) | A026 |
| R-25 | `interface/rebanho/transferir.py:104-106`; `interface/rebanho/contagem.py:294-299` | Em Transferir, digitar o número sem ter escolhido o destino apaga o número junto com a mensagem "Escolha a fazenda de destino". O mesmo acontece em erros da Contagem. | Limpar o campo só quando a operação der certo; em erro, manter o texto selecionado. No erro de destino vazio, levar o cursor para a lista de fazendas. | confirmado (reproduzido) | A241 |
| R-26 | `interface/rebanho/transferir.py:57`, `:120`; `interface/rebanho/contagem.py:105-110` | Transferir e Contagem mostram o animal inteiro numa coluna só, que corta a marca de fogo no tamanho mínimo; em Transferir o número aparece duas vezes. Identificar e Animais usam colunas separadas. | Usar nas quatro telas as mesmas colunas (Animal, Chip, Brinco numerado, Marca de fogo), reaproveitando o que a aba Animais já faz. | confirmado (medido: 338 px para 378) | A070 |

### Ficha do animal, aba Animais e Fazendas

| Código | Onde | O que acontece | O que mudar | Conferência | Achados |
|---|---|---|---|---|---|
| R-27 | `interface/rebanho/ficha.py:124-134` | Esc, "Fechar (Esc)" e o fechamento da janela descartam as correções não salvas sem perguntar. | Em `fechar()`, comparar os campos com o que está gravado; se houver diferença, perguntar "Salvar as correções?" (Sim / Não / Cancelar). | confirmado (reproduzido: raça escolhida, Esc, raça continua vazia) | A030 |
| R-28 | `interface/rebanho/ficha.py:11-13`, `:99-102`; regra `rebanho.py:147-156`, `:319-325` | Corrigir o pasto na ficha não mexe em "Fazendas por onde passou", que continua marcando o pasto antigo como "(está aqui)". Uma troca de pasto na mesma fazenda aparece como outra passagem pela fazenda. | Fazer a correção de pasto passar pela transferência (mesma fazenda, pasto novo), que já gera o evento certo, ou tirar o pasto dos campos de correção. Juntar passagens seguidas da mesma fazenda, ou renomear a aba para "Fazendas e pastos". Ver "Depende de decisão". | confirmado (reproduzido) | A025 |
| R-29 | `interface/rebanho/ficha.py:28`, `:52`, `:55` | Observação é um campo de uma linha com 22 caracteres; no tamanho mínimo da ficha, a nota de rodapé e a coluna Detalhes saem da janela; há uma tarja cinza vazia sob Observação. | Observação com 3 linhas; coluna Detalhes inicial menor (cerca de 300) e tamanho mínimo de cerca de 960x600; trocar o rótulo de aviso por `ttk.Label`. | confirmado (medido: a ficha pede 1122x573, mais que o mínimo de 860x520) | A075 |
| R-30 | `interface/rebanho/ficha.py:23`; `interface/rebanho/contagem.py:367`; `interface/rebanho/fazendas.py:44`; `interface/rebanho/transferir.py:151` | Se der erro ao montar uma dessas quatro janelas, o programa fica achando que há janela aberta: não troca de módulo, F3 não abre e as leituras do Rebanho são recusadas até reiniciar. | Envolver a montagem das quatro em proteção que desfaça a marca `dialogo_aberto`, destrua a janela parcial e relance o erro, como já existe em `dialogos/editar_brinco.py:18-22`. Mais robusto: guardar a referência da janela e considerar "aberta" só se ela existir. | confirmado com erro injetado; não se achou caminho normal que provoque a falha | A161 |
| R-31 | `interface/rebanho/animais.py:54`, `:19`, `:64` | O rótulo de totais é cortado quando há animais selecionados ("· 2 sel"), e a última coluna perde 14 px. A lista não tem coluna Situação. | Encurtar o rótulo e reduzir uma coluna curta. Acrescentar a coluna Situação junto com a baixa de animais (R-11); hoje nenhum animal muda de situação. | confirmado (medido: 342 de 409 px) | A067 |
| R-32 | `interface/rebanho/animais.py:101-106`; `armazenamento/planilhas.py:33-39` | A planilha de animais sai com cabeçalhos em minúsculas e com chip formatado com espaço e brinco numa coluna só, o que impede cruzar com a planilha do Cadastro de brincos. Não há aviso de que salvou, nem tratamento de erro de gravação (como nas outras exportações). | Exportar os cabeçalhos como estão na lista; acrescentar uma coluna com o chip de 15 dígitos cru, protegido como texto; mensagem "Planilha salva: N linhas" e tratamento de erro num ponto comum a todas as exportações. | confirmado pelo código. A "situação em código" não é divergência: o Cadastro faz igual | A201 |
| R-33 | `interface/rebanho/fazendas.py:19`, `:34-37`; `interface/rebanho/animais.py:99`; `interface/rebanho/identificar.py:127-128` | (1) "Editar" na aba Fazendas fica ligado sem seleção e não faz nada. (2) Depois de "Transferir selecionados", a tela não diz quantos foram de fato transferidos. (3) Delete/Backspace apagam na lista de Identificar, mas não em Transferir e Contagem. (4) Não há como excluir uma fazenda criada por engano. | (1) Desligar "Editar" sem seleção. (2) Mostrar "N transferido(s), M já estavam em …". (3) Regra única para Delete nas três listas, só com linha marcada (junto com o R-07). (4) Permitir excluir fazenda sem animais nem histórico. O Enter na janela Transferir animais está no R-34. | confirmado (os pontos conferidos no código e em execução) | A031 |

### Teclado, textos e padrão entre telas

| Código | Onde | O que acontece | O que mudar | Conferência | Achados |
|---|---|---|---|---|---|
| R-34 | `interface/rebanho/ficha.py:129-134`; `interface/rebanho/transferir.py:188-195`; `interface/rebanho/fazendas.py:81-85` | Cada janela tem um padrão: na ficha do animal e em "Transferir animais" o Enter não confirma; "Cancelar" ora traz "(Esc)", ora não. Na ficha, o Tab chega em "Fechar (Esc)" antes de "Salvar correções", e ao fechar o cursor não volta ao campo de trabalho. | Padrão único: "<ação> (Enter)" e "Cancelar/Fechar (Esc)", na mesma posição. Ficha: criar "Salvar correções (Enter)" antes de "Fechar (Esc)", ligar `<Return>`/`<KP_Enter>` a salvar e, ao fechar, chamar `app.area_rebanho.focar()`. Transferir animais: Enter confirma e o cursor começa na lista da fazenda. | confirmado pelo código e por execução (janela só com Esc ligado) | A078, A238 |
| R-35 | `interface/rebanho/identificar.py:125`; `interface/rebanho/transferir.py:62`; `interface/rebanho/contagem.py:117`; `interface/dialogos/cadastro_rapido.py:177`; `interface/tema.py:68` | Com Caps Lock ligado, Cmd+Z e Cmd+A não respondem. | Criar em `tema.py` uma função única que ligue o atalho nas formas minúscula e maiúscula (Command e Control) e usá-la em todos esses pontos. | confirmado pelo código e pelo comportamento do Tk; não testado em teclado físico | A232 |
| R-36 | `interface/rebanho/identificar.py:123-126`; `interface/rebanho/transferir.py:61-63`; `interface/rebanho/contagem.py:116-118`; `interface/dialogos/cadastro_rapido.py:177-178` | Com um número pela metade no campo, Cmd+Z não desfaz a digitação: apaga o último animal, transferência ou leitura gravados, sem confirmar. | Se o campo tiver texto, o primeiro Cmd+Z só limpa o campo e mostra "Cmd+Z de novo apaga o último"; apagar o registro só com os campos vazios. | confirmado (reproduzido: "55" no campo, animal nº 3 apagado) | A237 |
| R-37 | `interface/rebanho/modulo.py:35`, `:43-54` | Não há atalho para trocar de aba pelo teclado, e nas abas Animais e Fazendas o cursor fica num campo da aba anterior, já escondida. | Chamar `enable_traversal()` nas barras de abas (Estoque, Rebanho, listas da Contagem, ficha) para Ctrl+Tab valer em qualquer campo, e citar o atalho na tela ou no manual. Dar `focar()` às abas Animais (campo Buscar) e Fazendas (lista). | confirmado em execução | A236 |
| R-38 | `interface/rebanho/contagem.py:66-72`; `interface/rebanho/identificar.py:102-113`; `interface/janela_principal.py:125-128`, `:212-222`; `interface/abas/cadastro.py:48-49` | A ordem do Tab não segue a tela: na Contagem, passa pelos botões "Contagens anteriores…" e "Iniciar contagem" antes de Observações; nos grupos de botões à direita, a ordem é invertida. | Criar os componentes na ordem em que aparecem: Observações antes dos botões; grupos da direita dentro de um quadro alinhado à direita, na ordem visual; lista antes do rodapé. (A ficha está no R-34.) | confirmado em execução (Contagem) e pelo código (demais) | A240 |
| R-39 | `interface/rebanho/transferir.py:52-54`; `interface/rebanho/identificar.py:104-106`; `interface/rebanho/contagem.py:93-95`; `interface/rebanho/ficha.py:86` | A mesma coisa tem nomes diferentes: "Apagar último", "Desfazer a última", "Apagar última leitura"; brinco "visual" no Estoque e "numerado" no Rebanho; a ficha mostra "situação: rebanho" (valor interno); "Lote" é de brincos num módulo e de animais no outro. | Escolher um termo para o brinco sem chip e usá-lo nos dois módulos e na documentação; mostrar a situação com rótulo ("No rebanho"); manter "Desfazer" só para transferência, se for intencional, e documentar. Ver "Depende de decisão". | confirmado pelo código | A032 |
| R-40 | `interface/rebanho/identificar.py:108` (e botões equivalentes das outras telas) | Nenhuma tela destaca o botão principal; em Contagem, "Iniciar contagem" tem o mesmo peso de "Contagens anteriores…". | Opcional: marcar o botão principal de cada janela como padrão (`default="active"`) e afastar "Contagens anteriores…" do botão Iniciar/Finalizar. | confirmado (não há botão padrão em nenhuma tela); é melhoria de aparência, fim da fila | A077 |

---

## Refutados

Nenhum dos 45 achados desta parte foi refutado. Ressalvas feitas pela verificação, já incorporadas acima:

- **A231 (R-09):** o número digitado substitui o lote, não se junta a ele; o defeito continua.
- **A201 (R-32):** a "situação em código" e a falta de aviso de conclusão não são diferenças do Rebanho (o Estoque faz igual); o que é próprio do Rebanho são os cabeçalhos em minúsculas e o chip formatado.
- **A067 (R-31):** a linha laranja sem explicação não acontece hoje, porque nenhum animal muda de situação.
- **A161 (R-30):** só foi provocado com erro injetado.
- **A016 e A162 (R-01):** mesmo defeito, gravidades diferentes (alta e média); ficou alta.

## Depende de decisão

- **R-01 — leitura com janela aberta fora da Contagem:** só avisar que a leitura foi ignorada, ou fechar a janela e tratar a leitura. (Na Contagem a recomendação é registrar sempre.)
- **R-03 — esperados da contagem:** congelar a lista no início (transferências posteriores não mudam o resultado) ou recalcular e mostrar à parte quem "saiu durante a contagem".
- **R-04 — lote da contagem:** lista só de escolha ou campo livre com confirmação quando der 0 esperados; e se haverá "Reabrir a última contagem finalizada".
- **R-07 — apagar/desfazer:** dois botões (o segundo desligado sem seleção) ou um botão só que troca de rótulo, como no Estoque.
- **R-08 — segundo chip antes do Enter:** aceitar o novo chip com aviso e som diferente, ou recusá-lo até Enter ou Esc.
- **R-11 — baixa de animais:** implementar agora (inclui decidir o que acontece com os brincos do animal) ou só avisar na ficha e no manual que ainda não existe.
- **R-22 — nascimento e categoria:** qual formato de nascimento (ano, mês/ano ou dia/mês/ano) e se categoria é lista fechada ou texto livre.
- **R-28 — pasto na ficha:** a troca de pasto pela ficha vira movimento (aparece na linha do tempo) ou o pasto sai dos campos de correção e só muda pela aba Transferir.
- **R-19 — relatório da contagem:** criar a nova caixa na janela Relatórios ou fazer a contagem obedecer à caixa do relatório de sessão.
- **R-20 — durante a contagem:** liberar "Contagens anteriores…" ou criar um botão "Relatório parcial".
- **R-36 — Cmd+Z:** manter como "apagar o último" (com a trava de campo vazio) ou devolver ao Cmd+Z o desfazer de texto e deixar o apagar só no botão.
- **R-39 — vocabulário:** "visual" ou "numerado" para o brinco sem chip; "Apagar" ou "Desfazer".
- **R-40 — destaque do botão principal:** opcional; fazer ou não.
