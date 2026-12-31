# Versões

Cada versão tem um número `GRANDE.RECURSO.CORRECAO`, uma etiqueta no git (`v1.2.3`) e um instalador para macOS.
Desde a 3.0.0, quem monta e publica cada versão é o GitHub, e o programa instalado se atualiza sozinho. Como publicar uma versão: [docs/VERSOES_E_EMPACOTAMENTO.md](docs/VERSOES_E_EMPACOTAMENTO.md).

<!-- versões novas entram aqui -->

## 3.2.0 (31/12/2026)

- **Bastão e Balança, um menu para cada um:** no alto ficam dois botões iguais, que mostram se cada aparelho está ligado, a bateria do bastão e o peso da balança. **Conectar** passou para dentro do menu.
- **Situação, bateria e sinal** em cada menu, mudando na hora. A bateria da balança só aparece se ela informar.
- O sinal aparece no Mac; o Windows e o Linux não deixam medi-lo com o aparelho ligado.
- As opções do bastão saíram do **•••** e foram para o menu dele.
- **Ícones com o mesmo traço** em todo o programa, e ícones novos para o bastão e a balança.
- Na busca da balança, um aparelho sem nome também aparece, se estiver bem perto.
- Igual no aplicativo do celular 0.22. Os dados e o arquivo de troca não mudam.

## 3.1.0 (31/12/2026)

- **Balança S3 por Bluetooth**, além do cabo USB, junto com o bastão: o botão **Conectar balança** fica embaixo, em Vender e no Manejo.
- **A pesagem do Manejo também pega o peso da balança:** lê o brinco, grava o peso e segue.
- **O programa aprende a balança enquanto você trabalha.** O formato do peso no Bluetooth não é público. Digite o peso do visor: depois de três animais de pesos diferentes, se ele descobrir onde o peso está, pergunta se pode passar a pegá-lo sozinho.
- **O primeiro peso de uma balança nova é conferido** com o visor antes de ser gravado.
- **Só pesar:** tarefa nova no Manejo com gado, para animais sem brinco nem número. Cada peso, da balança ou digitado, vira o animal 1, 2, 3…, com contagem, total e média. Nenhum animal é criado no cadastro. As pesagens do celular chegam na sincronização.
- **Botão Balança** no alto de todas as telas, ao lado do botão do bastão: conectar, ver o peso, registro e desconectar.
- Igual no aplicativo do celular 0.21. Os dados continuam; o banco ganha as tabelas das pesagens (esquema 7), e uma versão anterior do programa não abre mais esse banco. Uma cópia é guardada antes de atualizar. Falta provar com a balança de verdade.

## 3.0.0 (30/12/2026)

- **O programa se atualiza pelo GitHub:** uma vez por dia ele procura versão nova. Se há, o Início mostra **Atualizar para a versão…**. Um clique baixa, confere o arquivo (SHA-256), troca o programa e abre de novo. Os dados não são tocados, e uma cópia do banco é guardada antes.
- **••• → Procurar versão nova…** procura na hora e mostra o que mudou.
- Esta é a primeira versão numerada com tudo o que entrou desde a 2.1.0: as telas novas, o cabo USB, a troca com o celular, o manejo, os dois modos, os pontos da fazenda o pente fino de 30/12/2026 e a venda de gado com a balança.
- **Histórico como tela:** um cartão por dia de curral, com o resumo do dia, a ficha de cada animal e quem faltou.
- Cada versão passa a ser montada, testada e publicada pelo GitHub, sem depender do Mac.

## 2.1.0 (12/12/2026)

**Recurso novo:** contagem do rebanho para o balanço: escolhe-se a fazenda, o lote e as observações e passa-se o bastão; a tela mostra contados, faltando e de fora, e emite o relatório da contagem


## 2.0.0 (11/12/2026)

**Mudança grande:** segundo módulo, Rebanho: barra de módulos no alto da janela, tela de campo para identificar animais (chip, brinco numerado e marca de fogo) que já dá saída no brinco, fazendas, transferência entre fazendas e ficha com a linha do tempo de cada animal


## 1.6.1 (11/12/2026)

**Correção:** o lote aceita números com letra na frente (por exemplo R08 a R50) e os campos mostram em maiúsculas o que é digitado


## 1.6.0 (11/12/2026)

**Recurso novo:** inserção de brincos em lote: número inicial, número final e cor (F4 na janela Digitar brincos)


## 1.5.2 (11/12/2026)

**Correção:** sair com Cmd+Q ou pelo Dock passa pelo fechamento normal (selo, backup, relatório), em vez de encerrar o programa de uma vez


## 1.5.1 (11/12/2026)

**Correção:** botão Retomar última sessão na tela principal, para voltar à sessão finalizada sem querer ou interrompida


## 1.5.0 (11/12/2026)

**Recurso novo:** as leituras do bastão aparecem na janela Digitar brincos (que abre sozinha), a tela principal fica só com uma faixa de resumo, e dá para apagar um brinco inserido (Cmd+Z ou Apagar selecionado)


## 1.4.0 (11/12/2026)

**Recurso novo:** cada instalador .dmg ganha um hash SHA-256 (arquivo .sha256 e lista SHA256SUMS.txt) e é publicado com o hash na página da versão no GitHub


## 1.3.1 (11/12/2026)

**Correção:** o botão Digitar brincos (F3) da tela principal abre a janela de digitação rápida; cada Enter vale como leitura no modo atual


## 1.3.0 (11/12/2026)

**Recurso novo:** cadastro rápido: janela para inserir brincos em sequência só com o teclado (Enter grava e passa ao próximo, setas trocam a cor, F2 alterna o tipo, Cmd+Z desfaz)


## 1.2.0 (11/12/2026)

**Recurso novo:** interface reorganizada, seleção e exclusão de vários brincos no Cadastro, tabelas ordenáveis e seleção que não se perde a cada leitura


## 1.1.1 (11/12/2026)

**Correção:** o comando de nova versão traz antes as alterações feitas direto no GitHub


## 1.1.0 (11/12/2026)

**Recurso novo:** aplicativo empacotado para macOS (.app e .dmg), versões numeradas e comando único para gerar cada versão


## 1.0 (11/12/2026)

Primeira versão: leitura por bastão BLE, modos Entrada, Saída e Conferência, brincos com chip e visuais, relatórios, integridade, backup, recuperação após travamento. Rodava só pelo código-fonte, sem aplicativo empacotado.
