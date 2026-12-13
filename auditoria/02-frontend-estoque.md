# Parte 2 — Frontend: janela principal e módulo Estoque

Esta parte cobre a janela principal, a tela inicial, as abas do Estoque, as janelas auxiliares (Digitar brincos, ficha do brinco, lidos fora do estoque, Banco de dados, Relatórios, debug) e o tema visual. Os 77 achados da auditoria nessa área, depois de juntar os repetidos, viram **53 modificações**: **nenhuma crítica, 6 altas, 10 médias e 37 baixas**. Nenhum achado foi refutado. As altas tratam de: desfazer depois de restaurar um backup (apaga dados errados), banco danificado que impede abrir o programa, leitura que chega durante uma pergunta, cursor fora do campo ao abrir janelas, teclas F2/F4 que recortam/colam, e o topo da janela Digitar brincos mostrando o modo errado.

Convenções:

- Os arquivos são citados a partir de `inventario/interface/` (por exemplo `dialogos/banco_dados.py:71` é `inventario/interface/dialogos/banco_dados.py`, linha 71). Quando o arquivo fica fora dessa pasta, o caminho vem completo a partir de `inventario/`.
- **Conferência** diz como o achado foi checado: *confirmado* (reproduzido com a janela escondida e banco temporário, ou provado pelo código), *plausível* (a lógica foi reproduzida, mas falta ver o gatilho na tela real) ou *não verificado* (o verificador não chegou a esse achado; nesses casos está dito o que foi conferido ao redigir este relatório, sempre só por leitura do código).
- A gravidade é a ajustada pelo verificador, quando houve verificação.

---

## Crítica

Nenhuma.

---

## Alta

### Restauração de backup

#### E-01 — Depois de restaurar um backup, "Apagar/Cmd+Z" apaga dados errados do banco restaurado

**Onde:** `dialogos/banco_dados.py:39-86` (função `restaurar_backup`, principalmente 61-80); regras em `inventario/rebanho.py:230-248` (`desfazer_identificacao`) e `inventario/banco.py:231-247` (`desfazer_leituras`).

**O que acontece:** a restauração só zera o estado do Estoque (sessões do uso, última tag, aba Conferência). A janela Digitar brincos continua aberta com a sua lista, e as listas "gravados agora" das abas Identificar, Transferir e Contagem continuam na tela, todas com números de registro do banco antigo. Como o banco restaurado reaproveita esses números, apagar uma linha velha apaga outra leitura ou outro animal, com mensagem de sucesso: o brinco fica "no estoque" sem leitura, ou é excluído do cadastro, ou um animal do backup some e o brinco dele fica "aplicado" sem animal.

**O que mudar:**
1. Em `restaurar_backup`, antes de trocar o conteúdo: recusar com aviso se `app.dialogo_aberto` for verdadeiro, ou fechar `app._janela_digitar` (e a janela de lote) pelo `fechar()` normal.
2. Depois de restaurar: `app.ultimo_registro = None`, `app._ultimo_evento = ("", 0.0)` e chamar um método novo (por exemplo `ModuloRebanho.banco_trocado()`, com um `reiniciar()` em cada aba) que esvazie `feitos` e as tabelas "gravados agora" de Identificar e Transferir, zere `feitos` e `contagem_id` da Contagem (recarregando a contagem aberta do banco restaurado, se houver) e chame `area_rebanho.atualizar()` mesmo com o Estoque na tela (hoje `atualizar_tudo` só atualiza o Rebanho se ele estiver visível).
3. Defesa nas regras: `desfazer_identificacao` deve recusar quando os brincos guardados não forem os vínculos atuais do animal; `desfazer_leituras` deve apagar com `WHERE id=? AND tag=?` e não mexer no brinco se nenhuma linha foi apagada.
4. Acrescentar teste de interface: restaurar um backup e conferir que Cmd+Z não altera nada (hoje `restaurar_backup` não é executada por nenhum teste).

**Conferência:** confirmado. Reproduzido por quatro verificadores com janela escondida e banco temporário, tanto na aba Identificar (o animal nº 2 do backup foi apagado e a verificação passou a acusar brinco aplicado sem animal) quanto na janela Digitar brincos (apagar a linha do 0500 apagou a leitura do 0600; em outro ensaio o brinco foi excluído do cadastro restaurado). A parte do Cmd+Z na aba Contagem foi conferida só pelo código. Os verificadores divergiram entre média e alta; ficou alta porque o estrago é silencioso, embora exija a sequência rara "restaurar no meio do uso e depois desfazer uma linha antiga".

**Achados:** A035, A088, A138, A150, A176

### Abertura do programa

#### E-02 — Banco com defeito no meio do arquivo: a tela inicial só oferece "Fechar" e o programa não abre mais

**Onde:** `inicio.py:78` (condição `banco_com_defeito=i in (3, 4)`), `inicio.py:118` e `inicio.py:227-237`.

**O que acontece:** quando o dano está em páginas de dados, as etapas "Abrindo o banco" e "Verificando a integridade" passam (a segunda só mostra ⚠) e o erro estoura na etapa "Carregando o resumo". Nessa etapa a tela não mostra o botão "Restaurar um backup", só "Fechar", e isso se repete a cada abertura. O documento `docs/INTEGRIDADE_E_RECUPERACAO.md` (linhas 101-107) promete o botão.

**O que mudar:** em `_etapa()`, oferecer a restauração em qualquer etapa a partir da 3 quando a exceção for `sqlite3.DatabaseError` ou quando `prep.verificacao["estrutura"]` não estiver vazia. Melhor: se a etapa 4 achar defeito de estrutura, parar ali e mostrar a caixa de restauração, sem seguir para o resumo nem para a janela principal.

**Conferência:** confirmado. Banco temporário com 3 páginas sobrescritas: etapa 3 passou, etapa 4 devolveu 2 problemas sem erro, e a etapa do resumo levantou "database disk image is malformed"; a montagem da janela principal também falha.

**Achados:** A152

### Sessões

#### E-03 — Leitura do bastão que chega enquanto uma pergunta está na tela deixa duas sessões abertas ou grava depois do selo

**Onde:** `janela_principal.py:643-650` (`_encerrar_sessao` zera a sessão antes de perguntar), `:584` (`nova_sessao`), `:608-610` (`reabrir_sessao`), `:765-771` (`sair` sela antes de perguntar pelo relatório).

**O que acontece:** a sessão é encerrada e só depois aparece a pergunta "Emitir o relatório desta sessão?". Se o bastão ler um brinco nesse intervalo, o programa cria sozinho uma sessão nova; ao responder, "Nova sessão" ou "Abrir sessão antiga" passam por cima dela e ficam duas sessões abertas, o que a verificação acusa para sempre como "banco inconsistente, restaure o backup". Ao fechar o programa, a leitura é gravada depois do selo, e a próxima abertura avisa que "o arquivo mudou".

**O que mudar:**
1. Criar no `App` um estado de pausa (por exemplo `self._pausar_leituras`), ligado em `_encerrar_sessao`, `nova_sessao`, `finalizar_sessao`, `restaurar_backup` e `sair`, e desligado num `finally`; enquanto ligado, `_processar_fila` deixa os eventos `"tag"` na fila.
2. Em `nova_sessao`, `reabrir_sessao` e `trocar_modo`, depois de `_encerrar_sessao`, conferir se `self.sessao_id` voltou a ter valor e encerrar essa sessão antes de atribuir outra.
3. Em `sair()`, fazer a pergunta do relatório antes de verificar e selar, e descartar leituras depois de `_saindo = True`.
4. Defesa: ao abrir o programa, fechar todas as sessões abertas além da mais recente.

**Conferência:** plausível. A lógica foi reproduzida três vezes simulando a leitura dentro da pergunta (sessões 1 e 3, ou 2 e 3, abertas ao mesmo tempo; gravação depois do selo). O que não pôde ser visto, por não ser permitido abrir janelas visíveis, é se o Tk do macOS processa a fila enquanto a caixa de pergunta nativa está na tela. A correção do item 2 é barata e não depende dessa resposta.

**Achados:** A153, A180

### Teclado e cursor

#### E-04 — Ao abrir uma janela, o cursor não fica no campo: o que se digita em seguida é perdido

**Onde:** `janela_principal.py:297-307` (`ativar_janela`) e `:98` (abertura); chamadores em `dialogos/cadastro_rapido.py:185-186` e `:463-464`, `dialogos/editar_brinco.py:140-141`, e nas telas do Rebanho (`rebanho/fazendas.py:88-89`, `rebanho/ficha.py:138`, `rebanho/transferir.py:195`).

**O que acontece:** cada janela põe o cursor no seu campo e, logo depois, `ativar_janela` dá o foco à própria janela, cancelando o pedido do campo. Em "Digitar brincos (F3)", "Inserir em lote (F4)", "Editar brinco", "Nova fazenda" e ao abrir o programa no módulo Rebanho, o que o operador digita sem clicar não entra em campo nenhum. Na ficha do brinco, o Enter já salva e fecha.

**O que mudar:** `ativar_janela(win, campo=None)`: dentro de `focar()`, chamar `win.focus_force()` e em seguida `campo.focus_set()` (ou `campo.focus_force()` no lugar da janela). Passar o campo em cada chamada (`self.ent`, `self.ent_inicial`, descrição/chip da ficha, nome da fazenda, fazenda da janela Transferir). Na abertura, depois do `focus_force` da raiz, chamar `area_rebanho.focar()` se o módulo for Rebanho. Acrescentar teste que compare `focus -lastfor` da janela com o campo esperado e conferir na tela real digitando sem clicar.

**Conferência:** confirmado no Tk do projeto (8.6.14) com janelas fora da tela: nas duas ordens de chamada, o foco registrado da janela é a própria janela, não o campo. Não foi visto com teclado na tela real. A abertura no módulo Estoque não é afetada.

**Achados:** A228

#### E-05 — F4 (inserir em lote) cola a área de transferência no campo do número; F2 recorta o texto selecionado

**Onde:** `dialogos/cadastro_rapido.py:174-175` e `:301-331`; `janela_principal.py:139` e `:142`.

**O que acontece:** no Tk do macOS, F2, F3 e F4 também são Recortar, Copiar e Colar, e o campo com o cursor trata a tecla antes da janela. Com algo copiado (por exemplo "777"), F4 cola no campo do número e abre o lote; ao voltar, digitar 0020 grava o brinco "7770020". F2 com o número selecionado apaga o número e troca o conteúdo da área de transferência.

**O que mudar:** na inicialização, `root.event_delete('<<Cut>>', '<Key-F2>')`, `root.event_delete('<<Copy>>', '<Key-F3>')` e `root.event_delete('<<Paste>>', '<Key-F4>')` (ou ligar F2/F3/F4 direto nos campos devolvendo `'break'`). Limpar `var_numero` em `abrir_lote()`.

**Conferência:** confirmado: `event info <<Paste>>` inclui `<Key-F4>` e `<<Cut>>` inclui `<Key-F2>`; o campo não tem ligação própria dessas teclas. A sequência foi reproduzida com o campo já contendo "777" (resultado "Amarelo nº 7770020"); a colagem em si não foi executada para não mexer na área de transferência do usuário.

**Achados:** A229

#### E-06 — Topo da janela "Digitar brincos" continua mostrando o modo antigo depois que o modo é trocado na tela principal

**Onde:** `dialogos/cadastro_rapido.py:388-395` (`_contar`, único lugar que atualiza `lbl_modo`); `janela_principal.py:563-573` (`trocar_modo`), `:575-590`, `:592-617`.

**O que acontece:** com a janela aberta em Entrada, clicar em ➖ Saída na tela principal deixa o topo da janela dizendo "➕ Entrada — cada brinco digitado ENTRA no estoque"; o próximo número digitado sai do estoque. O manual (seção 4) diz que o topo acompanha o modo.

**O que mudar:** em `trocar_modo`, `nova_sessao`, `finalizar_sessao` e `reabrir_sessao`, se `self._janela_digitar` estiver aberta, chamar um método público dela (por exemplo `modo_mudou()`) que atualize `lbl_modo` e a faixa de resultado na hora. A limpeza da lista ao encerrar a sessão está em E-19.

**Conferência:** não verificado pelo verificador. Ao redigir, o código foi lido e confirma a causa: `lbl_modo` só é alterado dentro de `_contar()` e `trocar_modo` não chama nada da janela. A gravidade alta é a do auditor; como o resultado de cada número digitado aparece na faixa da janela ("REMOVIDO"), pode ser tratada como média (ver "Depende de decisão").

**Achados:** A171

---

## Média

### Janelas que travam ou enganam

#### E-07 — Fechar a janela de lidos fora com a ficha de um brinco aberta trava as janelas até reiniciar

**Onde:** `dialogos/lidos_fora.py:70` e a função `fechar` da mesma janela; `dialogos/editar_brinco.py:93-96`.

**O que acontece:** na janela "Brincos lidos que não constam no estoque", clicar em "Editar um a um…" e depois em "Deixar como está" (sem fechar a ficha) destrói as duas janelas, mas o programa continua achando que há uma ficha aberta. Daí em diante F3/Digitar brincos, a ficha (F2, duplo clique, Editar), "Inserir brincos" e a troca para o Rebanho não abrem mais. As leituras do bastão continuam sendo gravadas.

**O que mudar:** em `editar_brinco._montar`, ligar `win.bind('<Destroy>', ...)` (só quando `e.widget is win`) para pôr `app.dialogo_aberto = False`; o mesmo em `CadastroRapido` (também `self.aberta = False`). Opcional: `lidos_fora.fechar()` fechar antes a ficha pelo caminho normal, ou recusar enquanto houver ficha aberta.

**Conferência:** confirmado, reproduzido duas vezes com janela escondida: depois da sequência, `dialogo_aberto` continua verdadeiro, `digitar_brincos()` e `cadastro_rapido()` não abrem nada e `mostrar_modulo('rebanho')` fica em "estoque". Reduzida de alta para média por não haver perda de dados.

**Achados:** A170

#### E-08 — "Aperte F2 para cadastrar" não funciona enquanto a janela Digitar brincos está aberta

**Onde:** `janela_principal.py:544` (texto), `:439-442` (a janela abre sozinha a cada leitura), `:142` e `:286-290`; `dialogos/cadastro_rapido.py:174` (F2 = trocar tipo); `dialogos/editar_brinco.py:16-17` (recusa em silêncio); manual, linhas 88, 169 e 240.

**O que acontece:** em Conferência, o bastão lê um chip desconhecido; a faixa manda "aperte F2 para cadastrar", mas a janela Digitar brincos abriu sozinha e nela F2 troca o tipo (visual/chip). O botão "Cadastrar / editar o último brinco (F2)", o duplo clique nas abas e o Editar do Cadastro também não fazem nada, sem aviso, até a janela ser fechada com Esc.

**O que mudar:** mínimo: quando a janela Digitar estiver aberta, trocar o texto da faixa para algo verdadeiro (por exemplo "feche a janela (Esc) e aperte F2, ou resolva ao finalizar") e, quando `editar_brinco.abrir` for recusado, tocar o som de erro ou avisar em vez de sair calado. Ajustar o manual. A alternativa mais completa (ficha por cima da janela Digitar e tecla própria para trocar o tipo) está em "Depende de decisão".

**Conferência:** confirmado, reproduzido duas vezes: com a janela Digitar aberta, `_editar_ultima()` e o Editar das abas não abriram nada; depois de fechá-la, o mesmo F2 abre "Cadastrar brinco".

**Achados:** A061, A120, A172

#### E-09 — Janela de lidos fora: brinco que está num animal fica preso na lista e o botão "Adicionar ao estoque" não faz nada

**Onde:** `dialogos/lidos_fora.py:27-30` (texto) e `:53-65`; `inventario/banco.py:291-297` (`lidos_fora_do_estoque`); `inventario/estoque.py:113-118` (`definir_situacao`).

**O que acontece:** numa conferência, ler o chip de um animal já identificado faz o brinco aparecer nessa janela como "Consta como aplicado", já selecionado. Clicar em "➕ Adicionar selecionados ao estoque" não muda nada e não avisa; a janela nunca esvazia. Com o rebanho identificado, toda conferência de animais brincados cai nisso. O registro no log também conta os brincos pulados como alterados.

**O que mudar:** não tratar os "aplicados" como pendência: ou deixá-los fora de `lidos_fora_do_estoque` e informar a quantidade numa linha de texto, ou mostrá-los em linha não selecionável com "Está no animal nº N" (`rebanho.animal_do_brinco`). `definir_situacao` deve devolver (alterados, pulados); a janela avisa "N brinco(s) estão em animais do rebanho e não foram alterados" e o log conta só os alterados. Ajustar o texto explicativo e, na conferência, dar a esses brincos um resultado próprio, não vermelho ("Está num animal do rebanho").

**Conferência:** confirmado por três verificadores (janela escondida e chamada direta das regras): depois do clique, a janela continua aberta só com a linha "Consta como aplicado". O botão "Só cadastrar, como perdido" funciona, então há saída.

**Achados:** A037, A050, A062, A175

#### E-10 — Aba Conferência não diz qual sessão mostra, troca de sessão em silêncio e muda o resultado antigo sozinha

**Onde:** `abas/conferencia.py:56` (`sid = sessao_id or app.sessao_id or self.sessao_id`) e `:84-86` (resumo).

**O que acontece:** uma conferência finalizada mostra "Encontrados 0 de 0"; depois de uma única leitura em Entrada, a mesma aba passa a mostrar "Encontrados 0 de 1 · Faltando 1" para a conferência antiga. Clicar em "Conferir" passa a conferir a sessão de Entrada que está aberta, sem aviso. Os filtros de lote/local são aplicados sozinhos na leitura seguinte.

**O que mudar:** mostrar nº, nome e data da sessão no resumo; no botão Conferir, dar preferência a `self.sessao_id` e só trocar de sessão por ação explícita; não conciliar sessões de Entrada/Saída (ou avisar); não recalcular a cada leitura uma conferência já encerrada, ou indicar que o resultado é "em relação ao estoque de agora".

**Conferência:** confirmado, reproduzido duas vezes com janela escondida. É tela enganosa, sem alteração de dados.

**Achados:** A174

#### E-11 — Aba "Sessões anteriores": "Abrir" e o duplo clique reabrem a sessão e encerram a atual, sem perguntar

**Onde:** `abas/historico.py:17`, `:22` e `:32-35`; `janela_principal.py:605-617`; `inventario/banco.py:193-195` (`UPDATE sessoes SET fim=NULL`).

**O que acontece:** o texto diz "Abrir para ver, conferir ou continuar", mas não existe "só ver". Um duplo clique numa conferência antiga, durante uma Entrada, encerra a Entrada, troca o modo para Conferência e passa a gravar as próximas leituras na sessão antiga; os brincos lidos em seguida deixam de entrar no estoque. A data de fim original da sessão antiga se perde.

**O que mudar:** separar "Ver" (mostra leituras/conferência da sessão escolhida sem alterar nada; o duplo clique passa a fazer isso) de "Reabrir e continuar" (com confirmação avisando que a sessão atual será encerrada). Guardar o fim original ou registrar a reabertura.

**Conferência:** confirmado pelo código por dois verificadores, e a reabertura foi exercitada no ensaio de E-03 (a sessão ficou sem data de fim e virou a atual). Um verificador manteve baixa e outro subiu para média; ficou média porque produz registro errado sem aviso. Não foi conferido o efeito na duração mostrada no relatório.

**Achados:** A083, A184

#### E-12 — Erro numa leitura com o Rebanho na tela aparece no painel do Estoque, que está escondido

**Onde:** `janela_principal.py:384-403` (o `except` de `_processar_fila`, linha 399).

**O que acontece:** durante uma contagem, se a gravação de um chip falhar (disco cheio, erro de banco), a faixa da aba Contagem não muda; a mensagem vai para a faixa do Estoque, fora da tela. O operador só ouve o som de erro e segue achando que o animal foi contado. O título "Erro ao gravar a leitura" também é usado para eventos que não são leitura.

**O que mudar:** no `except`, se `self.modulo == "rebanho"`, mostrar o erro na aba visível por um método novo `area_rebanho.mostrar_erro(texto)` (que chama `_mostrar(tema.COR_ERRO, ...)` da aba atual), com texto próprio ("Erro ao gravar a leitura do chip; leia de novo"). Usar o título de leitura só quando `ev[0] == "tag"`.

**Conferência:** confirmado. Reproduzido forçando erro na gravação da contagem: a faixa da Contagem não mudou e a área do Estoque estava fora da janela.

**Achados:** A024, A043, A156

#### E-13 — Recuperação depois de uma queda ignora o que foi feito no Rebanho

**Onde:** `inventario/recuperacao.py:50`; `janela_principal.py:70-73` e `:332-337` (`_registrar_estado`); `inicio.py:87` e `:139`; manual, linha 36.

**O que acontece:** o marcador de recuperação só é atualizado por ações do Estoque. Depois de uma queda no meio de uma contagem às 14:20, a tela inicial diz que a última atividade foi às 08:10, não menciona a contagem em andamento, e o programa volta para o Estoque (se havia sessão aberta) ou para a aba Identificar; quem continua passando o bastão recebe "esse chip já está no animal nº…" e a leitura não entra na contagem. Sem sessão do Estoque, o quadro laranja prometido pelo manual não aparece. Nenhum dado se perde.

**O que mudar:** calcular a "última atividade" como o maior entre o marcador e `MAX(eventos_animal.criado_em)`, `MAX(contagem_itens.lido_em)` (ou chamar `recuperacao.registrar` nas gravações do Rebanho, com módulo, aba e id da contagem). Mostrar o quadro de recuperação também sem sessão do Estoque, citando a contagem aberta ("N contados de M"). Em `App.__init__`, não forçar o Estoque quando `config['modulo']` era "rebanho" e, havendo contagem aberta, selecionar a aba Contagem. Em `App.sair()`, chamar `aba_contagem._guardar_observacao()` antes de fechar o banco. Atualizar o manual.

**Conferência:** confirmado com queda simulada. Ressalva: a parte "a observação da contagem se perde" não ficou provada (o campo é salvo ao perder o foco e ao finalizar); o risco real é só fechar com o cursor ainda dentro do campo.

**Achados:** A221

### Aparência e uso

#### E-14 — Barra do bastão: mensagem longa faz sumir o botão Relatórios e corta "Banco de dados"

**Onde:** `janela_principal.py:204` (`_montar_barra_superior`).

**O que acontece:** com "Nenhum aparelho Bluetooth encontrado. Ligue o bastão e tente de novo." a linha pede 1198 px; mesmo na janela padrão (1100 px) o botão "📄 Relatórios" some e "📁 Banco de dados" fica cortado. Com "Conectado a ALLFLEX RS420-…" o Relatórios fica pela metade no tamanho mínimo.

**O que mudar:** empacotar primeiro os itens da direita e os dois botões do bastão, e por último o rótulo com `fill="x", expand=True, anchor="w"`. Opcional: texto curto na barra e mensagem completa no Monitor.

**Conferência:** confirmado por medição com janela escondida em 1040x640.

**Achados:** A059

#### E-15 — Nenhuma tabela pode ser usada só pelo teclado

**Onde:** `tema.py:54-78` (`criar_tabela`) e `:99-110`; `abas/cadastro.py:55`; `dialogos/cadastro_rapido.py:159`.

**O que acontece:** o Tab chega à tabela, mas as setas não marcam nenhuma linha antes de um primeiro clique. Tudo que depende de seleção (Abrir ficha, Apagar selecionado, Editar, Excluir, Abrir sessão, tirar um brinco da seleção em "Lidos fora") exige o mouse. Só a tabela do Cadastro abre a linha com Enter.

**O que mudar:** em `criar_tabela`, `tv.bind('<FocusIn>', ...)` que, se não houver `tv.focus()` e existirem linhas, faça `tv.focus(primeira)` e `tv.selection_set(primeira)`. Aceitar um parâmetro `ao_abrir` e ligar `<Double-1>`, `<Return>` e `<KP_Enter>` a ele em todas as tabelas. Em `preencher()`, quando o item em foco sumir, focar a primeira linha selecionada.

**Conferência:** confirmado no Tk real: a navegação por seta do ttk retorna sem fazer nada quando não há item em foco. Depois de um clique as setas funcionam.

**Achados:** A230

#### E-16 — Janelas auxiliares abrem em duplicata (Relatórios, Banco de dados, lidos fora, Escolha o bastão)

**Onde:** `dialogos/banco_dados.py:89`, `dialogos/relatorios.py:50`, `dialogos/lidos_fora.py:14`, `dialogos/escolher_bastao.py:7`; `janela_principal.py:368-375` (`_dispositivos_encontrados`); `inventario/conexao_ble.py:36-37` (`procurar`).

**O que acontece:** cada clique no botão abre outra cópia da janela, e cópias diferentes mostram dados diferentes (duas janelas Banco de dados com "Último backup" desatualizado, duas de lidos fora, duas de restauração). Clicar em "Procurar bastão" durante a busca automática roda duas buscas e abre duas janelas "Escolha o bastão".

**O que mudar:** guardar no `App` a janela aberta de cada tipo (como já é feito com `_win_debug`) e, se existir, só dar foco a ela. Para o bastão: `LeitorBLE.procurar` ignora novo pedido enquanto houver busca em curso, a janela de escolha é reaproveitada e o botão "Procurar bastão" fica desligado durante a busca.

**Conferência:** a parte do bastão está confirmada (dois eventos de lista abriram duas janelas; a busca simultânea vem só do código, sem Bluetooth real). A parte das outras janelas não foi verificada pelo verificador; ao redigir, o código foi lido e as quatro funções `abrir` criam uma janela nova a cada chamada, sem guardar referência.

**Achados:** A179, A166

---

## Baixa

### Restauração, sessões e relatórios

| Cód. | Onde | O que acontece | O que mudar | Conferência | Achados |
|---|---|---|---|---|---|
| E-17 | `dialogos/banco_dados.py:61-70` | Se a restauração falha (disco cheio, por exemplo), a mensagem diz "O banco atual não foi alterado", mas a sessão aberta já foi encerrada e a tela continua mostrando "Sessão aberta"; a leitura seguinte abre outra sessão. Se a falha vier depois da cópia, o conteúdo já foi trocado e a mensagem é falsa. | Encerrar a sessão só depois de a cópia de segurança dar certo (mover as linhas 61-63). Separar os dois `try`: falha em `app.db.backup` mantém a mensagem atual; falha em `app.db.restaurar` verifica, atualiza as telas e informa onde está a cópia do banco anterior. No `except`, chamar `app.atualizar_tudo()` e `app._registrar_estado()`. | Confirmado, reproduzido forçando erro na cópia de segurança e em `aplicar_esquema`. A alegação de "banco sobrescrito pela metade" não procede (a cópia do SQLite é desfeita se falhar). Um verificador sugeriu média; ficou baixa por depender de falha rara e nada se perder. | A098, A160, A178 |
| E-18 | `dialogos/relatorios.py:94` | "Relatório da sessão atual / última" gera o relatório de uma conferência antiga: depois de finalizar a conferência nº 2 e uma Entrada nº 3, sai o da nº 2. | `sid = app.sessao_id or (app.sessoes_do_uso or [None])[-1]`; se vazio, a mais recente de `db.listar_sessoes()`. Não usar `aba_conferencia.sessao_id`. Se possível, mostrar no botão a sessão que será usada. | Confirmado com janela escondida. | A051, A173 |
| E-19 | `dialogos/cadastro_rapido.py:347` | Com a janela Digitar aberta, trocar de modo encerra a sessão; Cmd+Z na janela ainda apaga a leitura da sessão encerrada (com relatório já emitido) e tira o brinco do cadastro. | Guardar `sessao_id` em cada registro e, em `apagar()`, recusar com aviso quando for de sessão já finalizada; ou esvaziar a lista em `_encerrar_sessao`. Ajustar o comentário de `inventario/esquema.py:7` e `docs/ARQUITETURA.md:144`. | Confirmado com janela escondida. | A053 |
| E-20 | `janela_principal.py:568`, `:583`, `:607` | Trocar de modo, "Nova sessão" ou abrir outra sessão encerram uma conferência sem mostrar o resultado nem a janela de lidos fora; só "Finalizar sessão" faz isso. | Extrair de `finalizar_sessao` um único caminho de "encerrar com fechamento da conferência" e usá-lo nos quatro lugares, ou perguntar antes de trocar de modo com conferência aberta. | Não verificado pelo verificador; o código lido ao redigir confirma que só `finalizar_sessao` (linhas 600-603) abre a aba e a janela. | A181 |
| E-21 | `janela_principal.py:581` | Em "Nova sessão", cancelar a segunda pergunta (Local) cria a sessão mesmo assim. | Tratar `None` como desistência (`return`), ou juntar nome e local numa janela só. | Não verificado pelo verificador; o código lido confirma (`askstring(...) or ""`). | A185 |
| E-22 | `janela_principal.py:509-511` | Inserção em lote em modo Saída de brincos que não existem: a janela mostra amarelo "0 removidos", mas a faixa principal fica verde "Lote de 100" com som de sucesso. | Em `registrar_lote`, calcular quantos tiveram efeito e usar cor, som e texto iguais aos da janela. | Não verificado pelo verificador; o código lido confirma que cor e som são fixos. | A193 |
| E-23 | `janela_principal.py:461`; `rebanho/modulo.py:62` | Depois de uma falha ao gravar, a tela manda "Leia o brinco de novo", mas a releitura em menos de 1,5 s é descartada como repetição. | Em `registrar_tag`, repor `self._ultimo_evento = ("", 0.0)` quando a gravação falhar (ou só gravá-lo depois do sucesso). O mesmo em `ModuloRebanho.leitura_do_bastao`. | Confirmado por ensaio. | A155 |
| E-24 | `dialogos/banco_dados.py:105-107` e `:136-145` | "Verificar integridade agora" atualiza só o texto da janela; ao reabri-la volta a verificação antiga. Depois de restaurar, tamanho e totais continuam os do banco anterior. | `verificar_agora` chama `app.verificar_integridade()` e mostra `app.ultima_verificacao`; transformar o bloco de totais numa função chamada também depois da restauração. Corrigir o texto "é gerado ao fim de cada sessão". | Não verificado pelo verificador; o código lido confirma a primeira parte. | A191 |
| E-25 | `janela_principal.py:695-703` | Os avisos da abertura ("o banco mudou desde o último fechamento", "Banco com problemas") vão para a faixa do Estoque, invisível quando o programa abre no Rebanho. | Mostrar num lugar comum aos dois módulos (barra superior) ou repetir na faixa da aba visível; para "Banco com problemas", usar também `messagebox.showerror`. | Confirmado pelo código e por ensaio (o texto do aviso em si não foi reproduzido). A tela inicial já mostra o ⚠. | A223 |

### Arquivo de configuração, disco e encerramento

| Cód. | Onde | O que acontece | O que mudar | Conferência | Achados |
|---|---|---|---|---|---|
| E-26 | `janela_principal.py:252`; `inventario/estoque.py` (`_aplicar_leitura`) | `config.json` com `"motivo_saida": "aplicado"`: em Saída a tela diz "REMOVIDO do estoque" e o brinco continua no estoque; com valor desconhecido, toda leitura dá erro. | Usar o valor só se estiver em `estoque.MOTIVOS_SAIDA` (senão "removido"); em `_aplicar_leitura`, levantar erro se o motivo não for válido. | Confirmado por execução. Só com arquivo editado à mão. | A054 |
| E-27 | `janela_principal.py:210-211`, `:241-245`; `abas/leituras.py:43`; `inicio.py:149-175`; `inventario/configuracao.py:28-46` | `config.json` com valor de tipo errado (`"modo": "inventario"`, `"som": "sim"`, `"entrada_local": null`) impede o programa de abrir, a cada tentativa. | Em `Configuracao.__init__`, normalizar por uma tabela chave → (tipo, valores aceitos); valor inválido volta ao padrão com aviso no log. | Confirmado por execução de cada caso. Só com arquivo editado à mão ou danificado. | A210 |
| E-28 | `dialogos/cadastro_rapido.py:403-408`; `janela_principal.py:357-360`; `inventario/configuracao.py:48-50` | Disco cheio ao salvar a configuração: Esc não fecha a janela Digitar brincos e o bastão não conecta. | `Configuracao.salvar()` captura `OSError`, registra no log e devolve `False`. | Confirmado por ensaio. | A163 |
| E-29 | `janela_principal.py:798` e `:832-840`; `inicio.py:78` e `:230-236` | Pasta de dados sem permissão de escrita: o programa some sem abrir janela nem aviso. Erro de permissão ou disco cheio na abertura do banco é apresentado como "banco danificado, restaure um backup". | Em `main()`, envolver `_travar_instancia()` e `ativar_registro_de_travamentos()` em `try/except OSError` com `messagebox.showerror` (pasta e motivo). Na tela inicial, só oferecer restauração para banco danificado. | Confirmado por ensaio e pelo código. | A167 |
| E-30 | `janela_principal.py:818-828` | Pedido de encerramento do sistema com um diálogo aberto: o programa fecha certo, mas a função que abriu o diálogo continua e dá erro com o banco já fechado. | `self._fechado = True` em `_finalizar_processo`; em `_erro_interface`, se fechado, só registrar no log; nos pontos que continuam depois de um diálogo, retornar se fechado. | Confirmado por ensaio com SIGTERM. Sem perda de dados. | A157 |
| E-31 | `janela_principal.py:818-821` e `:747` | Pedido de encerramento que chega durante uma pergunta do fechamento manual respondida com "Não" é esquecido; o Mac acaba matando o programa sem selo. | Em `conferir()`, depois de `sair(silencioso=True)`, reagendar `root.after(intervalo_ms, conferir)` se a janela ainda existir. | Confirmado por ensaio. | A158 |

### Teclado e foco

| Cód. | Onde | O que acontece | O que mudar | Conferência | Achados |
|---|---|---|---|---|---|
| E-32 | `dialogos/editar_brinco.py:137`; `inicio.py:178`; `dialogos/escolher_bastao.py`; `dialogos/debug.py` | O Enter do teclado numérico não vale em "Salvar (Enter)" nem em "Começar (Enter)"; a janela "Escolha o bastão" não tem Enter nem Esc; a de debug não fecha com Esc. | Ligar `<KP_Enter>` onde houver `<Return>` e `<Return>`/`<KP_Enter>`/`<Escape>` em `escolher_bastao`, por uma função utilitária única. | Confirmado com janela escondida (ligações vazias). Não testado em teclado físico. | A188 |
| E-33 | `janela_principal.py:165-166`; `abas/cadastro.py:55`; `rebanho/contagem.py:114-120` | Cmd+1/Cmd+2 não valem com a janela Digitar brincos em foco; Enter numérico não abre a edição na tabela do Cadastro; Enter não inicia a contagem. | `<KP_Enter>` em `cadastro.py:55`; ligar Cmd+1/Cmd+2 também na janela Digitar; opcional: Enter nos campos do cabeçalho da Contagem chama `iniciar`. | Confirmado em execução. | A242 |
| E-34 | `dialogos/cadastro_rapido.py:163` e `:377-383` | Na janela Digitar, depois de clicar numa linha da lista, Cmd+Z não apaga e escreve "Z" no campo do número. | Em `_tecla_na_lista`, devolver `None` quando houver Command (0x8) ou Control (0x4); ligar os atalhos de desfazer também em `self.tv`. | Plausível: o método foi chamado com a tecla simulada e escreveu "Z"; falta ver com teclado real. | A233 |
| E-35 | `dialogos/editar_brinco.py:93-96`; `dialogos/lidos_fora.py:70` e `:92` | Fechar a ficha aberta pela janela de lidos fora manda o foco para a tela principal: Esc não fecha mais a janela e F3 abre Digitar brincos por trás. | Guardar o pai em `_montar`; em `fechar()`, devolver o foco ao pai se ele ainda existir. Fazer `lidos_fora` marcar/desmarcar `app.dialogo_aberto` (ou um contador). Combinar com E-07. | Confirmado pelo código. | A234 |
| E-36 | `janela_principal.py:427-446`, `:467`, `:500`; `rebanho/identificar.py:224` | Uma leitura do bastão tira o cursor de quem está digitando o lote: o brinco é gravado com o lote pela metade e o resto do texto cai em outro campo. | No Estoque, se o foco estiver em `cb_ent_lote`/`cb_ent_local`, usar o lote salvo na configuração e não abrir a janela. No Rebanho, só mover o foco para o número se o cursor não estiver num campo da faixa de dados. | Confirmado pelo código; sem ensaio com digitação simultânea. | A235 |
| E-37 | `dialogos/cadastro_rapido.py:101`, `:103`, `:137`, `:140`, `:151`, `:152`, `:159` | Em "Inserir brincos", Lote e Local não são alcançáveis pelo teclado (o Tab não sai do campo do número), embora o manual diga "só com o teclado". | Com `sessao=False`, deixar `cb_lote` e `cb_local` com foco normal e Enter voltando ao número; permitir Tab até a lista. Ou ajustar o manual (linhas 229 e 245). | Confirmado em execução. | A239 |

### Textos cortados e aparência

| Cód. | Onde | O que acontece | O que mudar | Conferência | Achados |
|---|---|---|---|---|---|
| E-38 | `painel.py:25-26`; `janela_principal.py:123`, `:634-635`, `:704-705` | A faixa de resumo tem uma linha só e corta o fim das mensagens (aviso de selo diferente pede 899 px, sessão retomada 687 px, para cerca de 640 disponíveis). O rótulo "Sessão aberta: …" espreme o botão Retomar. | `wraplength` ajustado em `<Configure>` (duas linhas) ou textos mais curtos; avisos de selo e de banco com problemas em lugar próprio. Na linha da sessão, empacotar os botões antes do rótulo, com `fill="x", expand=True` no rótulo. | Confirmado por medição (três verificações). | A065, A182 |
| E-39 | `dialogos/lidos_fora.py:22` | O botão "Deixar como está" aparece cortado ("Deixar c"): os quatro botões pedem 892 px e a janela oferece 832. | `geometry('940x520')` com `minsize`, ou rótulos mais curtos. | Confirmado por medição. | A063 |
| E-40 | `janela_principal.py:239` | Modo Entrada: o campo "local" fica cortado e "(opcional)" some (a linha pede 1140 px). | Encurtar o texto ("Novos entram no lote:") ou pôr as opções do modo numa segunda linha. | Confirmado por medição. | A064 |
| E-41 | `abas/cadastro.py:89` | Com vários brincos selecionados, "Excluir N selecionados" cresce e "Importar CSV" vira "Importa" no tamanho mínimo. | Largura fixa no botão Excluir ou manter o texto "Excluir". | Confirmado por medição. | A066 |
| E-42 | `tema.py:64-66` | As tabelas cortam Lote, Local, Fazenda e Pasto ("Compra Allflex 11/2026" vira "Compra All"); lotes parecidos ficam iguais. | `stretch=False` nas colunas curtas (Nº visual, Leituras, Sexo, Animal) e mais largura inicial em Lote/Local/Fazenda; em Leituras, só a hora em Primeira/Última. | Confirmado por medição. | A069 |
| E-43 | `tema.py:45`; `janela_principal.py:125`, `:289`, `:592`; `abas/leituras.py:46-48`; `abas/conferencia.py:40`; `dialogos/banco_dados.py:195-197` | Botões desligados quase não se distinguem dos ligados; e "Finalizar sessão", "Cadastrar / editar o último brinco (F2)", "Exportar planilha", "Lidos fora do estoque…" e "Abrir pasta de backup" ficam ligados sem fazer nada. | `st.map("TButton", foreground=[("disabled", COR_DISCRETA)])` em `aplicar_estilos()`; ligar/desligar esses botões em `_atualizar_rotulo_sessao`/`atualizar_tudo`, ou avisar na faixa por que não há o que fazer. | Confirmado com janela escondida (três verificações). | A076, A192 |
| E-44 | `dialogos/editar_brinco.py:78-79` | Na ficha de um brinco que está num animal, a Situação aparece travada sem explicação. | Rótulo abaixo do campo: "Está no animal nº X (fazenda Y). A situação só muda pelo módulo Rebanho." (`R.animal_do_brinco`). | Confirmado pelo código. | A079 |
| E-45 | `dialogos/editar_brinco.py:61-70` | A ficha de um brinco visual ainda não cadastrado abre com "Nº visual" em branco e bloqueado. | Quando a tag for visual, preencher com `ID.decompor_visual(tag)[1]` antes de travar, e mostrar a identificação no título. | Não verificado pelo verificador; o código lido confirma (só preenche `if b`). | A187 |
| E-46 | `dialogos/editar_brinco.py:15` e `:101-118`; `abas/cadastro.py:95`; `testes/test_interface.py:190` e `:497`; `docs/TESTES.md:98` | A tela "Cadastrar brinco" em branco existe no código, mas nenhum botão chega a ela; cadastrar um brinco com descrição exige "Inserir brincos" e depois "Editar". | Decidir (ver "Depende de decisão"): repor um botão "Novo brinco…" na aba Cadastro ou remover o ramo, os dois testes e os textos. Renomear o botão F2 para "Editar o último brinco lido (F2)" se for só isso. | Confirmado por busca no código (três verificações). | A080, A190 |
| E-47 | `inicio.py:128-147`; `janela_principal.py:77` e `:318` | Na tela inicial dá para escolher o modo e manter "Continuar a sessão aberta"; a escolha é ignorada sem aviso. A janela também alarga com mensagem longa. | Desligar os botões de modo quando a sessão for retomada/continuada (religar ao desmarcar); `wraplength=520` nos rótulos das etapas. | Confirmado pelo código; a largura de 761 px não foi medida de novo. | A082, A183 |
| E-48 | `dialogos/cadastro_rapido.py:165-166` e `:192`; `rebanho/identificar.py:84-85` e `:210-211` | Dicas que não acompanham o estado: "setas trocam a cor" com o tipo chip; "Enter segue para a marca de fogo" com a marca desligada; "abra a ficha na aba Animais" havendo botão na tela. | Atualizar os textos em `definir_tipo()` e no comando da caixa de marcação; abrir a ficha do dono do chip por botão na própria tela; remover a variável sem uso. | Confirmado pelo código. | A084 |
| E-49 | `dialogos/banco_dados.py:105-107`; `inicio.py:118-119`; `dialogos/relatorios.py:61-64` e `:107-110`; `rebanho/contagem.py:255` | Banco de dados, Relatórios e tela inicial não citam animais, fazendas nem contagens; com as duas opções de relatório desmarcadas, o relatório da contagem é gerado assim mesmo. | Criar a opção "Oferecer relatório ao finalizar cada contagem" (respeitada em `AbaContagem.finalizar`), botão "Relatório da última contagem" e incluir o Rebanho nos resumos. | Confirmado pelo código. | A081 |

### Textos, documentação e modo debug

| Cód. | Onde | O que acontece | O que mudar | Conferência | Achados |
|---|---|---|---|---|---|
| E-50 | `janela_principal.py:738`; `dialogos/banco_dados.py:58`; manual, linhas 270, 280, 292, 296 e 318; `docs/INTEGRIDADE_E_RECUPERACAO.md:106` | Mensagens citam a pasta "dados/", que não existe no aplicativo instalado (os dados ficam em Application Support). | Montar os textos com `caminhos.ARQ_LOG` e `os.path.dirname(app.db.caminho)`; passar `parent=self.root` na caixa de erro; no manual, explicar os dois locais. | Confirmado pelo código (quatro verificações). A cópia é feita no lugar certo; só o texto engana. | A119, A169, A186 |
| E-51 | `abas/cadastro.py:135`; `inventario/planilhas.py:75-80` | O aviso da importação diz "ignorada por não ter um número de 15 dígitos" quando o problema é a cor fora da lista. | Texto: "… linha(s) ignorada(s): sem chip de 15 dígitos e sem número + cor da lista (brinco visual)". Considerar aceitar planilha sem coluna de chip quando houver número e cor. | Confirmado por ensaio com CSV. | A123 |
| E-52 | `dialogos/debug.py:101-102` | Com sessão aberta, a janela de debug gera sozinha cerca de 7 registros de SQL por segundo e empurra para fora o histórico útil. | Em `atualizar_estado()`, só consultar o banco quando `app.sessao_id` mudar. | Confirmado por ensaio (23 registros em 3 s). | A164 |
| E-53 | `dialogos/debug.py:117-123` | O que é registrado durante a "Pausa" não aparece depois de tirar a pausa; e um erro em `atualizar_estado()` para a janela para sempre. | Só avançar `estado["ultimo"]` fora da pausa; envolver o corpo de `laco()` em `try/finally` para sempre reagendar. | Confirmado por ensaio. | A165, A189 |

---

## Refutados

Nenhum achado desta parte foi refutado. Duas alegações parciais não se sustentaram e foram retiradas das descrições acima: em E-17, a de que o banco poderia ficar "sobrescrito pela metade" (a cópia do SQLite é desfeita se falhar no meio); em E-13, a de que a observação da contagem se perde em qualquer fechamento (não ficou provada).

---

## Depende de decisão

- **E-01 (restaurar backup):** recusar a restauração enquanto houver janela de digitação ou ficha aberta (mais simples e seguro) ou fechar essas janelas automaticamente e seguir. Em qualquer caso as listas de desfazer do Rebanho precisam ser zeradas.
- **E-06 (topo da janela Digitar):** a gravidade alta é a do auditor e não passou por verificação; o dono pode tratá-la como média. Decidir também se a troca de modo deve fechar a janela Digitar em vez de só atualizar o topo.
- **E-08 (F2):** (a) só corrigir o texto da faixa e avisar quando a ficha for recusada; ou (b) permitir a ficha por cima da janela Digitar e dar outra tecla para "trocar o tipo", deixando F2 com um único significado. A opção (b) exige separar as marcas "ficha aberta" e "janela Digitar aberta" e mudar o manual.
- **E-09 (brincos em animais na janela de lidos fora):** tirar esses brincos da lista (com uma linha informando quantos são) ou mostrá-los em linha só informativa. Decidir também se a leitura deles na conferência continua vermelha com som de erro.
- **E-10 (aba Conferência):** uma conferência já encerrada deve ficar congelada como estava ao finalizar, ou continuar sendo recalculada contra o estoque de agora (com aviso)?
- **E-11 (Sessões anteriores):** o que o duplo clique deve fazer (só ver, ou reabrir com confirmação) e se a data de fim original deve ser preservada.
- **E-13 (recuperação com o Rebanho):** voltar sempre ao módulo em que o usuário estava, mesmo havendo sessão do Estoque aberta, ou manter o Estoque e apenas avisar da contagem em andamento.
- **E-19 (apagar leitura de sessão encerrada):** recusar com aviso ou esvaziar a lista da janela quando a sessão termina.
- **E-20 (conferência encerrada por troca de modo):** mostrar o resultado sempre, ou perguntar antes de trocar de modo.
- **E-37 (Lote e Local pelo teclado):** mudar a janela ou só corrigir o manual.
- **E-46 (tela "Cadastrar brinco" em branco):** repor o botão "Novo brinco…" ou remover o código e os testes.
- **E-49 (Rebanho nos resumos e relatórios):** criar ou não a opção e o botão de relatório de contagem.
