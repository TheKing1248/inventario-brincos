# Parte 1 — Backend (dados e regras)

Auditoria da versão 2.1.0. Esta parte trata do que o programa grava e calcula: banco de dados, backup e restauração, regras do Estoque e do Rebanho, importação de planilhas, relatórios e a conexão com o bastão.

Os 73 achados desta camada, depois de juntar os repetidos, viram **54 modificações**: **1 crítica**, **5 altas**, **24 médias** e **24 baixas**. Nenhum achado foi refutado por inteiro. Das 54, 51 foram confirmadas (quase todas reproduzidas em banco temporário) e 3 ficaram como plausíveis (B-12, B-42 e uma parte da B-19), por dependerem de algo que não pôde ser testado (desligar o Mac, desligar o Bluetooth, abrir no Excel).

Como ler: **Onde** aponta arquivo e linha; **Conferência** diz como o defeito foi comprovado; **Achados** são os números do arquivo `auditoria/achados.json`. Caminhos são relativos à raiz do projeto.

A ordem sugerida de correção é a ordem do documento. B-01 e B-03 são correções pequenas com efeito grande.

---

## Crítica

### Backup e restauração

#### B-01 — Nenhum backup feito antes da versão 2.1.0 pode ser restaurado

**Onde:** `inventario/armazenamento/integridade.py:53-106` (verificar_consistencia); chamadores em `inventario/armazenamento/banco.py:42` e `:350` e `inventario/interface/dialogos/banco_dados.py:50`.

**O que acontece:** antes de restaurar, o programa verifica o arquivo de backup com consultas às tabelas do Rebanho e da Contagem. Um backup da 1.x não tem essas tabelas (erro "no such table: animal_brincos"); um da 2.0.0 não tem as de contagem ("no such table: contagem_itens"). A restauração é abortada com um erro técnico, tanto em Banco de dados → Restaurar backup quanto na tela inicial quando o banco não abre. A cópia `inventario.db.antes-do-rebanho`, que o próprio programa guarda, também não restaura. Um arquivo vazio ou de outro programa dá "no such table: brincos" em vez de "não é um backup válido".

**O que mudar:**
1. Em `verificar_consistencia`, ler as tabelas existentes (`sqlite_master`) e as colunas de `brincos` (`PRAGMA table_info`) e só executar cada regra quando as tabelas/colunas que ela usa existirem; proteger também a consulta final de sessões abertas. Se faltar `brincos`, `sessoes` ou `leituras`, devolver um problema de estrutura legível ("o arquivo não é um banco do Inventário de Brincos").
2. Em `integridade.verificar`, capturar `sqlite3.DatabaseError` vindo de `verificar_consistencia` e devolvê-lo como problema de estrutura, em vez de deixar a exceção subir.
3. Em `banco_dados.restaurar_backup`, pôr a chamada da linha 50 dentro do `try`, com mensagem clara.
4. Testes novos: restaurar, pelos três caminhos (`Banco.restaurar`, `substituir_por_backup`, `restaurar_backup`), um banco com o esquema da 1.6.1 (três tabelas), um da 2.0.0 (sem contagens), um sem a coluna `tipo` e a cópia `.antes-do-rebanho`; conferir que as tabelas novas nascem vazias e a verificação fica ok.
5. Corrigir a promessa em `docs/INTEGRIDADE_E_RECUPERACAO.md:98`, `docs/ARQUITETURA.md:162` e `docs/REBANHO.md:139` só se o comportamento não for corrigido.

**Conferência:** confirmado por três revisores e três verificadores, com bancos criados pelo esquema real da 1.6.1 (`git show 3134bb9`) e da 2.0.0. Refiz o teste ao escrever este relatório: `verificar_arquivo` e `Banco.restaurar` sobre um banco só com brincos/sessoes/leituras levantam `OperationalError: no such table: animal_brincos`. Abrir o mesmo arquivo direto com o programa funciona e migra, ou seja, o arquivo é bom; só a restauração falha. Sobre a gravidade: um verificador manteve crítica e dois puseram alta (nada é destruído e existe contorno manual, copiar o arquivo para o lugar do `inventario.db`). Mantive crítica porque todos os backups que o dono tem hoje são anteriores à 2.1.0 e, na tela inicial com banco ilegível, não sobra saída pela interface.

**Achados:** A034, A085, A137

---

## Alta

### Backup e restauração

#### B-02 — Banco corrompido que ainda abre não consegue ser restaurado pelo programa

**Onde:** `inventario/interface/dialogos/banco_dados.py:65-66`; `inventario/armazenamento/banco.py:322-326` (Banco.backup); `inventario/interface/inicio.py:77` e `:168-171`.

**O que acontece:** a restauração começa guardando uma cópia do banco atual em `antes_de_restaurar`. Se o banco atual está corrompido (o caso em que mais se precisa restaurar), essa cópia herda o defeito, é descartada e a restauração inteira é cancelada com "O banco atual não foi alterado". A tela inicial só oferece "Restaurar um backup" quando o banco nem abre; com defeito em páginas de dados ele abre, e o usuário é mandado para uma janela onde a restauração não funciona.

**O que mudar:** na restauração, quando `Banco.backup` falhar por defeito de estrutura, guardar o banco atual por cópia bruta dos arquivos (`.db`, `-wal`, `-shm`, depois de tentar `wal_checkpoint`), ou dar a `Banco.backup` um parâmetro `exigir_integro=False` que mantém a cópia mesmo com defeito. Se nem a cópia bruta for possível, perguntar se o usuário quer restaurar assim mesmo. Na tela inicial, oferecer "Restaurar um backup" também quando `verificacao['estrutura']` não estiver vazia.

**Conferência:** confirmado. Banco de 3000 brincos com 600 bytes de uma página sobrescritos: abriu, a verificação acusou defeito, `backup()` levantou "A cópia do backup saiu com defeito de estrutura e foi descartada" e a pasta ficou vazia. Chamando `db.restaurar(backup_bom)` direto, o banco voltou a ficar íntegro; só a cópia de segurança obrigatória impede o conserto.

**Achados:** A086

### Desempenho

#### B-03 — Cada leitura do bastão fica mais lenta conforme o histórico cresce, até travar a tela

**Onde:** `inventario/armazenamento/esquema.py:52` (falta de índice); `inventario/armazenamento/banco.py:160-169` e `:278`; `inventario/interface/janela_principal.py:265-273` e `:473`.

**O que acontece:** a cada leitura o programa redesenha as cinco abas do Estoque. A aba Cadastro procura, para cada brinco, a data da última leitura, e sem índice por brinco isso varre todas as leituras já gravadas. Medido: com 6000 brincos, 0,7 s por leitura numa sessão de 2000 leituras e 1,65 s com 5000; com 5000 brincos e 40000 leituras no histórico, abrir a aba Cadastro leva de 13 a 27 s. A janela para de responder e o bipe de cada brinco atrasa.

**O que mudar:**
1. (resolve quase tudo, uma linha) acrescentar ao `ESQUEMA`: `CREATE INDEX IF NOT EXISTS ix_leituras_tag ON leituras(tag, lido_em);`. Por estar no script do esquema, entra sozinho nos bancos existentes na próxima abertura. Atualizar a lista de índices em `docs/ARQUITETURA.md`.
2. Em `registrar_tag`/`registrar_lote`, atualizar só o rótulo da sessão, o painel e a aba visível; marcar as outras como pendentes e atualizá-las ao serem selecionadas (`<<NotebookTabChanged>>`).
3. Em `_processar_fila`, tratar um número limitado de eventos por rodada (por exemplo 20) antes de devolver o controle à tela.

**Conferência:** confirmado por dois verificadores, com medições. Com o índice, `listar_brincos` caiu de 1514 ms para 13 ms num teste e de 13 s para 0,012 s no outro. Não há perda de dados (a fila guarda as leituras).

**Achados:** A151, A089

### Rebanho — identificação e contagem

#### B-04 — Chip lido como "sem animal" e identificado durante a contagem continua errado no balanço

**Onde:** `inventario/contagem.py:164-181` (registrar_chip), `:118-136` (faltando/resumo), `:139-161` (registrar_animal).

**O que acontece:** na contagem, o bastão lê um chip ainda não cadastrado ("CHIP SEM ANIMAL"); o usuário vai à aba Identificar e cadastra o animal. Sem reler o chip, o animal recém-criado aparece como FALTANDO, embora tenha sido lido. Relendo, ele passa a contado, mas o registro "sem animal" antigo permanece e o total "sem animal" sai inflado no placar e no relatório final.

**O que mudar:** em `registrar_animal`, ao gravar o item de um animal, apagar ou converter o item `sem_animal` da mesma contagem cujo chip é hoje um brinco ativo desse animal. Em `resumo`/`faltando` da contagem aberta e em `finalizar`, reconciliar os itens `sem_animal` cujo chip passou a pertencer a um animal: converter em leitura do animal (com resultado conforme fazenda/lote) e criar o evento de contagem, para não exigir releitura. Acrescentar teste.

**Conferência:** confirmado em banco temporário: após identificar, `{'esperados': 2, 'contados': 0, 'faltando': 2, 'sem_animal': 1}`; relendo, ficam dois itens para o mesmo chip e o final sai com `sem_animal: 1`. É o fluxo natural de quem ainda está cadastrando o rebanho.

**Achados:** A002

#### B-05 — Marca de fogo com espaço, hífen, ponto, barra ou acento não é encontrada, e "AB 12" acha o animal "AB12"

**Onde:** `inventario/rebanho.py:351-361` (achar_animais); gravação da marca em `:185`/`:196` e `:256`/`:261`; `inventario/identificacao.py:27-29`.

**O que acontece:** o texto digitado nas abas Transferir e Contagem é limpo (sem espaços, pontos, traços, barras; em maiúsculas), mas a marca gravada é comparada como está. Marcas como "JB 12", "J-7" ou "X.1" nunca são achadas; digitar "AB 12" conta ou transfere o animal de marca "AB12", que é outro. Marca com ç/ã digitada em minúsculas pela ficha também nunca é achada. Animal identificado só pela marca fica como faltando no balanço.

**O que mudar:** comparar os dois lados com a mesma regra. Registrar na conexão (`con.create_function`, em `Banco.__init__`) uma função SQL que aplique `ID.normalizar_numero` e usar `normalizar(a.marca_fogo)=?` em `achar_animais`; isso faz as marcas já gravadas serem achadas sem migração e resolve também os acentos, que o `UPPER` do SQLite não converte. Gravar a marca em maiúsculas (feito em Python) em `identificar_animal` e `corrigir_animal` e forçar maiúsculas no campo da ficha. Quando "AB 12" e "AB12" existirem, devolver os dois, para a tela tratar como ambiguidade (ver B-26). Acrescentar teste.

**Conferência:** confirmado por dois verificadores: `achar 'AB 12' -> [(6, 'AB12')]`, `'J-7' -> []`, `'JB 12' -> []`, `'ÇZ 9' -> []`. Os dois achados propõem consertos diferentes (função registrada x cadeia de `REPLACE` no SQL). Abri `achar_animais`: a cadeia de `REPLACE` resolve os separadores, mas não os acentos, porque continuaria dependendo do `UPPER` do SQLite; por isso recomendo a função registrada, que o projeto já usa em `integridade.py:57`.

**Achados:** A004, A019

#### B-06 — Erro de identificação descoberto depois de fechar o programa não tem conserto

**Onde:** `inventario/interface/rebanho/identificar.py:32-34` e `:289-306`; `inventario/rebanho.py:230-249` (desfazer_identificacao); `inventario/interface/rebanho/ficha.py`.

**O que acontece:** o único jeito de apagar um animal gravado errado é o "Apagar último (Cmd+Z)" da aba Identificar, que depende de uma lista guardada só na memória. Ao fechar o programa (ou numa queda) a lista some. Depois disso nenhuma tela apaga o animal nem tira ou troca o brinco dele: a ficha não edita chip nem brinco, o Cadastro recusa excluir, e os modos Entrada e Saída respondem "ESTÁ NUM ANIMAL". O animal errado e os brincos ficam presos; a mensagem da tela manda abrir a ficha, que não resolve.

**O que mudar:**
1. Gravar a origem de cada brinco numa coluna nova de `animal_brincos` (por exemplo `origem` = 'novo' ou 'estoque') em `identificar_animal`, e fazer `desfazer_identificacao(banco, animal_id)` ler tudo do banco, sem depender do dicionário em memória. Não deduzir a origem comparando datas de criação (os horários podem diferir em 1 s).
2. Criar em `rebanho.py` a operação "retirar/trocar brinco": preenche `retirado_em` e `motivo` (as colunas já existem e nunca são gravadas), devolve o brinco ao estoque ou marca como perdido e gera evento na linha do tempo.
3. Pôr na ficha do animal os botões "Apagar este animal (sem histórico)" e "Retirar/trocar brinco".
4. Trocar a mensagem "Abra a ficha dele na aba Animais" por uma que diga o que a ficha permite.
5. Enquanto isso não existir, avisar em `docs/REBANHO.md` e no manual que o desfazer só vale com o programa aberto.

**Conferência:** confirmado em banco temporário, com queda simulada e reabertura: lista vazia, Cmd+Z sem efeito, excluir o brinco devolve 0, pedir situação "ativo" mantém "aplicado", reusar o número dá "já está no animal". Busca por `retirado_em` em `inventario/` só acha leituras, nenhuma gravação.

**Achados:** A220

---

## Média

### Backup, restauração e versões do banco

#### B-07 — Na tela inicial, escolher o próprio inventario.db como "backup" congela o programa e deixa o banco com 0 byte

**Onde:** `inventario/armazenamento/banco.py:36-58` (substituir_por_backup); `inventario/interface/inicio.py:245`.

**O que acontece:** quando a abertura do banco falha por outro motivo que não corrupção (banco travado por outro programa, disco cheio, permissão), a tela inicial oferece "Restaurar um backup…" e abre o seletor na própria pasta de dados. Se o usuário escolher `inventario.db`, a janela trava para sempre; o banco verdadeiro vai para `banco_com_defeito_<data>/` e no lugar fica um arquivo vazio. Na abertura seguinte aparece um inventário vazio, sem aviso.

**O que mudar:** no início de `substituir_por_backup`, recusar quando `origem` e `caminho_banco` forem o mesmo arquivo (`os.path.samefile`, com `abspath` como reserva), com a mesma mensagem de `banco_dados.py:48`. Copiar o backup para um arquivo temporário na mesma pasta e só então mover os antigos e trocar com `os.replace`, para nunca deixar o lugar do banco vazio. Em `inicio.py`, abrir o seletor na pasta de backup ou em `antes_de_restaurar`.

**Conferência:** confirmado em subprocesso: a chamada não terminou em 15 s; sobraram `inventario.db` com 0 byte e a pasta `banco_com_defeito_*` com o banco verdadeiro. Os dados não se perdem, mas ficam fora do lugar.

**Achados:** A087

#### B-08 — O banco não registra versão: uma versão antiga do programa abre banco mais novo e estraga os vínculos do Rebanho

**Onde:** `inventario/armazenamento/esquema.py:139-146` (aplicar_esquema); `inventario/armazenamento/banco.py` (Banco.__init__).

**O que acontece:** nada impede abrir com um programa antigo um banco gravado por versão mais nova. Com a 1.6.1 sobre banco da 2.x: a tela inicial acusa "brincos com situação inválida" e recomenda restaurar backup; uma leitura em Entrada devolve ao estoque um brinco que está num animal; a exclusão apaga brinco aplicado. De volta à 2.1.0, o banco está inconsistente. O mesmo risco existirá entre a 2.1.0 e uma futura 2.2.

**O que mudar:** gravar `PRAGMA user_version` (versão do esquema) ao fim de `aplicar_esquema`. Em `Banco.__init__`, antes de qualquer `CREATE`/`ALTER`, recusar a abertura se `user_version` for maior que a suportada, com mensagem própria na tela inicial ("Este banco foi gravado por uma versão mais nova; abra com ela") e sem oferecer "Restaurar um backup". Documentar em `docs/VERSOES_E_EMPACOTAMENTO.md` que voltar para a 1.x exige usar o banco daquela época, porque as versões já distribuídas não têm a trava.

**Conferência:** confirmado com o código da 1.6.1 extraído do histórico e banco temporário: Entrada → "readicionado", `excluir_brincos` apagou brinco aplicado; de volta à 2.1.0, "3 brinco(s) que estão num animal mas não constam como aplicados". Com a 2.0.0 sobre banco da 2.1.0 não houve dano. Exige reabrir de propósito uma versão antiga.

**Achados:** A206

#### B-09 — Trabalho no Rebanho nunca dispara verificação, selo nem backup

**Onde:** `inventario/interface/rebanho/contagem.py:238-262` (AbaContagem.finalizar); `inventario/interface/janela_principal.py:646`, `:752-754`.

**O que acontece:** a verificação de integridade e o selo só rodam ao abrir, ao finalizar sessão do Estoque e ao fechar; o backup automático, só ao fechar. Vários dias de identificação e contagens com o programa aberto ficam sem verificação e sem nenhuma cópia; se o disco falhar nesse período, não existe backup com esses animais.

**O que mudar:** chamar `app.verificar_integridade()` (que também sela) ao finalizar uma contagem. Acrescentar um temporizador (`root.after` a cada 30 a 60 min) que faz backup automático, com a mesma rotação, quando a data mudou desde `config['ultimo_backup']` e houve gravações desde então; cancelá-lo em `cancelar_tarefas()`. Completar a tabela "Quando a verificação roda" de `docs/INTEGRIDADE_E_RECUPERACAO.md`.

**Conferência:** confirmado com relógio simulado: programa aberto em 30/12, animais identificados e contagens finalizadas até 02/01; selo e "última verificação" inalterados e pasta de backup inexistente. Busca por `verificar_integridade(`, `.selar(` e `fazer_backup(` não acha nada em `interface/rebanho/`.

**Achados:** A222

#### B-10 — Quem usava o programa pelo Terminal e instala o aplicativo abre um banco vazio, sem aviso

**Onde:** `inventario/caminhos.py:20-26`.

**O que acontece:** rodando pelo código, os dados ficam em `dados/`; no aplicativo instalado, em `~/Library/Application Support/Inventário de Brincos`. Uma pasta não olha a outra. Quem alterna entre as duas formas divide as leituras entre dois bancos.

**O que mudar:** no aplicativo instalado, quando o banco for recém-criado ou vazio, mostrar na tela inicial o caminho em uso e um botão "Trazer dados de outra instalação…", reaproveitando o fluxo de "Restaurar um backup" (com verificação antes de copiar). No mínimo, documentar no manual a passagem por backup/restauração e mostrar o caminho da pasta de dados na tela inicial.

**Conferência:** confirmado por leitura do código e busca: nenhum módulo olha a outra pasta; a única menção é `docs/VERSOES_E_EMPACOTAMENTO.md:91`. É ausência de recurso, não defeito de cálculo.

**Achados:** A107

### Erros que somem e encerramento

#### B-11 — No aplicativo instalado, erros fora das telas já montadas desaparecem sem registro

**Onde:** `inventario/interface/janela_principal.py:832-848` (main), `:46`, `:738`; `inventario/registro.py:64-82`.

**O que acontece:** no aplicativo aberto pelo Finder não há Terminal para mostrar erros. Uma falha na partida faz o ícone sumir sem mensagem; um erro num botão da tela inicial deixa a tela parada; avisos de bibliotecas (por exemplo da thread do Bluetooth) não vão para o `inventario.log`. Fica impossível diagnosticar.

**O que mudar:** em `main()`, envolver tudo em `try/except` que grave o erro completo num arquivo da pasta de dados (com reserva em `~/Library/Logs`) e mostre um aviso; definir `root.report_callback_exception` logo depois de `tk.Tk()` com um tratador simples até a App assumir; instalar `sys.excepthook` e `threading.excepthook` chamando `log.critical(..., exc_info=...)`. Em `registro.configurar`, pôr o arquivo de log também no logger raiz com nível WARNING. Em `_erro_interface` (linha 738), trocar o texto fixo "dados/inventario.log" pelo caminho real (`caminhos.ARQ_LOG`).

**Conferência:** confirmado por leitura do código: a única ocorrência de `excepthook`/`report_callback_exception` no projeto é `janela_principal.py:46`, dentro de `App.__init__`; o log só é ligado na tela inicial e só para os loggers "inventario" e "bleak". O revisor simulou o modo empacotado e viu as mensagens de outros loggers serem descartadas. Não perde dados.

**Achados:** A214

#### B-12 — Desligar ou reiniciar o Mac com o aplicativo aberto provavelmente para numa pergunta

**Onde:** `inventario/interface/janela_principal.py:96`, `:765-768`, `:810`.

**O que acontece:** o fechamento sem perguntas só é usado para os sinais SIGHUP/SIGTERM. Um aplicativo com janela recebe do macOS, ao desligar, o mesmo pedido do Cmd+Q, que cai no fechamento com perguntas ("Emitir o relatório da situação geral?"). Sem resposta, o Mac não desliga; se o usuário forçar, o programa morre sem selo e sem backup.

**O que mudar:** caminho simples: dar prazo às perguntas do fechamento (janela própria com contagem de 30 s que segue sem relatório). Caminho completo: com o pyobjc já embutido, observar `NSWorkspaceWillPowerOffNotification` e, se chegou, fazer `::tk::mac::Quit` chamar `self.sair(silencioso=True)`. Corrigir o comentário da linha 810 e a docstring de `sair()`. Testar num encerramento de sessão real.

**Conferência:** plausível. O código foi lido e confirma o caminho com perguntas; não foi possível testar um desligamento real nem confirmar os valores padrão das duas opções. Leituras não se perdem (são gravadas na hora).

**Achados:** A216

### Verificação de integridade

#### B-13 — Relógio do computador voltando no tempo faz o programa acusar banco INCONSISTENTE sem haver problema

**Onde:** `inventario/armazenamento/integridade.py:93-95`; `inventario/rebanho.py:144`, `:151`, `:316`, `:321`; `inventario/relatorios.py:85-86`.

**O que acontece:** o "último movimento" de um animal é escolhido pela data do relógio. Se o relógio for acertado para trás entre dois movimentos (ajuste manual, troca de fuso), a transferência mais nova parece mais antiga: a verificação manda "restaurar o backup" para um banco que está certo, a ficha mostra a passagem pelas fazendas em ordem errada e desfazer a transferência pode escolher o movimento errado.

**O que mudar:** ordenar por `e.id` (ordem de gravação) na regra de integridade e em `linha_do_tempo`, `fazendas_por_onde_passou` e `desfazer_transferencia`; a coluna `data` fica só para exibição. Em `relatorios.py`, mostrar duração 0 quando fim < início.

**Conferência:** confirmado: identificação às 10:00, transferência com relógio em 09:30 → `ok=False` com "1 animal(is) cuja fazenda atual não bate com o último movimento do histórico". Os dados gravados estão certos; é alarme falso e exibição errada.

**Achados:** A154

#### B-14 — A verificação de integridade deixa passar vários estados inválidos

**Onde:** `inventario/armazenamento/integridade.py:54-110`.

**O que acontece:** um banco com item de contagem apontando para animal que não existe, situação de animal inventada, brinco com tipo ou situação vazios, ou brinco numerado cuja cor não bate com a identificação é dado como "íntegro". O primeiro caso é alcançável pela tela (ver B-24).

**O que mudar:** acrescentar em `verificar_consistencia`, por ordem de prioridade: (1) `contagem_itens.animal_id` não nulo e inexistente em `animais`; (2) `contagem_itens.evento_id` inexistente em `eventos_animal`; (3) `animais.situacao` fora da lista; (4) contagem finalizada cujos totais gravados não batem com os itens, e contagem aberta com itens "faltando"; (5) `brincos.status`/`tipo` NULL (usar `IS NOT`/`COALESCE`, porque `NOT IN` e `<>` não contam NULL); (6) brinco visual com cor/número diferentes da chave; (7) `contagem_itens.resultado` e `sessoes.modo` inválidos; (8) eventos com fazenda de origem/destino inexistente; (9) animal sem nenhuma identificação; (10) animal com mais de um chip ou mais de um brinco numerado ativos. Testes em `testes/test_integridade.py`; atualizar `docs/REBANHO.md` seção 5 e `docs/INTEGRIDADE_E_RECUPERACAO.md`. Cada regra nova deve respeitar a condição "só se a tabela existir" da B-01.

**Conferência:** confirmado: banco temporário montado com todos esses estados devolveu `{'ok': True, 'consistencia': []}`; `PRAGMA foreign_keys` é 0, de modo que as referências declaradas no esquema não protegem nada. Os dois achados diferiam na gravidade (média e baixa); fica média porque o item (1) aparece pela tela.

**Achados:** A010, A095

### Importação de planilhas

#### B-15 — Importar planilha põe no estoque brincos que estão em animais

**Onde:** `inventario/armazenamento/banco.py:125-129` e `:138` (salvar_brinco); `inventario/armazenamento/planilhas.py:86-102`.

**O que acontece:** a planilha exportada pela aba Cadastro traz a situação "aplicado" para brincos que estão em animais. Importada num banco onde esses brincos não existem (outro computador, banco novo, backup antigo restaurado), cada um entra como "ativo": o contador "Em estoque" sobe e a conferência seguinte os lista como faltando, sem nenhum aviso. No mesmo banco, a planilha que tenta mudar a situação de um brinco aplicado é ignorada em silêncio e conta como importada.

**O que mudar:** em `importar_cadastro`, não criar brinco novo a partir de linha com situação "aplicado": contar à parte e informar na mensagem final ("N brinco(s) constam como aplicados em animal e não foram importados; identifique-os no módulo Rebanho"); informar também quantas mudanças de situação foram ignoradas por o brinco estar num animal. Em `salvar_brinco`, para brinco novo com situação pedida "aplicado" fora do Rebanho, levantar `ValueError` em vez de gravar "ativo". Testes: importação bem-sucedida (hoje nenhuma é testada; as linhas 101-102 de `planilhas.py` nunca rodam na suíte), ida e volta exportar/importar e os dois casos com "aplicado". Corrigir a descrição de `test_cadastro_do_estoque_nao_exclui_nem_muda_brinco_aplicado` em `docs/TESTES.md`, que cita planilha sem testá-la.

**Conferência:** confirmado por quatro verificadores, todos com o mesmo resultado: `importar -> (2, 0)` e o brinco "aplicado" gravado como "ativo". Três mantiveram média e um baixou para baixa (caminho raro para usuário único); fica média porque o estoque sai errado em silêncio.

**Achados:** A038, A049, A090, A139

#### B-16 — Planilha só de brincos numerados (sem coluna de chip) é ignorada por inteiro

**Onde:** `inventario/armazenamento/planilhas.py:14`, `:68-69`; mensagem em `inventario/interface/abas/cadastro.py:135`.

**O que acontece:** uma planilha com cabeçalho "Número;Cor" (ou "Número do brinco;Cor", ou "Brinco;Cor;Lote") importa 0 brincos. Só funciona se existir uma coluna "Chip" vazia. A mensagem diz que as linhas foram ignoradas "por não ter um número de 15 dígitos", errada para brinco numerado.

**O que mudar:** não descartar o mapa de colunas quando falta a coluna de chip e existem "cor" e "numero_visual": seguir com chip vazio e montar a chave visual. Só usar "a primeira coluna é o chip" quando nenhum cabeçalho for reconhecido. Quando a célula da coluna de chip não for um chip e houver cor, tentar o valor como número visual (resolve o cabeçalho "Brinco"). Corrigir a mensagem para "sem chip de 15 dígitos nem número + cor válidos".

**Conferência:** confirmado: `'Número;Cor' -> ([], 3)`, `'Brinco;Cor;Lote' -> ([], 2)`, `'Chip;Número;Cor'` com chip vazio → os dois brincos entram.

**Achados:** A091

#### B-17 — Planilha salva pelo Excel entra com acentos trocados por "�" e perde a coluna Número

**Onde:** `inventario/armazenamento/planilhas.py:49`.

**O que acontece:** o Excel em português grava CSV em Windows-1252 (ou Mac Roman). O programa lê como UTF-8 trocando o que não entende por "�": "Março" vira "Mar�o" (um lote novo, diferente do existente) e o cabeçalho "Número" deixa de ser reconhecido. Nada avisa.

**O que mudar:** ler os bytes e decodificar em `utf-8-sig` no modo estrito; se falhar, usar `cp1252` (e `mac_roman` como última tentativa quando sobrarem caracteres de controle). Nunca usar `errors='replace'` em dado que vai para o banco; se nada servir, recusar a importação com mensagem clara. Normalizar acentos ao comparar cabeçalhos.

**Conferência:** confirmado com arquivo gravado em cp1252: `{'descricao': 'Novilha mansa � curral', 'lote': 'Mar�o'}` e coluna Número perdida.

**Achados:** A092

#### B-18 — Células vazias da planilha apagam dados já cadastrados

**Onde:** `inventario/armazenamento/planilhas.py:74`; `inventario/armazenamento/banco.py:119`.

**O que acontece:** importar uma planilha parcial (por exemplo só para trocar o lote) apaga descrição, local e observação dos brincos cujas células estão vazias. Não há desfazer e o manual não avisa.

**O que mudar:** em `ler_cadastro_csv`, deixar de fora as células vazias (vazio = não mexer), como já é feito com a situação. Documentar a regra no manual (seção Planilhas) e mostrar no resumo da importação quantos brincos foram criados e quantos alterados.

**Conferência:** confirmado: linha `982000000000007;L2;;;` deixou o brinco com descrição, local e observação vazios.

**Achados:** A094

#### B-19 — Exportar e reimportar a planilha altera os textos; passar pelo Excel perde chips e zeros

**Onde:** `inventario/armazenamento/planilhas.py:26-30` (_sem_formula) e `:74`.

**O que acontece:** na exportação, textos que começam com = + - @ ganham um apóstrofo de proteção; a importação não o retira, e a observação "-5 kg" passa a ser "'-5 kg" no banco. Além disso, se a planilha for aberta e salva pelo Excel, o chip de 15 dígitos vira 9,82E+14 e o número "0123" vira 123: os chips são ignorados e os numerados viram outros brincos.

**O que mudar:** em `ler_cadastro_csv`, remover um apóstrofo inicial quando o segundo caractere for um dos gatilhos de `_sem_formula` (=, +, -, @, tab, CR). Teste de ida e volta em `testes/test_planilhas.py`. Para a parte do Excel: avisar no manual que a planilha exportada não deve ser regravada pelo Excel antes de reimportar, ou exportar chip e número como texto forçado e aceitar esse formato de volta.

**Conferência:** apóstrofo confirmado por dois verificadores (é um apóstrofo só; não acumula a cada ciclo). A parte do Excel é plausível: comportamento conhecido do Excel, não reproduzido.

**Achados:** A109, A097

### Estoque — leituras, conferência e busca

#### B-20 — "Já lido nesta sessão" impede a leitura de fazer efeito quando o brinco mudou de situação

**Onde:** `inventario/estoque.py:71-105` (_aplicar_leitura); `inventario/armazenamento/banco.py:254-255`.

**O que acontece:** o teste de leitura repetida vem antes de qualquer regra. Casos: (a) sessão de Entrada reaberta pelo Histórico, brinco que saiu numa Saída posterior: ler de novo responde "Já lido" e ele continua fora do estoque; (b) brinco lido e depois excluído no Cadastro: reler na mesma sessão não o recadastra; (c) brinco lido em Entrada enquanto estava num animal, identificação desfeita: reler responde "Já lido" e ele fica fora do cadastro.

**O que mudar:** em `_aplicar_leitura`, devolver JA_LIDO só quando a regra do modo não teria efeito. Em Entrada com brinco inexistente ou fora do estoque, e em Saída com brinco "ativo", aplicar a regra e gravar a leitura com `repetida=1`; na Conferência nada muda. Não tratar como repetida a leitura cuja anterior na sessão teve resultado `no_animal` (ou `nao_cadastrado` na Saída). Atenção: `leituras_sessao` mostra o resultado da primeira leitura de cada brinco; ao aplicar efeito numa repetida, o resumo da sessão deve refletir isso. Teste com sessão reaberta em `testes/test_estoque.py`.

**Conferência:** confirmado por dois verificadores: `s1 reaberta, entrada de novo: ja_lido, status = removido`; `excluído e lido de novo: ja_lido, brinco = None`; `entrada W de novo: ja_lido | W no cadastro: None`. O achado A044 também cita que reabrir uma sessão apaga a data de fim original; isso é tratado na parte de telas (achado A184).

**Achados:** A044, A042

#### B-21 — Relatório de uma conferência antiga se contradiz depois que o estoque muda

**Onde:** `inventario/relatorios.py:96-110`; `inventario/armazenamento/banco.py:261-289` (conciliacao).

**O que acontece:** o "Resumo dos resultados" usa o que foi gravado em cada leitura; os cartões e as tabelas são recalculados com a situação de hoje. Reemitido depois de uma saída, um cadastro novo ou a aplicação de um brinco num animal, o mesmo relatório diz "Encontrado no estoque: 2" no resumo e "encontrados 1, faltando 1" nos cartões.

**O que mudar:** para sessão encerrada, montar os cartões de encontrados / não cadastrados / fora do estoque a partir de `leituras.resultado` e gravar a lista de faltantes no fechamento da conferência (tabela própria, como `contagem_itens` já faz no Rebanho). Se não quiser mudar o esquema agora: rotular a seção como "situação do estoque no momento em que este relatório foi gerado" e, quando a situação atual diferir do resultado gravado, mostrar a diferença ("Encontrado na leitura; depois aplicado no animal nº N").

**Conferência:** confirmado por dois verificadores: na hora `encontrados 2, faltando 0`; depois `encontrados 1, faltando 1, fora 1`, com o resumo ainda em 2. Não altera dados; os números do relatório não batem entre si.

**Achados:** A048, A041

#### B-22 — A busca da aba Cadastro não acha lote, local ou descrição com espaço

**Onde:** `inventario/armazenamento/banco.py:162` (listar_brincos).

**O que acontece:** buscar "Lote 1", "Pasto 2" ou "Vaca Mimosa" devolve lista vazia; buscar "Lote" ou "Mimosa" acha. O texto buscado perde os espaços (para aceitar chip digitado como "901 0250…"), mas é comparado com os campos como estão gravados.

**O que mudar:** usar dois padrões: sem espaços para `tag` e `numero_visual`; só com `strip()` para `descricao`, `lote`, `local` e `cor`. Teste com valores com espaço.

**Conferência:** confirmado: `'Lote 1' -> 0`, `'Lote' -> 1`, `'Vaca Mimosa' -> 0`, `'Mimosa' -> 1`. Relatado por dois revisores; o segundo relato (A177) não passou pelo verificador, mas é o mesmo defeito na mesma linha.

**Achados:** A045, A177

### Bastão

#### B-23 — Desconectar o bastão durante uma nova tentativa deixa a tela em "Reconectando…" para sempre

**Onde:** `inventario/bastao/conexao_ble.py:122-129`; `inventario/interface/janela_principal.py:362-366`.

**O que acontece:** depois de uma queda ou falha de conexão, o programa espera 2 s entre tentativas. Se o usuário clicar em desconectar nesse intervalo (onde o programa passa quase todo o tempo), nenhuma mensagem nova chega: o rótulo continua dizendo que está reconectando, embora nada esteja mais tentando.

**O que mudar:** em `_trocar(None)`, depois de cancelar a tarefa, pôr sempre `('status', 'desconectado', 'Desconectado')` na fila se havia tarefa anterior. Alternativa: mover o `await asyncio.sleep(2)` da linha 129 para dentro do `try`. Teste com `BleakScanner`/`BleakClient` falsos.

**Conferência:** confirmado com Bluetooth simulado: desconectar durante a espera → nenhum evento; desconectar estando conectado → `('status','desconectado','Desconectado')`.

**Achados:** A046

### Rebanho — identificação, transferência e contagem

#### B-24 — Apagar um animal que ficou como "faltando" numa contagem finalizada estraga a contagem antiga

**Onde:** `inventario/rebanho.py:230-249` (desfazer_identificacao); `inventario/contagem.py:113`, `:220-228`; `inventario/relatorios.py:195`; `inventario/armazenamento/esquema.py:60-61`.

**O que acontece:** identificar um animal, fazer e finalizar uma contagem sem lê-lo (fica como faltando), voltar à aba Identificar e apertar Cmd+Z: o animal é apagado, mas a linha da contagem continua. O relatório da contagem passa a mostrar "faltando 1" com a tabela vazia. Pior: o próximo animal identificado recebe o mesmo número e passa a constar como faltante numa contagem em que nem existia. A verificação de integridade não percebe.

**O que mudar:** em `desfazer_identificacao`, recusar quando existir linha em `contagem_itens` com esse `animal_id` (`ErroRebanho`: "o animal já consta numa contagem"). Acrescentar a regra de integridade correspondente (item 1 da B-14). Em `contagem.faltando` e em `relatorios.py:195`, não esconder o faltante cujo animal não existe: mostrar "nº N (animal apagado)". Teste para os dois pontos. Reforço opcional: declarar `animais.id` como `AUTOINCREMENT` para o número nunca ser reaproveitado (exige recriar a tabela na migração).

**Conferência:** confirmado por quatro verificadores, por funções e pela tela: `C.faltando -> [None]`, cartão "faltando 1" com tabela vazia, integridade `ok`, e "novo animal recebeu o nº 2 … faltando na mesma contagem, agora: nº 2 · marca NOVO". Os achados divergem sobre o `AUTOINCREMENT` (um o põe como parte da correção, outro como opcional). Conferi `desfazer_identificacao`: animal lido numa contagem já tem evento e está protegido; só o faltante escapa. A recusa mais a regra de integridade fecham o caminho pela tela, então o `AUTOINCREMENT` fica como reforço (ver também B-45).

**Achados:** A001, A036, A093, A140

#### B-25 — Totais da contagem não fecham quando o animal muda de fazenda ou lote com a contagem aberta

**Onde:** `inventario/contagem.py:86-136` (esperados/faltando ao vivo), `:139-161` (resultado gravado na leitura).

**O que acontece:** o resultado de cada leitura é decidido na hora e não é revisto, mas os "esperados" são recalculados. Exemplos: animal lido como "de outro lote" e corrigido para o lote certo pela ficha → `esperados 2, contados 1, faltando 0, de_fora 1`; transferência desfeita depois da leitura → `esperados 0, contados 1`. Os totais errados são gravados ao finalizar.

**O que mudar:** em `finalizar()` (e em `resumo()` da contagem aberta), reclassificar cada item com animal pelo estado atual: "contado" se o animal é esperado, senão "outro_lote"/"outra_fazenda"; atualizar `resultado`/`detalhe` antes de gravar os totais, garantindo contados + faltando = esperados. Testes com transferência e correção de lote durante a contagem.

**Conferência:** confirmado nos três cenários em banco temporário. Depende de mexer no animal com a contagem aberta, o que é plausível (a contagem sobrevive ao fechamento do programa).

**Achados:** A003

#### B-26 — Animais com o mesmo número em cores diferentes não podem ser contados nem transferidos por digitação

**Onde:** `inventario/rebanho.py:351-361`; `inventario/interface/rebanho/contagem.py:277-301`; `inventario/interface/rebanho/transferir.py:97`.

**O que acontece:** com Amarelo 123 e Azul 123 (ou uma marca de fogo "123"), digitar "123" responde "2 animais combinam… Leia o chip". Digitar "Amarelo 123" responde "Nenhum animal". Se os animais não têm chip, não há como contá-los: ficam como faltando.

**O que mudar:** fazer `achar_animais` aceitar cor + número (nome da cor ou a chave `V-COR-NUM`). Nas abas Contagem e Transferir, abrir uma escolha entre os candidatos quando houver mais de um. Na contagem, se só um candidato é esperado e ainda não foi lido, preferi-lo.

**Conferência:** confirmado: `achar '123'` → 3 animais; `'Amarelo 123'`, `'AMARELO123'`, `'V-AMARELO-123'` → `[]`.

**Achados:** A005

#### B-27 — Pasto corrigido pela ficha se perde ao desfazer uma transferência

**Onde:** `inventario/rebanho.py:37-38`, `:149-158`, `:252-277`, `:306-328`.

**O que acontece:** animal na fazenda A, pasto P1; na ficha o pasto é corrigido para P2; transferir para B e desfazer: o animal volta para A com pasto P1. Antes disso, "Fazendas por onde passou" já mostrava P1 com o animal constando em P2.

**O que mudar:** guardar no evento de transferência o pasto que o animal tinha ao sair (coluna nova, por exemplo `pasto_origem`, preenchida em `transferir()`) e repor esse valor ao desfazer; para eventos antigos sem o valor, manter o comportamento atual. Para o histórico ficar certo, quando `corrigir_animal` mudar o pasto, registrar um evento de movimento (mesma fazenda, novo pasto) em vez de correção simples. Acrescentar teste.

**Conferência:** confirmado por dois verificadores: "depois de desfazer: fazenda A pasto P1 (antes da transferência era P2)". Um classificou como média e outro como baixa (só o texto do pasto volta); fica média porque um dado da ficha é revertido em silêncio.

**Achados:** A006, A141

#### B-28 — Apagar a leitura de um animal "trazido de fora" não desfaz a transferência nem a troca de lote

**Onde:** `inventario/contagem.py:184-194` (desfazer_item), `:197-214` (trazer_de_fora); mensagem em `inventario/interface/rebanho/contagem.py:320-331`.

**O que acontece:** animal da fazenda B lido por engano na contagem da A; o usuário clica "Trazer os de fora" e depois apaga a leitura. A tela diz "volta a constar como não contado", mas o animal continua transferido para A, com o lote trocado e sem pasto, e passa a constar como faltando em A. O evento da transferência não fica guardado, então nem pela aba Transferir dá para desfazer.

**O que mudar:** guardar no item o que `trazer_de_fora` mudou (id do evento de transferência, lote e pasto anteriores) e reverter em `desfazer_item` na mesma transação. Se preferir o caminho curto: recusar apagar item "trazido", com mensagem dizendo para transferir o animal de volta. Em qualquer caso, corrigir a mensagem da tela e atualizar a descrição do evento de contagem ao trazer.

**Conferência:** confirmado: "leitura apagada; animal consta em A lote L1 pasto ''", com os eventos de correção de lote e de transferência mantidos.

**Achados:** A007

#### B-29 — Não há como cancelar uma contagem aberta por engano

**Onde:** `inventario/contagem.py:66-80` (iniciar); `inventario/interface/rebanho/contagem.py:56`.

**O que acontece:** uma contagem iniciada na fazenda ou no lote errado só sai da frente sendo finalizada: grava para sempre todos os esperados como faltando e fica em "Contagens anteriores". Além disso, um lote que não existe na fazenda é aceito e mostra 0 esperados.

**O que mudar:** criar `contagem.cancelar(banco, id)` para contagem aberta: na mesma transação apaga os eventos de contagem dos itens, os itens e a contagem. Botão "Cancelar contagem" na aba, com confirmação quando houver leituras. Em `iniciar()` ou na tela, avisar quando o lote informado não tem nenhum animal na fazenda.

**Conferência:** confirmado: `iniciar(lote='NAOEXISTE')` aceito com 0 esperados; segunda contagem recusada; busca por cancelar/excluir nos dois arquivos não acha nada.

**Achados:** A009

#### B-30 — O relatório de uma contagem antiga muda quando o rebanho muda

**Onde:** `inventario/contagem.py:40`, `:99-104`, `:113`; `inventario/relatorios.py:177-205`.

**O que acontece:** só os totais e o resultado de cada item ficam gravados. Sexo, raça, categoria, lote, pasto, brincos e o nome da fazenda vêm do cadastro de hoje. Reemitido depois de uma correção de ficha, uma transferência ou a renomeação da fazenda, o relatório da contagem "lote L1" lista um contado com lote L9; dois relatórios da mesma contagem, emitidos em dias diferentes, não batem. Contraria `docs/REBANHO.md:96`.

**O que mudar:** gravar o retrato em `contagem_itens` (sexo, raça, categoria, lote, pasto, marca de fogo, chip, brinco numerado) ao registrar a leitura e ao gravar os faltantes, e o nome da fazenda em `contagens` ao iniciar. O relatório e as listas de contagem finalizada leem o retrato, caindo no animal atual só nas contagens antigas sem retrato (com aviso no relatório). Teste que finaliza, altera o rebanho e compara o HTML.

**Conferência:** confirmado: relatório reemitido saiu com subtítulo "Fazenda Boa Vista NOVA" e o contado nº 1 passou de "Fêmea/Nelore/L1" para "Macho/Brahman/L9". Totais e identidade de quem faltou ficam gravados; nada do banco se perde.

**Achados:** A195

---

## Baixa

### Defesas que faltam na camada de dados (hoje sem caminho pela tela)

| Código | Onde | O que acontece | O que mudar | Conferência | Achados |
|---|---|---|---|---|---|
| B-31 | `inventario/armazenamento/banco.py:146-158`; `inventario/interface/dialogos/cadastro_rapido.py:360-361` | `excluir_brinco` (no singular) apaga brinco que está num animal; a proteção só existe em `excluir_brincos`. A tela hoje não chega lá, mas a regra depende da tela e não do banco. | Pôr a verificação dentro de `excluir_brinco` (devolver False quando a situação é "aplicado" ou há vínculo aberto em `animal_brincos`); `excluir_brincos` e `CadastroRapido.apagar` passam a usar o retorno, com o aviso "está num animal do rebanho; não foi apagado". | Confirmado por dois verificadores por chamada direta (a integridade acusa depois). Ambos procuraram e não acharam caminho pela tela. | A008, A040 |
| B-32 | `inventario/armazenamento/banco.py:231-247` (desfazer_leituras) | Apagar uma leitura pode devolver ao brinco a situação "aplicado" de um retrato antigo, sem ele estar em animal, e regravar descrição e observação antigas. Pela tela só ocorre junto com a restauração de backup com a janela Digitar aberta (achado A176, parte de telas). | Se `anterior['status'] == 'aplicado'` e não há vínculo aberto do brinco em `animal_brincos`, não restaurar a situação. Restaurar só as colunas que uma leitura muda (`status`, `lote`, `local`, `atualizado_em`). Teste. | Confirmado por dois verificadores por chamada direta: o brinco fica "aplicado" sem animal e a integridade acusa. | A039, A055 |
| B-33 | `inventario/armazenamento/banco.py:119-138`; `inventario/estoque.py:96` | As funções de regra aceitam sem validar: qualquer texto como brinco em Entrada; modo desconhecido tratado como conferência; situação vazia que devolve um brinco vendido a "ativo"; brinco numerado novo com cor e número vazios; tipo "eletrônico" numa chave de brinco numerado. A interface valida antes. | `salvar_brinco`: recusar chave que não passa em `identificacao.chave_valida`; para brinco novo, tipo/cor/número sempre tirados da chave; situação vazia em brinco existente = não alterar (manter o padrão "ativo" só na inserção). `processar_leitura`: `ValueError` para modo fora de `MODOS`. | Confirmado: os cinco casos reproduzidos. | A056 |
| B-45 | `inventario/rebanho.py:230-249` | `desfazer_identificacao` não confere se o animal do registro ainda é o mesmo; com o número reaproveitado, um registro antigo apagaria outro animal. Pela tela o registro sai da lista após o primeiro desfazer. | No início da função, levantar `ErroRebanho` se o animal não existir ou se a data de criação/os brincos ativos não forem os do registro (incluir `criado_em` no que `identificar_animal` devolve). Fica resolvido de vez se a B-06 passar a ler tudo do banco. | Confirmado por chamada direta: "segundo desfazer aceito". | A013 |

### Backup, migração e arquivos

| Código | Onde | O que acontece | O que mudar | Conferência | Achados |
|---|---|---|---|---|---|
| B-34 | `inventario/armazenamento/banco.py:96-109` e `:317` | Backup ou cópia `.antes-do-rebanho` que falha no meio (pen drive cheio) deixa um arquivo de 0 byte com nome de backup válido: entra na conta dos 30 automáticos e, escolhido para restaurar, dá erro técnico. A cópia `.antes-do-rebanho` vazia nunca é refeita, não é criada na passagem 2.0.0 → 2.1.0 e não tem extensão `.db`. | Em `Banco.backup()` e `_guardar_copia_antes_do_rebanho()`: copiar para nome temporário, conferir (`integrity_check` e presença da tabela `brincos`), só então `os.replace`; apagar o temporário em caso de erro. Tratar cópia existente de 0 byte como inexistente. Para migrações futuras, decidir pela versão do esquema (B-08) e usar nome com versão e extensão `.db`. A mensagem de erro fica resolvida pela B-01. | Confirmado por dois verificadores com falha injetada ("database or disk is full"): arquivo de 0 byte na pasta; na segunda abertura a migração segue e a cópia continua vazia. | A159, A208 |
| B-35 | `inventario/armazenamento/banco.py:72`; `inventario/interface/inicio.py:105`, `:268-271` | Na primeira abertura depois de atualizar, fechar na tela inicial deixa o selo desatualizado; a abertura seguinte acusa "o arquivo mudou (fechamento inesperado ou alteração externa)" sem ter havido nada. | Na etapa "Abrindo o banco" e em `preparar_sem_tela`: se o selo conferia antes e a migração mudou o banco (comparar `PRAGMA schema_version` antes/depois, ou a `user_version` da B-08), chamar `db.selar()` logo depois de a verificação passar. Mostrar "banco atualizado para a versão X". | Confirmado com o código da 1.6.1 e da 2.0.0: selo "ok" na primeira abertura, "diferente" na segunda. Alarme falso. | A207 |
| B-36 | `inventario/armazenamento/esquema.py:139-146`; `Banco.__init__` | A atualização do banco não roda numa transação: uma falha no meio deixa parte das tabelas criadas e o selo "diferente"; a tela inicial sugere restaurar backup. Reabrir conclui a migração. | Rodar a migração numa transação explícita (`BEGIN IMMEDIATE`; cada comando com `con.execute` em vez de `executescript`; gravar `user_version`; `COMMIT`; `ROLLBACK` em erro) e fechar a conexão se a migração falhar. Na tela inicial, distinguir "falha ao atualizar o banco" de "banco com defeito". | Confirmado com erro injetado no `CREATE TABLE animais`: banco meio migrado; segunda abertura completou, dados preservados. | A209 |
| B-37 | `inventario/armazenamento/integridade.py:116-122`; `Banco.backup` | Backup guardado em pasta ou mídia somente leitura é recusado como "não é um backup válido", porque o arquivo sai em modo WAL e precisa criar arquivos ao lado para ser lido. | Em `Banco.backup`, executar `PRAGMA journal_mode=DELETE` no destino antes de fechar. Em `verificar_arquivo` e na leitura do backup, abrir com URI somente leitura (`file:...?mode=ro`, com `immutable=1` quando não houver `-wal` ao lado), o que cobre os backups já gravados. | Confirmado: backup copiado para pasta com permissão 555 → "attempt to write a readonly database". | A096 |
| B-38 | `inventario/armazenamento/integridade.py:146-147`; `inventario/interface/inicio.py:104` | Se o `inventario.db` for apagado ou movido e o selo ficar, o programa abre como "banco novo", com inventário vazio e sem alerta. O mesmo vale para o banco de 0 byte da B-07. | Em `conferir_selo`, devolver uma situação própria ("banco_sumiu") quando não há banco mas há selo, `-wal`, `ultimo_backup` na configuração ou pastas `banco_com_defeito_*`; na tela inicial, avisar e oferecer "Restaurar um backup". Tratar igual o banco de 0 byte. | Confirmado no código e por chamada direta: devolve `('sem_banco', None)` sem olhar o que há ao lado. | A099 |
| B-39 | `inventario/caminhos.py:38`; `inventario/armazenamento/banco.py:300` | Banco, backups e log são criados legíveis por outros usuários do Mac (644/755); só a configuração sai fechada. Importa na pasta `dados/` do projeto e na pasta de backup escolhida. | `os.makedirs(PASTA_DADOS, mode=0o700, exist_ok=True)` seguido de `os.chmod(PASTA_DADOS, 0o700)`, e `os.chmod(…, 0o600)` no banco e em cada backup criado, ignorando `OSError` em volumes que não aceitam permissões. | Confirmado para a pasta e o banco (0o755 e 0o644); para os backups, pelo código. | A113 |

### Bastão

| Código | Onde | O que acontece | O que mudar | Conferência | Achados |
|---|---|---|---|---|---|
| B-40 | `inventario/bastao/protocolo.py:16-17`, `:46-48`; `inventario/interface/janela_principal.py:368-371` | Aparelhos comuns "parecem bastão" pelo nome ("AirPods de Gertrudes", "Fire TV Stick", "iPhone de Heidi"). Com o bastão desligado e um só desses por perto, o programa conecta nele sozinho e o salva como o bastão. | Conectar sozinho só se o aparelho anunciar o serviço FFE0 ou for o endereço/nome já salvo; casamento só por nome abre a janela de escolha. Trocar "tru" por "tru-test" e usar limites de palavra para "eid", "stick", "reader", "uart". | Confirmado: `parece_bastao` devolve True para os cinco nomes testados. | A047 |
| B-41 | `inventario/bastao/conexao_ble.py:149-169` | Leitura que chega partida em dois pedaços com pausa maior que 0,5 s é descartada sem aviso na tela (só no log e na aba Monitor). Raro na prática. | Em `_descarregar`, só processar se `extrair_tag(buffer)` achar número; senão manter o pedaço por mais ~2 s e, ao descartar, mandar um evento que pinte o painel e toque o som de erro ("Leitura incompleta: leia o brinco de novo"). O mesmo aviso para qualquer linha sem número em `_processar`. | Confirmado por simulação: pausa de 0,1 s gera a leitura; pausa de 0,8 s não gera nada. | A057 |
| B-42 | `inventario/bastao/conexao_ble.py:126-129`; `inventario/registro.py:64-82` | Com o Bluetooth do Mac desligado, a reconexão registra um erro completo a cada 2 s, sem parar; o log de 3 MB se enche da mesma mensagem e o histórico útil se perde. | Registrar o erro completo só na primeira falha de uma sequência (ou quando a mensagem mudar) e as seguintes em uma linha; aumentar o intervalo progressivamente (2, 5, 10, até 30 s) e voltar a 2 s depois de conectar. | Plausível: lido no código; o Bluetooth não foi desligado para medir. | A168 |

### Rebanho

| Código | Onde | O que acontece | O que mudar | Conferência | Achados |
|---|---|---|---|---|---|
| B-43 | `inventario/rebanho.py:101-121`, `:350-361` | Digitar "%" em Transferir/Contagem casa com todos os animais de brinco numerado; buscar "-" na aba Animais lista quase todos; buscar "Amarelo nº 123", como a tela mostra, não acha. | Escapar `%` e `_` (`LIKE ? ESCAPE '\'`) ou comparar o número por igualdade. Em `buscar_animais`, não aplicar a parte do brinco quando o texto limpo ficar vazio e aceitar "cor + número". | Confirmado: `achar '%'` → 2 animais; `buscar '-'` → 2 de 3; `buscar 'Amarelo nº 123'` → 0. | A011 |
| B-44 | `inventario/rebanho.py:60-67`, `:130-135`; `inventario/contagem.py:60-63` | "São José" e "SÃO JOSÉ" são aceitas como duas fazendas (o SQLite só ignora maiúsculas em letras sem acento). "L1" e "l1" aparecem como dois lotes nas sugestões. | Comparar os nomes em Python com `casefold()` antes de inserir ou alterar fazenda. Para lote, padronizar a caixa ao gravar ou agrupar por `casefold` nas listas. | Fazenda: confirmado ("criada duplicada id 2"). Lote: só pelo código. | A012 |
| B-46 | `inventario/rebanho.py:26` | A lista `SITUACOES` (rebanho, vendido, morto, desaparecido) é definida e nunca usada; não existe baixa de animal. | Usar a constante para validar a situação onde ela é gravada ou filtrada (e na regra 3 da B-14), ou removê-la; se a baixa de animais estiver planejada, deixar um comentário. | Confirmado por busca: uma única ocorrência, a definição. | A114 |

### Relatórios

| Código | Onde | O que acontece | O que mudar | Conferência | Achados |
|---|---|---|---|---|---|
| B-47 | `inventario/relatorios.py:101`; `inventario/interface/abas/conferencia.py:62-64` | O relatório da conferência ignora os filtros de lote, local e tipo usados na aba: quem confere só o lote L1 vê "Faltando 0" na tela e todos os brincos dos outros lotes como faltantes no relatório. Falta a tabela dos lidos fora do estoque. | `relatorio_sessao(banco, sid, verificacao, lote='', local='', tipo='')`, com a interface passando os filtros da aba; escrever o filtro no subtítulo; incluir a tabela "Lidos fora do estoque". No relatório automático do fechamento, dizer que a comparação é com todo o estoque. | Confirmado pelo código (o relatório nem recebe os filtros); o cenário L1/L2 não foi executado. | A052 |
| B-48 | `inventario/relatorios.py:137-168` | Relatório geral, seção Rebanho: a lista de animais não tem Lote nem Nome e sai em ordem decrescente de número; a lista de brincos mostra "aplicado" sem dizer em qual animal; as situações saem como estão no banco ("rebanho", em minúsculas). | Acrescentar Lote e Nome em "Todos os animais" e ordenar por fazenda, lote e número; acrescentar a coluna "Animal" em "Todos os brincos cadastrados". Se for traduzir as situações, criar um mapa único e usá-lo também na aba Cadastro, na ficha e nas planilhas. | Confirmado pelo código. Uma parte do achado foi descartada: ele dizia que a tela usa textos como "em estoque"/"no animal", mas `abas/cadastro.py:68` também mostra a situação crua; nesse ponto tela e relatório são coerentes. | A199 |
| B-49 | `inventario/relatorios.py:121-174`; `inventario/interface/janela_principal.py:770-771` | O relatório geral e o de fechamento não citam as contagens do rebanho feitas naquele uso: um dia só de balanço gera "0 sessões neste uso". | Na seção Rebanho do relatório geral, acrescentar a tabela "Contagens" com as iniciadas desde a abertura e a que estiver em andamento; ajustar o texto da pergunta de fechamento e o manual. | Confirmado pelo código: `relatorio_geral` não consulta a tabela `contagens`. A documentação não promete isso; é lacuna de conteúdo. | A200 |
| B-50 | `inventario/relatorios.py:1-5`, `:191-204`; `inventario/contagem.py:150`, `:212`; `inventario/interface/rebanho/contagem.py:105` | Relatório da contagem: as tabelas "Faltando" e "Contados" têm colunas diferentes; a coluna "Observação" é o mesmo dado que em outra tabela se chama "Detalhe"; textos "trazido para cá (consta em …)" e "consta no lote (sem lote)" estão mal redigidos; na tela não dá para ver quem foi trazido. | Mesmas colunas em Faltando e Contados; "Observação" → "Detalhe"; "constava em"; "consta sem lote"; mostrar o detalhe na lista Contados da tela; citar `relatorio_contagem` no cabeçalho do módulo. | Confirmado pelo código. | A202 |
| B-51 | `inventario/relatorios.py:209-213` | Dois relatórios emitidos no mesmo segundo usam o mesmo arquivo, e o segundo substitui o primeiro, embora o código e `docs/ARQUITETURA.md:230` digam "nunca sobrescreve". | Em `salvar`, abrir com modo `'x'` num laço, acrescentando sufixo `_2`, `_3` quando o arquivo existir. | Confirmado: duas chamadas seguidas devolveram o mesmo caminho e ficou o conteúdo da segunda. Dano mínimo. | A204 |
| B-52 | `inventario/relatorios.py:21-30`, `:44-52` | Na impressão, o cabeçalho das tabelas não se repete nas páginas seguintes, o chip quebra em duas linhas e títulos ficam sozinhos no pé da página. | Em `_tabela`, emitir `<thead>`/`<tbody>`. No estilo: `thead{display:table-header-group}`, `tr{break-inside:avoid}`, `h2,h3{break-after:avoid}`, `white-space:nowrap` nas colunas de chip e data, `@page{size:A4;margin:12mm}`. | Confirmado pelo código (não há `<thead>` nem regras de quebra); o revisor gerou PDF e viu os efeitos; o verificador não regerou o PDF. | A205 |
| B-53 | `inventario/interface/janela_principal.py:78-80`, `:739-780` | Sessão do Estoque deixada aberta e recusada na tela inicial é encerrada com a hora da reabertura (o relatório mostra "duração 7170 min"), sem verificação, sem relatório e, numa conferência, sem mostrar o resultado. Ao fechar, o programa não avisa que há sessão ou contagem em aberto. | No ramo `elif aberta`, gravar como fim a hora da última leitura da sessão (`MAX(lido_em)`, ou o início se não houver leituras) e oferecer o relatório da sessão depois que a janela estiver montada. Em `sair()`, informar na pergunta de fechamento que a sessão/contagem fica aberta para continuar. | Confirmado com relógio simulado: sessão de 14/12 08:00 encerrada com fim 19/12 07:30, nenhum diálogo. Nenhuma leitura se perde. | A225 |
| B-54 | `inventario/relatorios.py:86`, `:126` | Relatório geral com o programa aberto por mais de um dia: "programa aberto às 08:00 (6360 min de uso)", sem a data da abertura. | Se a abertura não foi no mesmo dia, escrever "programa aberto em dd/mm/aaaa às HH:MM"; formatar durações acima de 120 min como "X d Y h Z min", com uma função única usada também na duração da sessão. | Confirmado com relógio simulado. Cosmético. | A226 |

---

## Refutados

Nenhum achado desta camada foi refutado por inteiro. Um ponto parcial foi descartado e está registrado na própria modificação:

- **A199, item (c)** (B-48): dizia que o relatório geral diverge da tela por mostrar a situação do brinco como está no banco. A tela (`inventario/interface/abas/cadastro.py:68`) faz o mesmo; não há divergência. O restante do achado continua válido.

Observação sobre a conferência: o achado **A177** veio sem veredito do verificador. Como descreve o mesmo defeito, na mesma linha, do A045 (confirmado por reprodução), foi juntado a ele na B-22.

## Depende de decisão

Modificações em que há mais de um caminho razoável e o dono precisa escolher antes de o programador começar:

- **B-06 (erro de identificação sem conserto):** quanto fazer agora: só "apagar animal sem histórico" a partir do banco, ou já incluir "retirar/trocar brinco" e a baixa de animais (vendido, morto, desaparecido), que hoje não existem. Decide também o destino da B-46.
- **B-10 (duas pastas de dados):** botão "Trazer dados de outra instalação…" na tela inicial, ou apenas documentar o passo a passo por backup/restauração.
- **B-12 (desligar o Mac):** perguntas de fechamento com prazo (simples) ou detectar o desligamento do sistema e fechar em silêncio (completo). Em qualquer caso, precisa de teste num Mac de verdade.
- **B-14 (integridade):** ligar ou não as chaves estrangeiras do SQLite (`PRAGMA foreign_keys=ON`). Dá proteção automática, mas exige conferir todas as exclusões e a restauração; a alternativa é confiar só na verificação ampliada.
- **B-15 (planilha com "aplicado"):** pular essas linhas e avisar, ou importá-las com uma situação fora do estoque (por exemplo "removido", com observação).
- **B-18 (células vazias):** "vazio = não mexer" muda o comportamento atual; quem hoje usa a planilha para limpar um campo perderia esse recurso, a não ser que se crie um marcador explícito para apagar.
- **B-19 (Excel):** só avisar no manual, ou mudar o formato de exportação para o Excel tratar chip e número como texto.
- **B-21 (relatório de conferência antiga):** gravar o resultado no fechamento da sessão (muda o banco, relatório fiel ao dia) ou só rotular como "situação de hoje" (sem mudar o banco).
- **B-25 (contagem com animal que mudou):** reclassificar os itens ao finalizar, ou tirar um retrato dos esperados ao iniciar e bloquear/avisar transferências e correções de lote enquanto a contagem estiver aberta.
- **B-27 (pasto):** só guardar o pasto de origem na transferência (mínimo), ou também passar a registrar a correção de pasto pela ficha como movimento no histórico.
- **B-28 (apagar leitura de animal trazido):** reverter a transferência e o lote junto, ou recusar o apagar e mandar transferir de volta.
- **B-30 (relatório de contagem antiga):** gravar o retrato dos animais em cada contagem (colunas novas no banco) ou aceitar que os atributos são os de hoje e dizer isso no relatório.
- **B-48 (situações no relatório):** traduzir os códigos ("rebanho", "aplicado") para textos em todo o programa, ou manter como está em tela e relatório.
- **B-08 e B-34 (versão do banco):** as duas ficam mais simples se feitas juntas; decidir se a cópia de segurança antes de cada atualização de esquema passa a ser regra para todas as versões futuras.
