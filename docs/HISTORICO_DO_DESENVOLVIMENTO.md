# Histórico do desenvolvimento

Registro, em ordem, de tudo o que foi feito: cada pedido, as decisões tomadas, os problemas encontrados e como foram resolvidos. O projeto foi desenvolvido em 11/12/2026, num Mac com macOS 27.2, junto com o assistente Claude (Anthropic).

---

## 1. Planejamento

**Pedido:** planejar um software de leitura e armazenamento em banco de dados para inventariar brincos com chip, lidos por um bastão.

**Feito:** um plano com:
- objetivos;
- teste de leitura antes de programar;
- escolha de tecnologia: Python, SQLite e interface local;
- modelo de dados (brincos, sessões, leituras);
- fases (MVP, cadastro e conciliação, extras);
- riscos: formato diferente por fabricante, Bluetooth instável, leituras duplicadas, perda de dados.

## 2. Entender o bastão e criar o programa

**Pedido:** um programa em Python, com interface gráfica simples e prática, para o bastão branco e azul, que usa Bluetooth LE.

**Feito:**
- **Diagnóstico:** a ferramenta `diagnostico_ble.py` faz busca BLE e exploração de serviços e características.
- **Problema:** o macOS encerrava o processo (código 134) ao usar Bluetooth fora de um app com permissão.
  **Solução:** rodar pelo Terminal, por arquivos `.command`.
- **Resultado:** o bastão foi identificado como `RFID_UART` (módulo MUYU MY-BT102), com serviço FFE0 e característica FFE1, que envia uma linha por leitura (detalhes em [Protocolo do bastão](PROTOCOLO_DO_BASTAO.md)).
- **Primeira versão:** conexão BLE numa thread com reconexão automática, SQLite e interface Tkinter. O teste com o bastão real gravou as primeiras leituras.

## 3. Modos Entrada, Saída e Conferência

**Pedido:** escolher entre adicionar, remover ou conferir o estoque só lendo os brincos em sequência, sem confirmar no computador.

**Feito:**
- **Modos:** os três modos, com regras automáticas por leitura (`estoque.py`). Cada modo tem a própria sessão.
- **Painel:** muda de cor, com som diferente para cada resultado, e mostra o contador da sessão e o total em estoque.
- **Opções por modo:** lote e local na entrada; motivo na saída (removido, vendido, morto, perdido).
- **Telas de apoio:** histórico de sessões com reabertura; cadastro com edição; importação e exportação de CSV compatível com o Excel.
- **Testes:** os três modos foram testados com um bastão simulado na interface real.

## 4. Brincos lidos fora do estoque

**Pedido:** ao fim da conferência, oferecer opções para os brincos lidos que não estão no estoque.

**Feito:** a janela "Brincos lidos que não estão no estoque", com as opções adicionar ao estoque (com lote e local), cadastrar como perdido, editar um a um ou deixar como está. Ela abre sozinha ao finalizar uma conferência.

## 5. Localização do banco de dados

**Pedido:** mostrar onde fica o banco e abrir a pasta.

**Feito:** a janela 📁 Banco de dados, com o caminho do arquivo, um botão para copiar e outro para abrir no Finder com o arquivo selecionado.

## 6. Modo debug

**Pedido:** ver tudo o que o programa faz por baixo do capô.

**Feito:**
- registro estruturado (logging) por categoria: Bluetooth, SQL (cada comando) e programa;
- arquivo de log rotativo;
- janela de debug ao vivo, com filtros, pausa, cópia e abertura do arquivo.

## 7. Backup

**Pedido:** backup numa pasta escolhida.

**Feito:**
- backup com a API do SQLite, seguro com o programa aberto;
- verificação da cópia;
- backup automático ao fechar, com rotação.

## 8. Organização em módulos

**Pedido:** organizar o projeto por módulos para facilitar a manutenção.

**Feito:** os arquivos soltos (`app.py`, `banco.py`, `leitor.py`, `registro.py`) viraram o pacote `inventario/`, com camadas separadas (detalhes em [Arquitetura](ARQUITETURA.md)):
- `bastao/`: protocolo e conexão;
- `armazenamento/`: esquema, banco, integridade, planilhas;
- `estoque.py`: regras;
- `interface/`: com `abas/` e `dialogos/`.

Também:
- os dados do usuário foram para a pasta `dados/`, fora do código;
- os testes automatizados ficaram em `testes/`.

## 9. Verificação de integridade

**Pedido:** verificar ao fim de cada sessão se o banco foi corrompido. A sugestão do usuário era usar uma função hash.

**Feito:** um hash sozinho não distingue mudança legítima de corrupção. Por isso a verificação ficou em três camadas: `PRAGMA integrity_check`, consistência dos dados e selo SHA-256 do arquivo. A explicação completa está em [Integridade, backup e recuperação](INTEGRIDADE_E_RECUPERACAO.md).

## 10. Botões que precisavam de dois cliques

**Pedido:** os botões precisavam de dois cliques, o que dava a impressão de que o programa estava travado.

**Diagnóstico:** um problema conhecido do Tk 8.6.12 (o do Python 3.10.8 da python.org) no macOS recente. O primeiro clique só ativa a janela.

**Feito:** de início, uma mitigação que trazia a janela para a frente e dava foco a ela. Essa mitigação depois causou o travamento do item 15. A solução definitiva foi trocar o Tk (item 17).

## 11. Brincos visuais (sem chip)

**Pedido:** separar os brincos com chip dos brincos numerados a laser, sem chip. Os brincos numerados têm várias cores; usar uma lista começando pelas cores primárias.

**Feito:**
- dois tipos de brinco: `eletronico` e `visual`;
- brinco visual identificado por cor e número (`V-AZUL-0077`, exibido como "Azul nº 0077");
- cores: Amarelo, Azul e Vermelho (as primárias), depois Verde, Laranja, Branco, Preto, Rosa e Roxo;
- entrada manual com escolha de tipo e cor;
- filtro por tipo no cadastro e na conferência;
- importação reconhece as colunas de cor e tipo;
- migração automática do banco existente.

## 12. Relatórios

**Pedido:** emitir um relatório ao fim de cada sessão (o que foi feito) e outro ao fechar o programa (situação atual, quantidade de brincos, todos os brincos cadastrados).

**Feito:** relatórios em HTML, que podem ser impressos ou salvos como PDF.
- **Da sessão:** resumo dos resultados, todos os brincos lidos, faltantes e não cadastrados, integridade.
- **Geral:** totais, sessões do uso, quantidades por situação, tipo, lote, local e cor, todos os brincos, selo e último backup.

Também há uma janela 📄 com as opções e a pasta.

## 13. Tela de carregamento

**Pedido:** uma janela de carregamento ao iniciar, com opções de seleção úteis.

**Feito:** a tela inicial, que mostra cada etapa (configuração, selo, banco, integridade, resumo) e oferece:
- modo;
- continuar a sessão aberta;
- conectar ao bastão;
- backup antes de começar;
- modo debug;
- não mostrar mais essa tela.

## 14. Revisão de padrões profissionais

**Pedido:** verificar se o código segue os padrões de software profissional: boas práticas, segurança, integridade.

**Feito:** um revisor independente analisou o código e reproduziu os defeitos antes de relatá-los.

O que já estava no padrão:
- SQL sempre parametrizado;
- camadas separadas;
- threads comunicando só pela fila;
- relatórios com escape de HTML;
- `subprocess` sem `shell=True`;
- logging estruturado.

Achados corrigidos, cada um com teste novo:

| Gravidade | Problema | Correção |
|---|---|---|
| alta | um erro de gravação parava de vez a leitura do bastão, e a tela continuava "Conectado" | `_processar_fila` trata cada evento separado e sempre se reagenda (`finally`) |
| alta | a rotação de backups ordenava por nome e podia apagar backups manuais e até o recém-criado | prefixos separados (manual e automático), formato de nome estrito, ordenação pela data, proteção do recém-criado |
| alta | uma inconsistência lógica bloqueava todos os backups e deixava cópias não verificadas | só um defeito de estrutura bloqueia (e a cópia é apagada); inconsistência vira aviso |
| alta | uma planilha com "Ativo" (maiúsculo) tirava o brinco do estoque | situação normalizada e validada ao gravar |
| média | a leitura fazia duas gravações separadas, e uma queda no meio deixava o estoque sem registro | transações (`Banco.transacao`) |
| média | a interface mandava "restaurar o backup", mas não existia restauração | restauração verificada, com cópia do banco atual antes |
| média | um selo truncado passava como "sem selo" | selo ilegível conta como "diferente"; gravação atômica |
| média | um `config.json` corrompido era ignorado em silêncio | gravação atômica, erro no log e cópia do arquivo ruim |
| média | versões soltas e instalação frágil | `requirements.txt` com versões fixas; o lançador confere o Python e o `bleak` |
| baixa | troca de bastão podia mostrar o status errado, e a janela esperava o Bluetooth | `_trocar` assíncrono, que espera a conexão antiga terminar |
| baixa | o diálogo de edição podia ficar travado após um erro | trava liberada em caso de erro |
| baixa | duas cópias do programa podiam ser abertas | trava de instância única |
| baixa | um texto como `=HYPERLINK(...)` na exportação virava fórmula no Excel | valores começando com `= + - @` vão como texto |

## 15. O programa fechou sozinho

**Pedido:** verificar por que o programa fechou.

**Diagnóstico:** o relatório de travamento do macOS (`~/Library/Logs/DiagnosticReports`) mostrou uma falha de segmentação em `Tk_RaiseObjCmd`, ou seja, no comando `lift()` que traz uma janela para a frente. Ela ocorreu com a janela de cadastro aberta, logo após a leitura de um brinco visual. Era a mitigação do item 10, que no Tk 8.6.12 com macOS recente pode derrubar o processo. Nenhum dado foi perdido.

**Feito:**
- removidos todos os `lift()`/`-topmost`; as janelas só recebem foco;
- `_processar_fila` blindado.

## 16. Recuperação de sessão após travamento

**Pedido:** salvar a sessão inacabada em caso de travamento e oferecer a opção de retomá-la.

**Feito:**
- marcador `sessao_em_andamento.json`, atualizado a cada leitura;
- detecção de fechamento inesperado ao abrir;
- quadro de recuperação na tela inicial, com as opções retomar e finalizar;
- contador de interrupções por sessão, que aparece no relatório;
- `faulthandler` para registrar falhas graves;
- teste com `SIGKILL` real.

## 17. Tk mais novo

**Pedido:** instalar o Tk mais novo para resolver de vez o clique duplo.

**Feito:**
1. `brew install python-tk@3.13` falhou: o Homebrew ainda não reconhece o macOS 27 ("unknown or unsupported macOS version").
2. Foi usado um Python 3.13.5 *standalone* já presente no Mac, com **Tk 8.6.14**, que traz correções de foco e clique no macOS.
3. O ambiente `.venv` foi recriado com ele. O antigo ficou guardado como reserva.

**Problemas encontrados e corrigidos:**
- **Erro de módulo na cópia aberta:** a cópia antiga do programa ainda estava aberta quando o ambiente foi renomeado. Ao tentar reconectar ao bastão, ela não achou o módulo de Bluetooth: `No module named 'bleak.backends.corebluetooth'`. **Solução:** fechar e reabrir com o ambiente novo.
- **Tcl não encontrado:** o Python *standalone* dentro de um ambiente virtual às vezes não acha os arquivos do Tcl (`Can't find a usable init.tcl`). Isso fazia janelas falharem e um teste ficar parado. **Solução:** `inventario/interface/__init__.py` aponta `TCL_LIBRARY`/`TK_LIBRARY` para as pastas do Python base.
- **Teste com o bastão real na versão nova:** conectou em 2 segundos, leu 6 brincos em conferência e finalizou a sessão com verificação, selo e relatório.

## 18. Confirmação do relatório

**Pedido:** ao finalizar, o relatório deve ser confirmado pelo usuário (emitir ou não).

**Feito:**
- Ao finalizar uma sessão e ao fechar o programa, o programa pergunta "Emitir o relatório…?".
- A janela 📄 tem a opção "Perguntar antes de emitir". Desmarcada, o relatório é emitido sem perguntar.
- Testado: com "não", nada é emitido; com "sim", o relatório é gerado.

## 19. Segunda revisão do projeto

**Pedido:** conferir o projeto, procurar problemas e enviar tudo ao GitHub.

**Verificado e sem problemas:**
- os 50 testes passavam;
- desempenho: uma leitura leva cerca de 74 ms com 5.000 brincos cadastrados e a conferência carregada;
- a planilha de cadastro exportada volta inteira ao ser importada.

**Problemas encontrados e corrigidos**, cada um com teste novo (a suíte foi a 57 testes):

| Problema | Correção |
|---|---|
| Fechar a janela do Terminal matava o programa sem fechamento limpo (aconteceu de verdade: a execução das 16:56 terminou assim) | os sinais `SIGHUP`/`SIGTERM` viram um fechamento completo e sem perguntas |
| Dois cliques em fechar podiam rodar o fechamento duas vezes; um erro no meio podia deixar a janela sem fechar | `sair` roda uma vez só e sempre termina |
| **Novo** com o número de um chip já cadastrado gravava por cima e apagava descrição, lote e local | o cadastro novo recusa número que já existe (chip ou visual) |
| Restaurar um arquivo que não era um banco encerrava a sessão aberta antes de recusar | o arquivo é verificado antes de qualquer mudança; depois de restaurar, o que apontava para o banco antigo é limpo |
| Arquivo que não é banco gerava exceção solta na verificação, e a cópia de backup podia sobrar na pasta | vira "problema de estrutura", tratado como os outros |
| Com o banco ilegível, a tela inicial só oferecia "Fechar" | botão **Restaurar um backup…** na própria tela inicial, guardando os arquivos com defeito |
| A verificação de consistência aceitava brinco visual com cor fora da lista | a cor precisa ser uma da lista |
| O som de erro tocava mesmo com "Som" desligado | respeita a opção |
| A documentação dizia número visual de até 10 caracteres; o programa aceita 20 | documentação corrigida |

## 20. Documentação e GitHub

**Pedido:** documentação completa de tudo e publicação no GitHub.

**Feito:** README e esta pasta `docs/`. O repositório traz só o código e a documentação: dados, banco, logs e ambientes virtuais ficam de fora (`.gitignore`).

## 21. Versões e empacotamento para macOS

**Pedido:** empacotar o programa a cada alteração, numerar as versões e fazer o controle de versão.

**O que foi feito:**
- `ferramentas/nova_versao.py` (e `Gerar nova versão.command`): testa, numera, empacota, autotesta o aplicativo, monta o `.dmg`, faz commit, etiqueta e envia.
- Empacotamento com PyInstaller: `empacotamento/inventario.spec`, com ícone próprio e o texto de permissão de Bluetooth. O aplicativo pede o Bluetooth em nome próprio, sem depender do Terminal.
- No aplicativo empacotado os dados ficam em `~/Library/Application Support/Inventário de Brincos/`. Os dados que existiam em `dados/` foram copiados para lá.
- Histórico de versões em `VERSOES.md`.

**Problema encontrado:** o aplicativo chamado `Inventário de Brincos.app` não abria ("Can't find a usable init.tcl"). Testando o mesmo pacote com outros nomes e pastas, a causa era o acento no nome do arquivo: o Tcl/Tk embutido não abre de um caminho com letra acentuada. Com o nome antigo a assinatura também saía inválida. **Correção:** o arquivo chama-se `Inventario de Brincos.app`; o nome com acento continua dentro do programa.

Detalhes em [VERSOES_E_EMPACOTAMENTO.md](VERSOES_E_EMPACOTAMENTO.md).

## 22. Interface reorganizada e seleção no Cadastro

**Pedido:** melhorar a interface, organizar a disposição dos itens e corrigir a seleção na aba Cadastro (não dava para escolher quais brincos excluir).

**Causas do problema de seleção**, vistas numa foto da janela real:
- a tabela só aceitava uma linha selecionada, e **Excluir** apagava só a primeira;
- a cada leitura as tabelas eram apagadas e refeitas, o que desmarcava tudo;
- com a janela no tamanho padrão, o botão **Novo** ficava espremido, sem texto;
- a linha selecionada tinha pouco contraste.

**O que mudou:**
- Cadastro: seleção de vários (Shift, Cmd, Cmd+A, **Selecionar todos**, **Limpar seleção**), contador de selecionados, **Excluir N selecionados** com confirmação, tecla Delete. `Banco.excluir_brincos` apaga todos numa transação.
- `tema.preencher` substitui "limpar e inserir" em todas as abas: mantém seleção, rolagem e ordenação.
- Ordenação por clique no título da coluna, em todas as tabelas.
- Tela: bastão e seus botões à esquerda; Relatórios, Banco de dados e o menu **Opções** (Som, Pedir cadastro, Modo debug) à direita; modo e opção do modo numa linha só; painel um pouco mais baixo, para sobrar espaço para as listas; mesma margem em todas as faixas.
- Botões das abas reagrupados para caber no tamanho mínimo da janela (1040×640), conferido por foto em cada aba.


## 23. Cadastro rápido pelo teclado

**Pedido:** abrir uma janela própria para inserir brincos; depois de digitar o número no teclado numérico, o Enter confirma; as setas escolhem a próxima cor; e já dá para digitar o próximo número. O objetivo é inserir com o mínimo de interação.

**O que foi feito:** `interface/dialogos/cadastro_rapido.py`, aberto pelo botão **➕ Inserir brincos** da aba Cadastro (no lugar do antigo **Novo**).
- Enter (comum ou numérico) grava, esvazia o campo e mantém o foco nele.
- Setas trocam a cor; F2 alterna visual/chip; Cmd+Z desfaz o último; Esc fecha.
- Nenhuma caixa de aviso: número repetido ou inválido aparece numa faixa vermelha e fica selecionado para ser corrigido por cima.
- Lote e local opcionais valem para todos; tipo, cor, lote e local ficam guardados em `config.json`.
- Enquanto a janela está aberta, o pedido automático de cadastro ao ler brinco novo fica suspenso, para não abrir outra janela por cima.

**Como foi conferido:** além dos testes, um ensaio com a janela visível enviou as teclas de verdade (dígitos, dígitos do teclado numérico, Enter, Enter numérico, as quatro setas, Cmd+Z, F2, Esc) e a janela foi fotografada nos estados "gravou" e "recusou".

**Limite conhecido:** nos testes automáticos a janela fica escondida e não recebe teclas; eles conferem que as teclas estão ligadas e chamam as mesmas funções.

## 24. A janela de digitação na tela principal

**Retorno do usuário:** na versão 1.3.0 "na inserção de brincos não abre uma janela nova".

**Causa:** entendi errado onde a inserção acontece. O registro do aplicativo mostrou que o brinco foi digitado no campo **Digitar brinco** da tela principal (modo Entrada), e a janela nova só abria pelo botão da aba Cadastro.

**Correção (1.3.1):**
- o campo **Digitar brinco** da tela principal deu lugar ao botão **⌨️ Digitar brincos (F3)**, que abre a janela de digitação;
- aberta por ali, a janela trabalha no modo da sessão: cada Enter passa por `App.registrar_digitado`, o mesmo caminho de uma leitura do bastão (Entrada adiciona, Saída remove, Conferência confere), e mostra o mesmo resultado do painel;
- a trava que ignora repetições do bastão não vale para o que é digitado: repetir um número mostra "Já lido nesta sessão";
- lote e local continuam vindo das opções do modo Entrada; não há "desfazer" para leitura de sessão;
- pela aba Cadastro a janela continua só cadastrando.

**Como foi conferido:** ensaio com a tela principal visível: F3 abriu a janela, dígitos do teclado numérico + Enter numérico registraram, a seta trocou a cor, o número repetido recebeu resposta, Esc fechou. As duas janelas foram fotografadas.

## 25. Hash de cada instalador e publicação no GitHub

**Pedido:** um sistema de hash para cada `.dmg` gerado, com o `.dmg` e a assinatura de cada versão no GitHub.

**O que foi feito:**
- `ferramentas/assinaturas.py`: calcula o SHA-256 do instalador, grava `<instalador>.dmg.sha256`, mantém `SHA256SUMS.txt` (no git) e publica a versão na aba Releases do GitHub com os dois arquivos anexados e o hash no texto. Tem também o comando `conferir`.
- `ferramentas/nova_versao.py` faz isso sozinho a cada versão (passos 5 e 7).
- As versões 1.1.0 a 1.3.1, que já existiam, foram publicadas com os instaladores originais.

**Decisão:** os `.dmg` vão como anexos das Releases, não dentro do histórico do git. Cada um tem 14 MB e o histórico cresceria a cada versão, sem volta.

**Limite:** é um hash de integridade, não a assinatura de desenvolvedor da Apple. Detalhes em [VERSOES_E_EMPACOTAMENTO.md](VERSOES_E_EMPACOTAMENTO.md).

## 26. Tudo na janela de digitação: leituras do bastão e apagar

**Pedido:** uma opção de apagar um brinco inserido, e levar a inserção dos brincos eletrônicos para a janela "Digitar brincos", tirando da tela principal. Perguntei como devia ficar a leitura do bastão, e a escolha foi: só na janela.

**O que mudou (1.5.0):**
- as leituras do bastão aparecem na janela, na mesma lista dos digitados; a janela abre sozinha na primeira leitura (`App.leitura_do_bastao`);
- o painel grande da última leitura saiu da tela principal; ficou uma faixa de resumo de uma linha (última leitura ou aviso, contador da sessão, total em estoque), e as listas ganharam o espaço;
- **Apagar último** (Cmd+Z) e **Apagar selecionado** (clicar na linha; Delete): a leitura sai da sessão e o brinco volta ao estado de antes (`Banco.desfazer_leituras`, numa transação). Leituras repetidas do mesmo brinco, feitas depois na mesma janela, saem junto;
- a opção "Pedir cadastro ao ler brinco novo" saiu do menu Opções: com as leituras indo para a janela, ela não teria mais efeito. A ficha continua disponível por F2 e pela aba Cadastro.

**Como foi conferido:** ensaio com a tela visível: uma leitura posta na fila do bastão abriu a janela; três brincos digitados no teclado numérico; outra leitura do bastão; Cmd+Z; clique numa linha e Delete; digitação com a lista em foco. Fotos da janela e da tela principal.

**Limite:** o bastão de verdade não foi usado nesse ensaio; a leitura entrou pela mesma fila que ele usa.

## 27. Botão para retomar a última sessão

**Retorno do usuário:** faltou um botão para voltar à última sessão que não foi encerrada corretamente.

**O que o registro mostrou:** a tela inicial ofereceu a retomada e a sessão 10 foi retomada; 38 segundos depois ela foi finalizada. Depois disso, o único caminho de volta era a aba Sessões anteriores, pouco visível.

**O que foi feito (1.5.1):** botão **↩ Retomar última sessão** na linha da sessão, na tela principal. Reabre a sessão mais recente com o modo dela (`App.retomar_ultima_sessao`). Mostra o número da sessão e fica desligado com uma sessão aberta. A mensagem "Sessão finalizada" foi encurtada para caber na faixa de resumo.

## 28. Cmd+Q não fechava o programa direito

**Como apareceu:** duas vezes seguidas o registro do aplicativo instalado terminou sem a linha "Programa fechado normalmente", sem relatório de travamento do macOS. Na abertura seguinte, o programa avisava que a execução anterior tinha sido interrompida.

**Causa:** no macOS, Cmd+Q e "Encerrar" do Dock chamam o comando `::tk::mac::Quit` do Tk, e não o botão de fechar da janela. O programa só tratava o botão de fechar. Com isso, sair por Cmd+Q pulava o selo do banco, o backup automático, o relatório e a marca de fechamento normal. As leituras não se perdiam, porque são gravadas uma a uma.

**Correção (1.5.2):** `::tk::mac::Quit` passa a chamar `App.sair`, o mesmo caminho do botão de fechar.

**Como foi conferido:** um processo de verdade, com pasta de dados temporária, recebeu o comando de sair. Antes da correção: nenhum fechamento normal no registro e marcador `fechado_normalmente: false`. Depois: "Programa fechado normalmente", banco selado e marcador `true`.

## 29. Inserção de brincos em lote

**Pedido:** adicionar brincos em lote, informando número inicial, número final e cor.

**O que foi feito (1.6.0):**
- `identificacao.faixa_de_numeros`: gera a faixa, mantém os zeros à esquerda do número inicial e recusa faixa sem sentido (limite de 5.000 por lote);
- janelinha **Inserir em lote** (F4 na janela "Digitar brincos"), com prévia do que será inserido enquanto se digita;
- `App.registrar_lote`: todas as leituras do lote numa transação só, com a tela atualizada uma vez no fim. Mil brincos levam cerca de 0,2 s;
- cada brinco do lote entra na lista da janela e pode ser apagado; pela aba Cadastro, o lote só cadastra e pula os existentes.

## 30. Números com letra, também no lote

**Pedido:** alguns brincos têm numeração que começa com uma letra; aceitar letras na digitação e no lote (há um lote de R08 a R50).

**O que já valia:** o número de um brinco visual sempre aceitou letras e algarismos (até 20). O que não aceitava letras era a faixa do lote.

**O que mudou (1.6.1):**
- `identificacao.faixa_de_numeros` separa as letras da frente da parte numérica do fim: as letras são mantidas e só o número varia. As letras do inicial e do final têm de ser as mesmas; no final, podem ser omitidas;
- os campos de número mostram em maiúsculas o que é digitado, como fica gravado;
- a legenda do campo avisa que o número pode ter letras.

## 31. Segundo módulo: Rebanho (versão 2.0.0)

**Pedido:** o programa passa a ter módulos. Além do estoque de brincos, um módulo de controle do gado: cada brinco recebe saída para o rebanho e representa um animal, que pode ter brinco de chip, brinco numerado e marca de fogo. Uma barra de módulos no alto, como em programa de contabilidade. Uma tela para usar no campo. Depois: é muito importante manter o histórico do animal, em qual fazenda está e por quais passou; e a melhor forma de lançar manejos. Por fim: conectar a uma balança.

**Planejamento combinado (4 fases):** 1) barra de módulos, fazendas, tela de campo, saída automática do brinco, linha do tempo e transferência; 2) manejos em lote e balança; 3) baixa de animais, troca de brinco e relatórios; 4) reprodução.

**Decisões de desenho:**
- identificar o animal e dar saída no brinco são a mesma ação, numa transação;
- o histórico nunca é sobrescrito: tudo vira evento com data; mudar de fazenda é uma transferência, e a correção de um dado fica anotada;
- brinco aplicado ganha a situação `aplicado`, que só o módulo Rebanho põe e tira; Entrada, Saída, exclusão, ficha do brinco e planilha importada não mexem nesse vínculo;
- tudo no mesmo banco, com uma cópia de segurança antes de criar as tabelas novas;
- as leituras do bastão vão para o módulo que está na tela.

**O que entrou na 2.0.0 (fase 1):** `inventario/rebanho.py` (regras), `inventario/interface/rebanho/` (abas Identificar animais, Transferir, Animais, Fazendas e a ficha), a barra de módulos em `janela_principal.py`, quatro tabelas, sete checagens novas de integridade, o rebanho no relatório geral e 21 testes.

**Problemas no caminho:** um teste antigo estragava bytes num ponto do arquivo que, com o banco maior, passou a cair em área livre; passou a estragar páginas inteiras. Na primeira foto da janela, campos e colunas ficavam cortados no tamanho mínimo; foram reorganizados e estreitados.

**Não entrou ainda:** manejos, balança, baixa de animal e troca de brinco.

## 32. Contagem do rebanho para o balanço (versão 2.1.0)

**Pedido:** um modo de contagem de gado para o balanço de fim de ano: escolher a fazenda, o lote, mais algumas informações e observações do lote, e depois só ir passando o bastão.

**O que entrou:** a aba **Contagem** no módulo Rebanho, com as regras em `inventario/contagem.py`. Escolhe-se a fazenda, o lote (ou a fazenda inteira), o nome, o responsável e as observações. Cada leitura responde contado, de outro lote, de outra fazenda, chip sem animal ou já contado. Um placar mostra contados, esperados, faltando e de fora, e três listas mudam ao vivo.

**Decisões:**
- cada leitura é gravada na hora; uma contagem em andamento continua depois de o programa fechar;
- ao finalizar, os faltantes e os totais são gravados, para a contagem antiga não mudar com o rebanho;
- cada animal lido ganha um evento "Contagem" na linha do tempo (foi visto naquele dia, naquela fazenda);
- os animais de fora podem ser trazidos para a fazenda e o lote da contagem com um botão, com confirmação;
- relatório próprio da contagem e uma janela de contagens anteriores.

**Medido:** com um rebanho de 3.000 animais e um lote de 2.000, gravar uma leitura leva menos de 1 ms e recalcular a tela, 44 ms.

## 33. Interface refeita (para a versão 3.0.0)

**Pedido:** refazer toda a interface. A aparência antiga não era o principal: o problema era não ser prática, com muita informação desnecessária. Só as telas; o que o programa faz por trás e os dados ficam como estão.

**O que não mudou:** as regras (`estoque.py`, `rebanho.py`, `contagem.py`), o banco (`armazenamento/`), a comunicação com o bastão e os relatórios. O banco e a configuração da 2.1.0 abrem sem conversão.

**A ideia:** cada tarefa é uma linha numa barra lateral, e tudo o que ela precisa está numa tela só. Saíram a barra de módulos, as abas, a escolha de modo e as linhas de botões. O que não é do dia a dia foi para "Mais opções…". Um botão só aparece quando serve.

**O que mudou no uso:**
- Entrada, Saída e Conferência digitam brinco sem chip na própria tela. A janela "Digitar brincos" deixou de existir, e a leitura do bastão não abre mais janela;
- 15 dígitos digitados são reconhecidos como chip, sem alternar com F2;
- olhar outro modo não encerra a sessão; ela é finalizada na primeira leitura do outro modo;
- em Brincos e em Sessões anteriores, o bastão só consulta. Antes, a leitura feita ali mudava o estoque;
- finalizar não pergunta do relatório: há o botão **Ver relatório**. A conferência termina na página Resultado, com um botão para resolver os lidos fora do estoque;
- "Continuar a anterior" vale para o modo que está na tela, e dois cliques numa sessão antiga só a mostram;
- em Identificar, os dados que se repetem ficam recolhidos numa linha;
- a contagem não perde animal lido com uma ficha aberta;
- o programa abre direto na última tela, e só pergunta algo se caiu no meio de uma sessão ou se o banco tem problema.

**O que deixou de existir:** o cadastro rápido, que cadastrava brincos sem sessão (agora os brincos entram pela tela Entrada), e a opção de fazer backup *antes* de começar (o backup manual e o automático ao fechar continuam).

**Segunda rodada: menos coisa na tela.** Depois de usar, o Athos achou a interface ainda poluída. Regra adotada: à vista, só o que a tarefa pede naquele momento.
- cada tela tem no máximo um botão principal; o resto foi para o botão **•••**;
- saíram as frases de explicação, as molduras das tabelas e os rótulos repetidos; o fundo ficou branco e a barra lateral, clara;
- na lista de leituras, só o que saiu do normal leva texto; coluna sem valor e lista vazia não aparecem;
- lote e local da Entrada e as outras cores de brinco ficam recolhidos; o que está valendo continua escrito;
- o resultado da conferência é o próprio título ("Faltam 31 de 65");
- em Identificar, na primeira vez só se pede a fazenda.

**Itens da auditoria da 2.1.0 atendidos no caminho:** E-01 (a parte da interface), E-02, E-03 (sessões e relatório), E-04 a E-11 e R-01 (contagem). Da B-03, só a parte do redesenho: a cada leitura se redesenha apenas a página que está na tela.

**Como foi conferido:** 118 testes (2 só rodam no macOS); um banco e uma configuração criados pela 2.1.0 e abertos pela interface nova; processo morto com `kill -9` e sessão retomada; todas as telas fotografadas em 1180×760 e no tamanho mínimo.

As duas rodadas foram instaladas no Mac, para o Athos experimentar, e não viraram versão: a seção 34 trocou as telas.

## 34. Painel gigante: telas novas em outra tecnologia (para a versão 3.0.0)

**Pedido:** depois de usar a segunda rodada no Mac, o Athos ainda achou a interface feia e nada moderna, e pediu para rever tudo.

**O diagnóstico:** o limite era a tecnologia. O Tkinter não desenha bem cantos arredondados, ícones, sombras nem letras muito grandes. Mais um ajuste em cima dele não resolveria.

**A escolha:** foram desenhadas três direções bem diferentes para a mesma tela. O Athos escolheu o **Painel gigante**: a tela inteira muda de cor a cada leitura, e o número dá para ler de longe, no curral.

**O que entrou:** a camada de telas foi escrita de novo em HTML, numa janela própria do Mac (biblioteca `pywebview`). Não usa navegador, internet nem servidor, e o aplicativo continua um só.

**O que não mudou:** as regras, o banco, a comunicação com o bastão, os relatórios e onde os dados ficam.

**O que mudou no uso, além da aparência:**
- o menu foi para o alto; Backup, Relatórios e o resto ficam no botão **•••**;
- um clique abre, e a caixa à esquerda marca. Não há mais duplo clique;
- começar a digitar já escreve no campo da tela, sem clicar nele;
- as fichas e janelinhas abrem dentro da própria tela;
- fechar o programa não faz pergunta. A exceção é o backup automático que falhou;
- **Emitir relatórios sozinho** substitui a opção "Só emitir quando eu pedir".

**Decisões:**
- uma thread só cuida do banco e do estado; a página pede ações pelo nome e recebe a descrição da tela. Assim os testes exercitam as telas sem abrir janela;
- a fonte (Archivo, licença livre OFL) vai dentro do programa.

**Problema encontrado:** no primeiro teste com a janela de verdade, o pedido do sistema para encerrar (`SIGTERM`) era ignorado. A espera pelos sinais passou a ser feita por uma thread própria (`signal.sigwait`), que não depende da biblioteca da janela.

**Como foi conferido:** 126 testes; todas as telas fotografadas em dois tamanhos com dados de exemplo; o programa aberto de verdade numa janela WebKit, em Linux, e encerrado pelo sistema.

**Falta conferir:** no Mac, a aparência, o aplicativo empacotado e o bastão real, antes de gerar a versão:

```bash
.venv/bin/python ferramentas/nova_versao.py grande "Interface nova: a tela inteira muda de cor a cada leitura e o número aparece gigante"
```

## 35. Código verificador e leitura por cabo USB (22/12/2026)

**Pedido:** conferir o código do fim de cada leitura, recusando número corrompido, e aceitar o bastão pelo cabo USB, além do Bluetooth.

**O que foi descoberto antes:** o bastão foi ligado por USB e escutado sem receber nenhum comando. Ele manda as mesmas linhas do Bluetooth por uma porta serial, a 115200. Comparando três brincos, o código foi identificado como um CRC-16 (detalhes em [PROTOCOLO_DO_BASTAO.md](PROTOCOLO_DO_BASTAO.md)).

**O que mudou:**
- `protocolo.py` confere o código. Antes, um dígito trocado passava, porque só se contavam os 15 dígitos. Agora a leitura é recusada, com aviso em qualquer tela, e nada é gravado;
- `conexao_usb.py` lê pelo cabo, sem biblioteca nova e sem enviar nada ao bastão;
- `leitor.py` junta os dois caminhos: a mesma leitura que chega pelos dois vale uma vez só.

**Decisão:** linhas de outros bastões, que não mandam código, continuam aceitas sem conferência.

**Como foi conferido:** 146 testes (1 pulado aqui, por só valer onde há instaladores), em Linux, com uma porta serial simulada que manda os mesmos bytes do bastão real.

**Falta conferir:** no Mac, com o bastão real no cabo e por Bluetooth, antes de gerar a versão.

## 36. Importar as leituras do celular (22/12/2026)

**Pedido:** passar para este programa tudo o que o aplicativo Android guarda: chips, informações extras e leituras.

**O que mudou:** `armazenamento/celular.py` importa o arquivo gerado pelo aplicativo. O caminho na tela é o mesmo de antes, **Importar de uma planilha…**: `planilhas.py` reconhece o arquivo pelas colunas. Nenhuma tela nem tabela mudou.

**Decisões:**
- arquivo, e não conexão direta: funciona sem internet, vai por Bluetooth ou WhatsApp e serve de cópia;
- campo vazio no celular não apaga o cadastro. Na importação de planilha comum, que não mudou, apaga;
- a leitura é reconhecida por chip, data e linha original, para o celular poder mandar tudo sempre;
- o código de verificação é conferido de novo aqui.

**Como foi conferido:** 155 testes (1 pulado), em Linux, e um arquivo gerado pelo próprio aplicativo, em simulação, importado duas vezes.

**Falta conferir:** no Mac, com um arquivo vindo de um celular de verdade.

## 37. Contagem no celular: ida e volta do rebanho (22/12/2026)

**Pedido:** levar para o aplicativo Android funções deste programa, como a contagem, para ele ser a extensão de campo.

**O que mudou:** no **•••**, dois itens novos: **Levar o rebanho para o celular…** e **Trazer do celular…**. `celular.py` gera o arquivo de ida e importa leituras e contagens do arquivo de volta. Nenhuma tabela mudou, e as regras da contagem deste programa são as mesmas.

**Decisões:**
- o resultado da contagem é o do dia em que foi feita, e não é recalculado aqui;
- o animal é achado pelo brinco ou pela marca de fogo, porque o número interno muda de um computador para outro;
- contagem de fazenda que não existe aqui recusa o arquivo inteiro, para não importar pela metade;
- o arquivo passou de CSV a JSON, para caber mais de uma tabela. O CSV anterior continua aceito.

**Como foi conferido:** 163 testes (1 pulado), em Linux, e a ida e volta com o aplicativo em simulação: rebanho gerado aqui, contagem feita lá e importada duas vezes.

**Falta conferir:** no Mac, com um celular de verdade.

## 38. Verificação em toda troca com o celular (22/12/2026)

**Pedido:** conferir os dados em toda troca, com dígito verificador ou hash, e manter os dois programas atualizados juntos.

**O que mudou:** os arquivos trocados com o celular passaram à versão 2, com um SHA-256 do conteúdo. O arquivo que não confere é recusado inteiro. A planilha do aplicativo deixou de ser aceita aqui.

**Decisões:**
- SHA-256, e não um dígito verificador: confere o arquivo inteiro, e não número por número, e já vem pronto nos dois sistemas;
- o código do bastão (CRC-16) continua em cada leitura, porque protege outro trecho: do bastão ao celular;
- arquivo sem verificação é recusado, mesmo sendo de uma versão que já existiu.

**Como foi conferido:** 166 testes (1 pulado), em Linux. Um deles troca cada byte de um arquivo, um por vez, e confere que todos são recusados.

## 39. Tela Celular (22/12/2026)

**Pedido:** opções de integração agradáveis de usar, com foco em UI e UX, e os dois programas parecidos.

**O que mudou:** os dois itens do **•••** viraram uma tela, aberta pelo ícone do celular no alto. Ela segue o "Painel gigante": dois botões grandes, um para cada direção, e a cor da tela inteira é a resposta. Fica em `interface/paginas/celular.py` e em `TELAS.celular`. O formato do arquivo não mudou.

**Decisões:**
- ícone, e não mais uma palavra no menu, que já tem oito;
- a recusa fica na tela até a próxima ação, em vez de um aviso que some;
- depois de trazer, há atalhos para ver as leituras e as contagens que chegaram.

**Como foi conferido:** 168 testes (1 pulado), em Linux, e a tela em Chromium, nos tamanhos 1280×800 e 1000×660, com arquivo bom e arquivo corrompido.

**Falta conferir:** no Mac, com um celular de verdade.

## 40. O celular faz as mesmas tarefas, e este banco decide (22/12/2026)

**Pedido:** o aplicativo como um espelho deste programa (Entrada, Saída, Conferência e ver os brincos), com a contagem podendo começar no celular, e o computador sempre como o principal, com todas as verificações.

**O que mudou:** os arquivos trocados passaram à versão 3. A ida leva também os brincos e a lista do que já chegou. A volta traz sessões de Entrada, Saída e Conferência, e contagens que podem criar fazenda e animais. As regras do estoque saíram de `registrar_leitura` para `estoque.mudar_estoque`, sem mudar, para a leitura daqui e a do celular passarem pelo mesmo lugar. Nenhuma tabela mudou.

**Decisões:**
- o celular manda o que foi lido, e não o estado final: quem calcula a situação do brinco é este programa;
- se o brinco mudou aqui depois da leitura no campo, vale o que está aqui, e a tela conta essas leituras em amarelo;
- a mudança feita no campo fica com a data do campo, e uma data no futuro vira a da importação;
- sessão enviada não pode ser continuada no celular. Por isso o modo e o início bastam para reconhecê-la;
- como o arquivo agora dá baixa em brincos, o banco é copiado antes de cada importação;
- um animal novo que não pode ser cadastrado fica de fora sozinho, sem derrubar o arquivo.

**Como foi conferido:** 179 testes (1 pulado), em Linux, e o ciclo completo com o aplicativo em simulação: celular vazio, importação duas vezes, volta do estoque e um segundo envio.

**Falta conferir:** no Mac, com um celular de verdade.

## 41. Sincronizar com o celular por Bluetooth (22/12/2026)

**Pedido:** uma opção de trocar os dados por Bluetooth, mais prática que o arquivo, sempre com verificação.

**O que mudou:** botão **Sincronizar** na tela Celular. Um toque traz o que foi feito no campo e leva o rebanho atualizado. A troca por arquivo continua.

**Decisões:**
- Bluetooth LE, com o celular no papel de servidor: usa o `bleak`, que o programa já tem, e convive com o bastão;
- o mesmo arquivo da troca manual, para haver uma regra só de verificação e de importação;
- trazer primeiro e levar depois: o celular recebe o rebanho já com o que mandou;
- cada lado só confirma depois de gravar.

**Como foi conferido:** 190 testes (1 pulado), em Linux, com um celular simulado, e a tela em Chromium, nos tamanhos 1280×800 e 1000×660.

**Falta conferir:** com um celular de verdade, e com o bastão conectado ao mesmo tempo.

## 42. Hora do bastão, bateria e temperatura (22/12/2026)

**Pedido:** acertar a hora do bastão sozinho e mostrar a bateria e a temperatura, neste programa e no aplicativo Android.

**O que foi descoberto antes:** os comandos foram lidos no aplicativo CT Data Helper e confirmados em uma gravação do Bluetooth entre ele e o bastão real (detalhes em [DATA_E_HORA_DO_BASTAO.md](DATA_E_HORA_DO_BASTAO.md)).

**O que mudou:**
- ao conectar por Bluetooth, o programa pergunta a versão, acerta a hora do bastão pela do computador e lê a bateria, que é atualizada a cada 5 minutos e aparece no alto;
- a temperatura que vier na leitura aparece na tela e fica guardada na tabela nova `temperaturas`. A ficha do animal mostra a última.

**Decisões:**
- só o `RFID_UART` recebe pedidos, porque foi o único conferido. Pelo cabo, o programa continua sem enviar nada;
- sem resposta a um pedido, o programa não pede mais nada naquela conexão e continua recebendo as leituras;
- os comandos que apagam a memória e que mudam a configuração do bastão não existem no programa (o de apagar entrou depois, na seção 43);
- nenhuma tabela que já existia mudou.

**Como foi conferido:** 182 testes (1 pulado), em Linux, com um bastão simulado que responde como na gravação.

**No Mac, com o bastão real (22/12/2026, 16h28):** instalada no MacBook Air no lugar da anterior, com backup e os dados iguais. O bastão respondeu ao pedido de versão, aceitou a hora e informou a bateria (100%).

**Falta conferir:** a hora no visor do bastão; uma leitura nesta versão; e se a temperatura é medida de verdade, comparando com um termômetro.

## 43. Apagar as leituras guardadas no bastão (22/12/2026)

**Pedido:** ter também a opção de apagar as leituras do bastão, que tinha ficado de fora por segurança, com um aviso de confirmação ao clicar em apagar.

**O que mudou:** o **•••** ganhou **Apagar as leituras do bastão…**, disponível com o bastão conectado por Bluetooth. O programa conta as leituras guardadas, mostra o número no aviso, apaga só depois da confirmação e conta de novo para dizer se a memória ficou vazia.

**Decisões:**
- o comando só sai pelo botão do aviso. O foco começa em **Cancelar**;
- a contagem é repetida logo antes de apagar. Se o número mudou, nada é apagado e o programa pergunta de novo;
- sem contagem, não apaga. Sem confirmação do bastão, não repete o comando e pede para olhar a tela dele;
- só apaga a memória do bastão: nada muda no banco do programa;
- o aplicativo Android segue os mesmos passos e textos.

**Como foi conferido:** 194 testes (1 pulado), em Linux, com o bastão simulado, e o aviso em Chromium.

**Falta conferir:** no bastão real. A resposta dele a este comando nunca foi gravada, e o teste espera as leituras guardadas serem copiadas.

**Instalação (22/12/2026, 18h31):** a versão `ca27475`, com esta opção e a sincronização por Bluetooth, substituiu a anterior no MacBook Air. Dados iguais, bastão conectado, hora aceita e bateria lida (88%). A opção de apagar não foi usada.

## 44. Perfil do animal e manejos (22/12/2026)

**Pedido:** o número do brinco e o de fogo apontarem para um animal só, com um perfil: categoria (vaca, bezerro, touro, tourinho), idade, sexo e tudo o que foi feito de manejo (IATF com D0, D8 e D10, remédios, cura). No final, levar tudo para o sistema web.

**O que mudou:** tela **Manejo**, com as regras em `manejo.py`; idade calculada pelo nascimento (`idade.py`); categoria e sexo conferidos um com o outro; marca de fogo única no rebanho; completar perfis, um a um ou vários; pacote de planilhas em `exportacao.py`. Três tabelas novas; nenhuma existente mudou. Detalhes em [MANEJO.md](MANEJO.md).

**Decisões:**
- chip sem animal cria o perfil na hora: no curral, parar para cadastrar faria perder o manejo;
- a idade é guardada como nascimento, porque a idade muda e o nascimento não;
- os dias da IATF são escolhidos em cada protocolo, porque variam (0, 8, 10; 0, 7, 9);
- "curado" foi entendido como o tratamento e a data dele (umbigo, bicheira), e não como alta de uma doença;
- planilhas simples e conferidas, porque o sistema de destino ainda não é conhecido.

**Problema encontrado:** a verificação dava erro num backup sem as tabelas mais novas, então os backups feitos antes desta mudança não poderiam ser restaurados. Agora a tabela que falta é ignorada na conferência e criada na restauração.

**Como foi conferido:** 185 testes (1 pulado), em Linux, e as telas clicadas em Chromium, em 1180×752 e 1000×632, do D0 à exportação.

**Falta conferir:** no Mac, com o bastão de verdade.

## 45. Receber manejos e perfis do celular (22/12/2026)

**Pedido:** os dois programas registrarem os manejos, e o computador continuar como o principal.

**O que mudou:** os arquivos trocados passaram à versão 4. A ida leva as IATFs em andamento, o histórico de cada animal e o que já foi digitado; a volta traz manejos e perfis. As regras ficam em `celular_manejo.py`. Nenhuma tabela mudou.

**Decisões:**
- cada manejo tem uma chave própria, em vez de ser reconhecido por nome e hora;
- o arquivo de volta da versão 3 continua aceito, porque a 4 só acrescentou campos;
- quem já passou na etapa da IATF não passa de novo, venha de onde vier;
- o sistema de destino é o Fertili 360, confirmado pelo Athos. A planilha no formato dele espera um exemplo exportado de lá.

**Como foi conferido:** 203 testes (1 pulado), em Linux.

**Falta conferir:** com o aplicativo, que ainda não tem a tela de manejo.

## 46. Análise do Fertili 360 e os primeiros campos da ponte (22/12/2026)

**Pedido:** ver o que o Fertili 360 pede, para o programa servir de controle: captar os dados, confrontar com o Fertili e preparar os lançamentos.

**O que se viu:** a importação de lá é uma grade para colar blocos de planilha, com uma tela por tipo de manejo. A exportação sai em CSV e Excel. As colunas estão em [MANEJO.md](MANEJO.md), seção 5. Nada foi alterado no Fertili.

**O que mudou:** o perfil ganhou o **Número no Fertili**, e a última etapa da IATF ganhou **sêmen** e **inseminador**, na tela, no pacote de planilhas e na troca com o celular.

**Decisões:**
- o número do Fertili fica separado da marca de fogo, porque os dois podem ser diferentes;
- os dois sistemas serão ligados pelo chip, que não se repete;
- as planilhas no formato de lá esperam um teste de colagem com um animal.

**Como foi conferido:** 218 testes (1 pulado), em Linux, e as telas novas em Chromium, em 1180×752 e 1000×632.

**Falta:** pesagem, diagnóstico de gestação, as planilhas no formato do Fertili e o confronto.

## 47. Confronto e lançamentos do Fertili, pesagem e diagnóstico

**Pedido:** que o programa seja o controle: confrontar com o Fertili e preparar os lançamentos. O teste de colagem com um animal foi cancelado pelo usuário; nada foi gravado no Fertili.

**O que mudou**
- **Comparar com o Fertili** (`inventario/fertili.py`): lê a lista de Bovinos exportada em CSV e mostra o que não bate. Liga pelo chip e só usa o número quando ele não se repete.
- **Lançar no Fertili:** cada manejo vira um bloco com as colunas da tela de importação de lá, pronto para copiar. O que já foi lançado fica marcado.
- **Pesagem** e **Diagnóstico** de gestação: a tela pede o valor depois de cada leitura e só grava com ele.
- Colunas novas em `manejo_animais`: `valor` e `fertili_em`.

**Como foi conferido:** 233 testes (1 pulado), em Linux, e as telas em Chromium, em 1000×632, com dados inventados. **Não conferido:** a colagem no Fertili, um arquivo exportado de verdade, a cópia no Mac e o bastão.

**No celular:** o app Bastão 0.10 passa a lançar manejos e a editar perfis, pelo formato 4. O arquivo de ida ganhou `atualizado_em` em cada animal, para o celular saber qual edição é mais nova. Ida e volta conferidas entre o código dos dois programas, em simulação: 4 manejos e 2 perfis chegaram uma vez só, mesmo importando de novo.

## 48. Revisão geral do programa (22/12/2026)

**Pedido:** passar um pente fino no programa do computador e no do celular: inconsistências, defeitos, estouro de memória, segurança, arquitetura e vícios de programação, com as correções.

**Como foi feito:** o código foi lido por inteiro. Os defeitos principais viraram testes que falhavam, e só depois foram corrigidos.

**O que mudou:** a lista completa, com o que ficou como está e por quê, está em [REVISAO_GERAL.md](REVISAO_GERAL.md). O mais importante:
- restaurar backup não trava mais ao escolher o próprio banco, funciona com o banco atual danificado e recusa arquivo que não é do programa;
- a contagem fecha: um chip identificado no meio dela passa a contar para o animal;
- planilha com célula vazia não apaga o cadastro, e acentos do Excel em português entram certos;
- corrigir a ficha de um brinco no computador não anula mais o que foi feito com ele no campo.

**Decisões:**
- as tabelas ganharam uma coluna (`brincos.situacao_em`) e um índice. O banco é atualizado sozinho ao abrir;
- o formato da troca com o celular não mudou.

**Depois, com o manejo:** esta versão junta também o perfil do animal, os manejos e o Fertili (seções 44 a 47), revisados do mesmo jeito.

**Como foi conferido:** 298 testes (1 pulado), em Linux, e a ida e volta com o código do aplicativo 0.10.1, em simulação: estoque, contagem, manejo e perfil, por arquivo e por Bluetooth.

**Falta conferir:** no Mac, com o bastão real.

## 49. Escolher o que manter quando celular e computador divergem (22/12/2026)

**Pedido:** uma tela que pergunte, em detalhe, qual das alterações manter. Antes, o programa decidia sozinho: na situação do brinco valia o computador, e nas informações, o mais recente.

**O que mudou**
- **Tela Diferenças:** uma pergunta por vez, com o valor e a data de cada lado, e o botão **Escolher depois**.
- `inventario/armazenamento/divergencias.py` guarda as diferenças e grava a escolha. Tabelas novas: `divergencias` e `edicoes_recebidas`. O esquema passou à versão 2.
- Cada edição do celular traz uma chave e o valor que ele tinha recebido daqui. A versão do arquivo continua a 4, que ainda não estava instalada em nenhum aparelho.

**Decisões:**
- só há pergunta quando os dois lados mudaram; o que só mudou no celular entra direto;
- a sincronização não espera a escolha, porque o celular desiste depois de 1 minuto;
- até a escolha, vale o computador, que é o principal;
- categoria e sexo são uma pergunta só, porque um depende do outro.

**Problemas encontrados:** um arquivo que chega sem o de ida ter voltado ao celular faria uma pergunta falsa; por isso, o que o próprio celular mandou antes não conta como mudança daqui. E um animal apagado podia deixar a pergunta dele para o próximo, que recebe o mesmo número.

**Revisão antes de instalar:** três defeitos corrigidos, com um teste para cada um. Uma edição recusada pelas regras se perdia, e agora vira pergunta; uma edição repetida travava a troca se o chip tivesse mudado de animal; e corrigir só a maiúscula não tinha efeito.

**Como foi conferido:** a suíte inteira (324 testes, 1 pulado), em Linux, com o Bluetooth simulado; as telas em Chromium, em 1280×800 e 1000×660; e a ida e volta com o código do aplicativo 0.11, em simulação: edição só no celular, nos dois lados, repetida e com a confirmação perdida, escolhendo o celular e o computador.

**Instalado no Mac em 22/12/2026, às 20:27** (commit `cc2d2c9`), no lugar da versão anterior, com backup do programa e dos dados antes. No Mac, 323 testes passaram e 1 foi pulado. O banco passou ao esquema 2, com a integridade conferida e as mesmas contagens de antes. O bastão real conectou, aceitou a hora e informou a bateria. O número mostrado pelo programa continua 2.1.0.

**Falta conferir:** no Mac, as telas novas e a sincronização com o celular de verdade.

## 50. Vários manejos de uma vez, listas e troca de brinco (22/12/2026)

**Pedido:** iniciar o manejo com uma lista pronta e passar o bastão, com todos os animais recebendo tudo; mudar a lista no meio, valendo dali em diante; montar as listas antes, no computador; trocar o brinco perdido ou estragado em qualquer manejo; e achar o animal pela marca de fogo ou pelo brinco numérico, mesmo sem chip.

**O que mudou**
- **Trabalho com vários manejos.** Por dentro, cada manejo continua separado, então o histórico, o Fertili e a exportação não mudaram. Os do mesmo trabalho têm a mesma chave em `manejos.lote`.
- **Listas** (`inventario/conjuntos.py`): montadas antes ou guardadas do que foi usado.
- **Lote** e **troca de brinco** são manejos novos. A troca só existe num animal, nunca na lista.
- **Animal sem chip** pode ganhar perfil no próprio manejo, pela marca ou pelo brinco numérico, e o chip depois.
- **Fertili:** a troca sai na tela "Alterações de Brinco Eletrônico", e a comparação reconhece o chip antigo.
- **Celular:** formato 5. Exige o aplicativo 0.12.
- Banco no esquema 3: tabelas `conjuntos` e `manejo_telas`, colunas `manejos.lote`, `manejos.na_lista` e `manejo_animais.antes`.

**Decisões**
- a mudança da lista vale para os próximos, e a correção de um animal é outro botão, para uma não ser confundida com a outra;
- ler de novo um animal que já passou não acrescenta nada, porque o que falta nele pode ter sido tirado de propósito;
- a lista é trocada por outra em vez de alterada, para não haver conflito entre celular e computador;
- uma troca de brinco do celular que não serve aqui não entra, mas as leituras do brinco novo não vão para o animal errado.

**Como foi conferido:** 352 testes (1 pulado), em Linux, 28 deles novos, e as telas em Chromium, em 1000×632 e 1000×560. A tela com mil animais no trabalho responde em menos de meio segundo. A ida e volta com o código do aplicativo 0.12 passou em simulação, com listas, lote, troca de brinco e animal sem chip. Ela mostrou uma falha, já corrigida: depois de um manejo de lote, gerar o arquivo para o celular dava erro.

**Revisão antes de instalar:** falhas corrigidas, com teste para cada uma:
- um manejo do celular em que nenhum animal pôde entrar voltava a cada sincronização e repetia o aviso no histórico. Agora a chave dele é guardada, e o celular para de mandar;
- desfazer um lote antigo apagava um lote mais novo, ou o que tinha sido corrigido na ficha;
- dois lotes no mesmo trabalho entram na ordem em que o animal os recebeu.

**Instalado** no MacBook Air em 23/12/2026, às 6h38, no commit `761382b`: 351 testes aprovados e 1 pulado no Mac, banco no esquema 3, integridade e contagens conferidas, com backup antes.

**Depois da instalação, ainda não instalado:** quando a busca terminava sem achar um bastão conhecido, a tela continuava em "Procurando…". Agora ela pede para escolher na lista ou procurar de novo.

**Falta conferir:** um manejo em lote no Mac, com o bastão real, e a sincronização com o aplicativo 0.12 em aparelho de verdade.

## 51. Dois modos na abertura e tudo o que o Fertili guarda do gado (23/12/2026)

**Pedido:** abrir com dois botões, um para o estoque de brincos e outro para o manejo com gado; no do gado, contar mostrando qual animal foi lido, poder trocar o brinco, e registrar todos os tipos de informação que o Fertili 360 coleta.

**O que mudou**
- **Tela inicial** com os dois botões. O menu mostra só as tarefas do modo escolhido, e **Início** volta aos botões.
- **Trocar brinco** virou uma tela própria, que também abre de dentro da contagem.
- **Contagem:** cada leitura mostra também categoria, idade, marca e lote do animal.
- **Manejos novos:** parto, monta natural, escore corporal, tônus uterino, ovários, muco e marca de bastão, genética e ordenha. Cio, aborto, castração e desmame ficaram a um toque. A prenhez aceita os dias.
- **Ficha:** dados de registro (pai, mãe, RGN, RGD, SISBOV e outros) e **Dar baixa** por morte, venda ou desaparecimento. A situação existia no banco, mas nenhuma tela a mudava.
- **Fertili:** cada manejo novo sai com as colunas da tela de importação dele. O site foi só olhado; nada foi gravado lá.
- **Celular:** formato 6. Exige o aplicativo 0.13. Banco no esquema 4: dez colunas novas em `animais`.

**Decisões**
- os manejos menos usados ficam em **Mais manejos…**, para a tela do curral não encher;
- os dados de registro ficam só no computador, porque são de escritório;
- escore e tônus vão de 1 a 5: o Fertili não mostra a escala dele, então isso precisa ser confirmado;
- financeiro, ração e áreas ficaram de fora, porque não são dados do animal.

**Como foi conferido:** 365 testes (1 pulado), em Linux, 13 deles novos; um banco do esquema 3 aberto por esta versão, com os dados iguais e a integridade certa; e as telas em Chromium, em 1000×632.

**Revisão antes de instalar:** falhas corrigidas, com teste para cada uma:
- passar o bastão no brinco recém-posto começava outra troca do mesmo animal. Agora só o mostra, e **Desfazer** continua valendo;
- a baixa de um animal já contado deixava a contagem aberta com um esperado a menos. Quem foi contado continua contado;
- o muco que vai na linha da inseminação aparecia de novo para lançar à mão no Fertili. Agora ele é marcado junto com ela;
- **Continuar este manejo** não aparece mais numa troca de brinco avulsa, que não tem lista de manejos.

**Não instalado.** Falta conferir no Mac, com o bastão real e o celular.

## 52. Pontos da fazenda, marcados com o GPS do celular (29/12/2026)

**Pedido:** marcar pontos por GPS no aplicativo, com opções rápidas (cocho de água, cocho de ração, porteiras e outras), e receber esses pontos no programa do computador.

**O que mudou**
- **Celular (0.14):** terceiro botão na tela inicial, **Pontos da fazenda**, com oito tipos a um toque e **Outro…** para o resto.
- **Computador:** o mesmo terceiro botão, com mapa, lista, filtros por tipo e fazenda, ficha de cada ponto e exportação para o Google Earth e o Excel. Guia: [PONTOS.md](PONTOS.md).
- **Troca:** formato 7, por Bluetooth ou arquivo. Exige o aplicativo 0.14. Banco no esquema 5: tabela nova `pontos`.

**Decisões**
- o celular espera o GPS chegar a 10 metros de erro, avisa quando ficou pior e não marca com mais de 50;
- depois de enviado, o ponto só muda no computador, para não haver divergência;
- o lugar não se edita aqui: marca-se outro ponto;
- o mapa é desenhado pelo programa, sem internet. A foto de satélite fica a um clique, no Google Maps;
- a cerca é um ponto, e não uma linha.

**Como foi conferido:** 377 testes (1 pulado), em Linux, 12 deles novos; um banco do esquema 4 aberto por esta versão, com os dados iguais; e as telas em Chromium, em 1000×632 e 1440×860. A ida e volta com o código do aplicativo 0.14 passou em simulação, por arquivo e por Bluetooth, com ponto alterado e apagado aqui.

**Instalado** no MacBook Air em 29/12/2026, às 16h52, no commit `1617c07`: 377 testes (1 pulado) no Mac, banco do esquema 3 ao 5, integridade e contagens conferidas, com backup antes.

**Falta conferir:** a conexão com o bastão nesta versão, a sincronização com o aplicativo 0.14 e a marcação de pontos num celular de verdade, no campo.

## 53. Windows e Linux, juntos com todo o resto (22 e 29/12/2026)

**Pedido:** o programa do computador rodar no Windows e no Linux, além do macOS, com as instruções na página inicial do repositório. Sem gerar instaladores.

**O que impedia:**
- a lista de dependências pedia bibliotecas do macOS em qualquer sistema, e a instalação parava com erro;
- a trava de "programa já aberto", o fechamento a pedido do sistema e o cabo USB usavam recursos que o Windows não tem;
- no Linux, o cabo USB era procurado com o nome que a porta tem no Mac;
- só havia som no Mac.

**O que mudou:**
- `requirements.txt` separa o que é de cada sistema, sempre com versões fixas. No macOS, a lista continua igual;
- a porta do cabo ficou em `porta_unix.py` e `porta_windows.py`; o resto da leitura é um código só. O Windows usa a biblioteca `pyserial`;
- atalhos `iniciar-windows.bat` e `iniciar-linux.sh`, que preparam tudo na primeira vez, como o do Mac;
- sons do próprio Windows e do próprio Linux;
- o botão "Mostrar no Finder" virou "Mostrar na pasta";
- as regras, o banco e a aparência não mudaram.

**Como foi conferido:** o GitHub passou a rodar, a cada alteração, os testes e a janela de verdade nos três sistemas (`ferramentas/conferir_janela.py`). Passou nos três.

**Problema encontrado no Windows:** com o banco estragado, "Restaurar um backup…" falhava. O programa ainda segurava o arquivo ruim, e o Windows não deixa trocar um arquivo aberto. Agora o banco que não abre é largado na hora.

**Falta conferir:** o bastão real no Windows e no Linux, por Bluetooth e pelo cabo. No Mac do Athos, abrir esta versão e usar o cabo.

**Junção em 29/12/2026:** esta parte tinha ficado num ramo separado. Entrou na página principal do repositório junto com as seções 34 a 52, que também esperavam. O programa instalado no Mac do Athos (`1617c07`) ainda não a tem. As funções novas desde então passaram a ser testadas nos três sistemas.

## 54. Segundo pente fino e melhorias para o dia a dia (30/12/2026)

**Pedido:** analisar o projeto inteiro com cinco revisores (parte interna, telas, dois para aparência e facilidade de uso, e um juiz das decisões) e fazer as alterações que deixem os dois programas completos para o uso na fazenda. Durante o teste no celular, o dono pediu ainda: um histórico de manejos à vista, o manejo com vários itens aparecer como um só, e backup, envio e sincronização num lugar só.

**O que foi achado de mais grave:** a troca de brinco podia criar um animal novo; uma leitura ruim apagava a pergunta em aberto; um animal vendido travava o arquivo do celular; o bastão caía sem aviso.

**O que mudou:** a lista completa, com o julgamento das decisões e os limites, está em [REVISAO_2026-12-30.md](REVISAO_2026-12-30.md). O banco (esquema 5) e o arquivo de troca (formato 7) não mudaram. O par no celular é o aplicativo 0.18.

**Como foi conferido:** 397 testes, 16 deles novos (`testes/test_pente_fino.py`), telas abertas em navegador de teste e troca simulada com o aplicativo. Nada foi testado em aparelho de verdade.

## 55. Venda de gado com a balança S3 (30/12/2026)

**Pedido:** uma opção para vender gado, ligada à balança Datamars S3, no celular e no computador.

**O que foi feito no computador:**
- página **Vender**, com comprador, preço por arroba, kg ou cabeça, totais, romaneio, planilha, reabrir e cancelar;
- leitura da S3 pelo cabo USB, só enquanto a página está aberta;
- uma trava para o peso de um animal nunca entrar no seguinte;
- recebimento das vendas feitas no celular;
- banco no esquema 6, com duas tabelas novas. O formato da troca continua o 7, com um campo opcional.

**Decisões**
- o animal entra na venda pela leitura do brinco, e o peso vem depois. O contrário perderia animal quando a balança falhasse;
- a baixa só acontece ao finalizar, em todos ou em nenhum;
- o preço vale para a venda inteira. Dois preços são duas vendas.

**Fontes:** o componente ACBrBAL, de código aberto, para o cabo. Os manuais do fabricante estão num fórum que não os liberou, e nada foi baixado.

**Como foi conferido:** 422 testes, em Linux, e as telas em Chromium, com balança e bastão simulados.

**Falta conferir:** tudo com a balança de verdade, no Mac. Guia: [VENDA.md](VENDA.md).

## 56. Usabilidade refeita: Histórico como tela e integração mais clara (30/12/2026)

**Pedido:** o dono achou muito ruim a forma de ver o histórico de manejos e pediu o pente fino refeito, com foco em UX, UI e usabilidade, e uma integração melhor entre o programa e o aplicativo.

**O que estava errado:** o histórico era uma planilha numa janela branca por cima do programa (e uma fila de janelinhas com texto corrido no celular). Não respondia às perguntas do curral: quando foi a última aftosa, quantos passaram, quem faltou, quanto este animal ganhou.

**O que foi feito no computador:**
- página **Histórico** (`inventario/historico.py` e `interface/paginas/historico.py`), no lugar das janelas `ManejosFeitos` e `AnimaisDoManejo` como entrada: dias de curral à esquerda, o dia ou a ficha do animal à direita, filtro por tipo, e o bastão abre a ficha;
- ao finalizar, o painel traz o peso médio e quem faltou do lote, com **Faltaram N** e **Ver o dia**;
- a tela inicial conta o que chegou do celular no dia (até três avisos);
- o arquivo para o celular leva `manejos_feitos`, para o Histórico de lá mostrar também o que foi lançado aqui;
- os textos da troca usam os nomes novos do aplicativo, e "Nada novo" no lugar de "Nada de novo".

**Decisões:**
- **Dia de curral** é a unidade do histórico, nos dois programas, com as mesmas palavras e a mesma ordem.
- **Quem faltou** usa o lote de hoje: só nos lotes em que pelo menos a metade passou e só por 7 dias. A regra é igual no aplicativo (`Past.kt`).
- O formato da troca continua o **7** e o esquema do banco continua o **6**: o campo novo é opcional, então programa e aplicativo não precisam ser instalados juntos.
- As janelas antigas continuam no código para a ficha completa (**Editar**) e para apagar um animal de um manejo, a partir da tela de Manejo.

**Conferido:** 423 testes, e as telas fotografadas na página de verdade com dados inventados. Falta conferir no Mac, com o bastão.

## 57. O programa do Mac se atualiza pelo GitHub (30/12/2026)

**Pedido:** "coloque no Mac o mesmo esquema de atualização pelo GitHub" que o aplicativo do celular ganhou no mesmo dia.

**O que mudou:**
- `inventario/atualizacao.py`: lê o `versao.json` da última versão publicada, baixa o pacote, confere tamanho e SHA-256, confere que é o programa na versão anunciada e que abre neste Mac, e arma a troca. Um roteiro de shell espera o programa fechar, troca o aplicativo e o reabre; se falhar, o anterior volta;
- `.github/workflows/publicar.yml` e `ferramentas/publicar.py`: a cada versão nova na `main`, o GitHub testa, monta, empacota e publica em Releases. Nos ramos de trabalho, só monta e testa;
- na tela: o aviso **Atualizar para a versão…** no Início, a janela **Atualização** e **••• → Procurar versão nova…**;
- o programa passou a **3.0.0**, a primeira versão numerada com as telas novas e tudo o que veio depois da 2.1.0.

**Decisões:**
- o pacote fica em Releases, e não dentro do repositório: são dezenas de MB por versão;
- o download usa o `curl` do macOS, que confia nos certificados do sistema; o Python empacotado nem sempre os acha;
- os dados já ficavam fora do aplicativo, então a troca não os toca. Mesmo assim, uma cópia do banco é guardada antes;
- só o aplicativo empacotado se troca. Pela pasta baixada, o programa só avisa.

**Como foi conferido:** 15 testes novos (`testes/test_atualizacao.py`), inclusive o roteiro da troca rodando de verdade com pastas de teste: troca, falha com volta do anterior, nomes com espaço e aspas. O GitHub montou o aplicativo num Mac de verdade a partir do ramo. A troca num Mac com o programa aberto ainda não foi vista.

## 58. Balança S3 por Bluetooth, no Manejo e na venda (31/12/2026)

**Pedido:** ligar a balança eletrônica por Bluetooth, só a S3, no celular e no computador. Não haverá teste com peso em cima.

**O problema:** o formato do peso da S3 no Bluetooth não aparece em nenhuma fonte pública, e não dá para descobri-lo com a balança vazia.

**O que mudou:**
- `balanca/aprendiz.py`: descobre o formato pelos pesos digitados no trabalho e só o usa depois do sim da pessoa. É igual ao do aplicativo;
- `balanca/conexao_ble.py`: escuta a balança, reconecta sozinha e nunca escreve nela;
- `interface/balanca.py`: junta cabo e Bluetooth para as telas, no lugar do que estava só na página de venda;
- a pesagem do **Manejo** passou a receber o peso da balança, com um peso por animal;
- o primeiro peso de uma balança nova é conferido com o visor, inclusive pelo cabo.

**Decisão:** nenhum peso duvidoso é gravado sozinho. Um peso posto depois num animal só (**Mudar só este**) é sempre digitado, porque quem está em cima pode ser outro.

**Conferido:** testes novos em `testes/test_balanca_bluetooth.py`, com balança simulada e formatos inventados, e as telas em Chromium. **Falta** a balança de verdade.

## 59. Só pesar, e o botão da balança (31/12/2026)

**Pedidos:** um modo para apenas pesar animais sem número, e um menu da balança igual ao do bastão. No celular e no computador.

**O que mudou:**
- `pesagem.py` e `interface/paginas/pesar.py`: a página **Só pesar**. O número do animal é a ordem do peso, e o cadastro não é tocado;
- tabelas `pesagens` e `pesagem_pesos`: o esquema do banco passou a **7**;
- a troca com o celular continua no formato **7**, com os campos opcionais `pesagens` e `pesagens_recebidas`;
- o botão **Balança** no alto de todas as páginas. Ligada por ele, a balança fica ligada ao mudar de página.

**Defeito achado nas simulações:** o mostrador da balança era refeito a cada peso, e o clique em "É o do visor?" podia se perder. Agora só o texto muda.

**Conferido:** 457 testes, as telas em Chromium com balança simulada e um arquivo de pesagem feito pelo código do aplicativo e lido aqui. **Falta** a balança de verdade.

## 60. Bastão e Balança: um menu para cada um (31/12/2026)

**Pedidos:** mais informações do bastão e da balança (bateria, situação e sinal), um menu próprio para cada um sem o botão de conectar solto, e ícones que combinem entre si.

**O que mudou:**
- no alto ficam dois botões iguais, **Bastão** e **Balança**, com o nome e, embaixo, como o aparelho está. **Conectar** passou para dentro do menu. As opções do bastão saíram do **•••** e foram para o menu dele;
- o menu mostra situação, bateria e sinal, e muda sozinho enquanto está aberto;
- `sinal.py`: o sinal em três degraus (forte, bom, fraco), medido pelo computador, sem enviar nada ao aparelho. Só o macOS mede com a conexão aberta;
- a bateria da balança só é lida se ela a informar do jeito padrão do Bluetooth (`2A19`). Senão, aparece **Não informa**;
- na busca da balança, um aparelho sem nome também aparece, se estiver bem perto;
- todos os ícones têm o mesmo traço. O do bastão e o da balança foram desenhados de novo.

**Por quê:** no teste com a S3 de verdade, a balança foi conectada pelo botão **Conectar**, que era do bastão, e por isso o programa não a tratava como balança.

**O que a S3 de verdade respondeu por Bluetooth:** ela oferece o serviço padrão de balança (`181D`, com o peso em `2A9D`), um canal de texto (Nordic UART, `6E400001`) e a bateria (`2A19`), que veio 0 com a balança ligada. Por isso 0 vale como **Não informa**. Vazia, ela não mandou peso em 7 minutos: o formato do peso segue sem confirmação, e o programa continua aprendendo pelos pesos digitados. O registro agora anota também os canais que aceitaram a escuta.
