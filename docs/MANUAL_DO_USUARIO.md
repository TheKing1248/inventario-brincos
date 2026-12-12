# Manual do usuário

## 1. Abrindo o programa

Dê dois cliques em **`Iniciar Inventário.command`**. Uma janela do Terminal se abre e, logo depois, a tela inicial.

> **Por que pelo Terminal?** No macOS, só programas com permissão de Bluetooth podem falar com o bastão. Essa permissão é dada ao app Terminal, não ao Python. Por isso o atalho abre o programa por ele. Não feche a janela do Terminal enquanto usa o programa.

### Tela inicial

A tela inicial mostra o carregamento em etapas, cada uma com ✓ (certo) ou ⚠ (atenção):

1. Preparando a pasta de dados
2. Lendo as configurações
3. Conferindo o selo SHA-256 do banco (avisa se o arquivo mudou desde o último fechamento)
4. Abrindo o banco de dados
5. Verificando a integridade do banco
6. Conferindo se a última execução terminou bem (detecta travamentos)
7. Carregando o resumo (brincos cadastrados e em estoque)

Depois vêm as opções em **Como começar**:

| Opção | Para que serve |
|---|---|
| Modo de leitura | Entrada, Saída ou Conferência |
| Continuar a sessão aberta | Se a última sessão ficou aberta, continua nela. Desmarcado, ela é encerrada. |
| Conectar ao bastão automaticamente | Conecta ao último bastão usado |
| Fazer backup antes de começar | Só aparece habilitado se já houver pasta de backup escolhida |
| Abrir com o modo debug | Abre junto a janela que mostra tudo o que o programa faz |
| Mostrar estas opções ao iniciar | Desmarcado, o programa começa direto. Se houver problema no banco ou um travamento, as opções aparecem de qualquer jeito. |

Aperte **Enter** ou clique em **Começar**.

### Se o programa tinha fechado sozinho

Se a última execução foi interrompida (travamento, queda de energia, computador desligado), aparece um quadro laranja com:

- quando foi a última atividade;
- a sessão que estava aberta e o modo;
- quantos brincos já estavam salvos;
- a última leitura gravada;
- as opções em uso (lote, local, motivo de saída).

Você escolhe:

- **Retomar a sessão de onde parou:** volta no mesmo modo, com as mesmas opções. É só continuar lendo.
- **Finalizar essa sessão agora:** encerra a sessão, gera o relatório e, se for conferência, mostra o que está faltando.

Nenhuma leitura que apareceu na tela se perde. Se o último brinco lido antes da queda não aparecer como "última leitura", leia-o de novo.

## 2. A janela principal

No alto da janela fica a **barra de módulos**: **🏷 Estoque de brincos** e **🐄 Rebanho**. Clique num deles, ou use **Cmd+1** e **Cmd+2**. O bastão, os relatórios, o banco de dados e as opções valem para os dois. As leituras do bastão vão para o módulo que estiver na tela. O programa abre no módulo usado por último.

O módulo Rebanho tem o seu próprio guia: [REBANHO.md](REBANHO.md). O restante deste manual trata do módulo Estoque.

```
┌────────────────────────────────────────────────────────────────────────┐
│ ● Conectado: RFID_UART [Procurar bastão] [Desconectar]                 │  bastão e menus
│                              [📄 Relatórios] [📁 Banco] [⚙️ Opções ▾]  │
├────────────────────────────────────────────────────────────────────────┤
│ Modo: (•) ➕ Entrada  ( ) ➖ Saída  ( ) 🔍 Conferência │ opção do modo │  modo
│ Sessão aberta: …  [↩ Retomar última sessão] [Nova sessão] [Finalizar sessão] │  sessão
├────────────────────────────────────────────────────────────────────────┤
│ 901 025000195597  ADICIONADO ao estoque      12 adicionados  Em estoque: 340 │  faixa de resumo
├────────────────────────────────────────────────────────────────────────┤
│ [⌨️ Digitar brincos (F3)]                  [Cadastrar/editar o último brinco (F2)] │
├────────────────────────────────────────────────────────────────────────┤
│ Leituras da sessão | Cadastro | Conferência | Sessões anteriores | Monitor │  abas
└────────────────────────────────────────────────────────────────────────┘
```

A tela é lida de cima para baixo: primeiro o bastão, depois o modo e a sessão, a faixa de resumo (última leitura, contador da sessão e total em estoque) e, embaixo, as abas com as listas.

### Barra superior

- **Situação do bastão:** procurando, conectando, conectado ou desconectado. Se o bastão desligar ou sair do alcance, o programa tenta reconectar sozinho.
- **Procurar bastão:** procura aparelhos Bluetooth por 8 segundos e mostra a lista para você escolher. O escolhido fica salvo para as próximas vezes.
- **📄 Relatórios** e **📁 Banco de dados:** explicados adiante.
- **⚙️ Opções:** um menu com três itens de ligar e desligar:
  - **Som a cada leitura;**
  - **Modo debug:** explicado adiante.

### Modo e sessão

- **Modo:** Entrada, Saída ou Conferência. Ao lado aparece só a opção do modo escolhido (lote e local na Entrada, motivo na Saída).
- **⌨️ Digitar brincos (F3):** abre a janela para digitar brincos em sequência, só com o teclado (veja a seção 4).
- **Cadastrar / editar o último brinco (F2):** abre o cadastro do último brinco lido.

### Voltar para a última sessão

O botão **↩ Retomar última sessão**, ao lado de **Nova sessão**, reabre a sessão mais recente e continua nela, com o mesmo modo: as próximas leituras entram nessa sessão, e não numa nova. Use quando a sessão foi finalizada sem querer, ou quando o programa fechou no meio e você escolheu não retomar na tela inicial.

O botão mostra o número da sessão que será retomada e fica desligado enquanto houver uma sessão aberta. Para voltar a uma sessão mais antiga, use a aba **Sessões anteriores**.

### As tabelas

Vale para todas as abas:

- **Ordenar:** clique no título de uma coluna para ordenar por ela. Clique de novo para inverter. Uma seta no título mostra a ordem.
- **Seleção:** a linha selecionada fica azul e continua selecionada mesmo quando chegam leituras novas.

### Cores e sons de cada leitura

Cada leitura aparece na janela **Digitar brincos**, que abre sozinha quando o bastão lê um brinco, e também na faixa de resumo da tela principal. A faixa muda de cor e toca um som diferente para cada resultado. Assim dá para trabalhar olhando o animal, não a tela:

| Cor | Som | Significa |
|---|---|---|
| 🟩 verde | Glass | deu certo: adicionado, removido, encontrado |
| 🟨 amarelo | Tink | repetido: já lido nesta sessão, já estava no estoque, já estava fora |
| 🟦 azul | Hero | brinco não cadastrado |
| 🟪 roxo | Glass | saiu do estoque |
| 🟥 vermelho | Basso | problema: consta como fora do estoque numa conferência, ou erro |

À direita ficam o **contador da sessão** e o **total em estoque**.

## 3. Os três modos

Cada modo tem sua própria sessão. Trocar de modo encerra a sessão atual, e a próxima leitura abre uma nova automaticamente.

### ➕ Entrada

Para brincos que chegaram e vão para o estoque.

- **Brinco novo:** é cadastrado e entra no estoque com o **lote** e o **local** preenchidos nas opções do modo (opcionais).
- **Brinco que estava fora** (vendido, removido…): volta ao estoque.
- **Brinco que já estava no estoque:** aviso amarelo, nada muda.

### ➖ Saída

Para brincos que saem do estoque. Escolha antes o **motivo**: removido, vendido, morto ou perdido.

- **Brinco no estoque:** sai com o motivo escolhido.
- **Brinco que já estava fora:** aviso amarelo.
- **Brinco não cadastrado:** aviso vermelho, nada é removido.

### 🔍 Conferência

Para contar o estoque. Leia todos os brincos em sequência e clique em **Finalizar sessão**.

O programa abre a aba **Conferência** com:

- ✅ **Encontrados:** no estoque e lidos;
- ❌ **Faltando:** no estoque, mas não lidos;
- 🆕 **Não cadastrados:** lidos, mas desconhecidos;
- ⚠️ **Fora do estoque:** lidos, mas cadastrados como vendido, perdido etc.

Em seguida abre a janela **"Brincos lidos que não estão no estoque"**. Marque os brincos e escolha:

- **➕ Adicionar selecionados ao estoque:** cadastra se preciso e coloca como "ativo", com lote e local opcionais;
- **Só cadastrar, como perdido (fora do estoque);**
- **Editar um a um…;**
- **Deixar como está.**

## 4. Brincos visuais (sem chip)

Os brincos numerados a laser não têm chip e não são lidos pelo bastão. Para registrá-los:

1. Na tela principal, clique em **⌨️ Digitar brincos** ou aperte **F3**. Abre uma janela com o cursor já no campo do número.
2. Digite o **número** (o teclado numérico serve) e aperte **Enter**. O brinco é registrado, o campo esvazia e já está pronto para o próximo.
3. Para trocar a **cor**, use as **setas** (↓ → próxima, ↑ ← anterior). A cor escolhida fica marcada com ▶ e vale para os próximos brincos. A lista: Amarelo, Azul, Vermelho, Verde, Laranja, Branco, Preto, Rosa, Roxo.

Cada brinco digitado passa pelo mesmo processo de um brinco lido pelo bastão, valendo o modo atual: em **Entrada** entra no estoque, em **Saída** sai, em **Conferência** é marcado como conferido. O topo da janela diz qual é o modo, e dá para trocar o modo na tela principal com a janela aberta.

| Tecla | O que faz |
|---|---|
| **Enter** (o comum ou o do teclado numérico) | registra o brinco e passa para o próximo |
| **Setas** | trocam a cor |
| **F2** | alterna entre brinco visual e brinco com chip (15 dígitos) |
| **F4** | inserir em lote: número inicial, número final e cor |
| **Cmd+Z** | apaga o último brinco inserido |
| **Esc** | fecha a janela |

O resultado de cada brinco aparece numa faixa colorida na própria janela e na lista de baixo, sem aviso para confirmar.

**Brincos com chip na mesma janela.** As leituras do bastão aparecem nessa mesma lista, misturadas com os brincos digitados. Se o bastão ler um brinco com a janela fechada, ela abre sozinha. (Se outra janela estiver aberta, como a ficha de um brinco, a leitura é gravada e aparece só na faixa de resumo.)

**Inserir em lote.** Para uma sequência de brincos visuais da mesma cor (por exemplo, do 0001 ao 0100):

1. Na janela, aperte **F4** ou clique em **Inserir em lote…**.
2. Digite o **número inicial** e aperte Enter (ou Tab).
3. Digite o **número final**. Se precisar, troque a **cor** com as setas.
4. Confira a faixa azul, que mostra quantos brincos serão inseridos e de qual número a qual, e aperte **Enter**.

Cada brinco do lote vale como um brinco digitado, no modo atual. Os zeros à esquerda do número inicial são mantidos: de 0098 a 0102 saem 0098, 0099, 0100, 0101 e 0102. O máximo é de 5.000 brincos por lote. Se a faixa não fizer sentido (final menor que o inicial, letras diferentes no inicial e no final), a faixa fica vermelha com o motivo e nada é gravado.

**Números com letra.** O número do brinco pode ter letras, como R08. No lote, as letras da frente são mantidas e só a parte numérica varia: de **R08** a **R50** saem R08, R09, …, R50 (43 brincos). No número final a letra pode ser omitida (R08 a 50 dá o mesmo). Tanto faz digitar em maiúsculas ou minúsculas: o campo mostra e grava em maiúsculas. Depois do lote, a lista mostra o resultado de cada brinco, e qualquer um deles pode ser apagado. Pela aba Cadastro, o lote só cadastra, e pula os números que já existem nessa cor.

**Apagar um brinco inserido.** Serve para corrigir um número digitado errado ou uma leitura feita por engano:

- **Cmd+Z** ou o botão **Apagar último** apaga o último da lista;
- para apagar outro, clique na linha dele e depois em **Apagar selecionado** (ou aperte Delete).

Apagar desfaz o que aquele brinco mudou: a leitura sai da sessão e o brinco volta a ser o que era antes. Um brinco que tinha sido criado por essa leitura sai do cadastro; um brinco que já existia e saiu do estoque volta para o estoque. Se o mesmo brinco foi lido de novo depois, nessa janela, essas leituras repetidas saem junto. Só dá para apagar o que está na lista da janela; depois de fechá-la, use a aba Cadastro.

Internamente, ele é guardado como `V-COR-NÚMERO` (por exemplo `V-AZUL-0077`) e aparece como **"Azul nº 0077"**. O mesmo número em cores diferentes são brincos diferentes.

A janela também aceita chips digitados, se o bastão falhar: aperte **F2** e digite os 15 dígitos.

## 5. As abas

| Aba | Conteúdo |
|---|---|
| **Leituras** | brincos lidos na sessão atual, com resultado, horário e quantas vezes foram lidos |
| **Cadastro** | todos os brincos; busca por número, descrição, lote, local ou cor; filtro por tipo; duplo clique ou **Editar** para alterar; **➕ Inserir brincos** (cadastro rápido); excluir um ou vários; importar e exportar planilha CSV |
| **Conferência** | resultado da última conferência, com filtros e exportação |
| **Sessões** | histórico de todas as sessões; selecione e clique em **Abrir** para ver, conferir ou continuar uma sessão antiga |
| **Monitor** | o texto bruto que chega do bastão, útil para diagnóstico |

### Planilhas

- **Exportar:** gera um CSV separado por `;`, com acentos corretos, que abre direto no Excel.
- **Importar:** aceita CSV separado por `;`, `,` ou tabulação. As colunas são reconhecidas pelo nome no cabeçalho: brinco, número, descrição, lote, local, situação, cor, tipo, observação. Sem cabeçalho, a primeira coluna é tratada como o número do brinco.
  - Uma linha sem chip, mas com número e cor da lista, vira brinco visual.
  - A importação é "tudo ou nada": se der erro no meio, nada é gravado.

### Selecionar e excluir vários brincos no Cadastro

- **Um brinco:** clique na linha.
- **Vários seguidos:** clique no primeiro e, segurando **Shift**, clique no último.
- **Vários salteados:** segure **Cmd** e clique em cada um.
- **Todos os da lista:** botão **Selecionar todos** ou **Cmd+A**. Use antes a busca ou o filtro de tipo para ficar só com os que interessam.
- **Limpar seleção:** tira a marcação de todos.

A linha de cima mostra quantos estão selecionados. O botão **Excluir** muda para "Excluir N selecionados", mostra a lista e pede confirmação antes de apagar. A tecla **Delete** faz o mesmo. As leituras antigas desses brincos continuam guardadas.

**Editar** só fica disponível com um único brinco selecionado.

### Cadastro rápido: inserir vários brincos só com o teclado

Na aba Cadastro, **➕ Inserir brincos** abre a mesma janela, com uma diferença: aqui o brinco só entra no cadastro, sem contar como leitura de uma sessão. Serve para cadastrar brincos fora de um inventário:

1. Digite o número (o teclado numérico serve).
2. Aperte **Enter**. O brinco é gravado como ativo, o campo esvazia e já está pronto para o próximo número.

| Tecla | O que faz |
|---|---|
| **Enter** (o comum ou o do teclado numérico) | grava o brinco e passa para o próximo |
| **Setas** ↓ → / ↑ ← | próxima cor / cor anterior (dá a volta na lista) |
| **F2** | alterna entre brinco visual (número + cor) e brinco com chip (15 dígitos) |
| **Cmd+Z** | apaga o último brinco inserido nesta janela (ou clique numa linha e em **Apagar selecionado**) |
| **Esc** | fecha a janela |

- A cor escolhida fica marcada com ▶ e vale para os próximos brincos até você trocar.
- **Lote** e **Local** são opcionais e valem para todos os brincos inseridos em seguida.
- O resultado de cada inserção aparece numa faixa na própria janela: verde quando gravou, vermelha quando recusou (número já cadastrado nessa cor, ou chip sem 15 dígitos). Não abre aviso para confirmar. O número recusado fica selecionado: basta digitar o certo por cima.
- A lista de baixo mostra o que foi inserido agora, do mais recente para o mais antigo.
- Ao reabrir, a janela lembra o tipo, a cor, o lote e o local usados da última vez.

Para preencher descrição ou observação de um brinco, use **Editar** na aba Cadastro.

## 6. Relatórios (📄)

Os relatórios são arquivos HTML. Abrem no navegador e podem ser impressos ou salvos como PDF (Arquivo → Imprimir → Salvar como PDF).

- **Relatório da sessão** (ao finalizar cada sessão):
  - tipo, horários, duração e local;
  - resumo por resultado;
  - todos os brincos lidos;
  - na conferência, os faltantes e os não cadastrados;
  - resultado da verificação de integridade;
  - se a sessão foi retomada após um travamento.
- **Relatório da situação geral** (ao fechar o programa):
  - totais;
  - sessões feitas nesse uso;
  - quantidades por situação, tipo, lote, local e cor;
  - **lista de todos os brincos cadastrados**;
  - integridade, selo SHA-256 e último backup.

Na janela 📄 você liga ou desliga cada relatório automático, escolhe se ele abre sozinho, escolhe a pasta (padrão: `dados/relatorios`) e gera relatórios na hora.

## 7. Banco de dados, integridade e backup (📁)

- **Localização:** mostra o caminho do arquivo do banco. Dá para copiar o caminho e **abrir no Finder**.
- **Integridade:** mostra a última verificação e o selo SHA-256. O botão **🔎 Verificar integridade agora** roda a verificação completa.
- **Backup:**
  - escolha uma pasta (pen drive, iCloud, Google Drive…);
  - **💾 Fazer backup agora:** cópia verificada, com nome `inventario_backup_…`; esses **nunca são apagados**;
  - **Backup automático ao fechar:** nome `inventario_auto_…`; guarda os 30 mais recentes e apaga os mais antigos;
  - **♻️ Restaurar backup…:** escolha o arquivo; ele é verificado antes. Uma cópia do banco atual é guardada em `dados/antes_de_restaurar/` e só então o conteúdo é substituído.

Detalhes técnicos em [Integridade, backup e recuperação](INTEGRIDADE_E_RECUPERACAO.md).

## 8. Modo debug

Abre uma janela que mostra, ao vivo, tudo o que o programa faz:

- **Bluetooth:** busca, conexão, cada pacote recebido do bastão;
- **Banco (SQL):** cada comando executado;
- **Programa:** cada leitura, decisão, troca de modo, backup, relatório.

Dá para filtrar por nível (DEBUG, INFO, WARNING, ERROR), categoria e texto; **Pausar**, **Limpar**, **Salvar cópia…** e **Abrir arquivo de log** (`dados/inventario.log`). A escolha de ligar ou desligar o modo debug fica salva.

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
| Bastão não conecta | Ligue o bastão, deixe-o perto do Mac e clique em **Procurar bastão**. Confira se o Bluetooth do Mac está ligado e se o Terminal tem permissão de Bluetooth (Ajustes do Sistema → Privacidade e Segurança → Bluetooth). |
| "O programa já está aberto em outra janela" | Já existe uma cópia aberta. Use essa (só uma pode usar o banco por vez). |
| Botões precisam de dois cliques | Acontece com Tk 8.6.12 ou mais antigo. Use um Python com Tk 8.6.13 ou mais novo (veja o README). |
| Aviso "o banco mudou desde o último fechamento" | O programa não foi fechado normalmente, ou o arquivo foi alterado por fora. A integridade é verificada logo em seguida. Se estiver íntegro, pode seguir. |
| "Banco com problemas" | Abra 📁 Banco de dados → **Restaurar backup…** e escolha o backup mais recente. |
| A tela inicial para em "✗ Abrindo o banco de dados" | O arquivo do banco está ilegível. Clique em **♻️ Restaurar um backup…** ali mesmo e escolha o backup mais recente. Os arquivos com defeito ficam guardados em `dados/banco_com_defeito_<data>/`. |
| "… já está cadastrado. Nada foi gravado." no cadastro rápido | Esse número já existe nessa cor. Confira a cor escolhida, ou procure o brinco na aba Cadastro e use **Editar**. |
| Fechei a janela do Terminal sem querer | O programa fecha direito sozinho (verifica, sela e marca o fechamento). Só o relatório geral não é emitido, a menos que "Perguntar antes de emitir" esteja desligado. |
