# Integridade, backup e recuperação

Este documento explica como os dados são protegidos contra quatro tipos de risco:

- **corrupção do arquivo** (defeito de disco, cópia mal feita);
- **inconsistência lógica** (dados que violam as regras do programa);
- **perda** (arquivo apagado, computador perdido);
- **travamentos** (o programa fecha no meio de uma sessão).

## 1. Por que só um hash não basta

A ideia inicial era usar uma função hash para verificar se o banco foi corrompido. Um hash (SHA-256) diz se o arquivo **mudou**, mas um banco de dados muda a cada leitura. Sozinho, o hash não distingue "mudou porque o programa gravou um brinco" de "mudou porque o disco corrompeu um pedaço". Por isso a verificação tem três camadas, cada uma para um tipo de problema.

## 2. As três camadas

### Camada 1: estrutura (`PRAGMA integrity_check`)

É a verificação oficial do SQLite. Ela percorre páginas, índices e registros do arquivo e aponta qualquer defeito físico. Detecta a corrupção de verdade.

### Camada 2: consistência dos dados (`integridade.verificar_consistencia`)

Confere as regras do programa:

- toda chave de brinco é válida (15 dígitos ou `V-COR-NÚMERO`), usando a mesma função do Python registrada no SQLite;
- o tipo do brinco combina com a chave;
- toda situação é uma das válidas (`ativo`, `removido`, `vendido`, `morto`, `perdido`, `aplicado`);
- toda leitura pertence a uma sessão que existe;
- toda leitura tem chave válida;
- existe no máximo uma sessão aberta;
- no módulo Rebanho: todo brinco `aplicado` está em exatamente um animal e vice-versa, todo vínculo e todo evento pertencem a um animal que existe, todo animal tem fazenda, a fazenda atual bate com o último movimento registrado no histórico e nenhuma contagem aponta para um animal que não existe (ver [REBANHO.md](REBANHO.md)).

### Camada 3: selo SHA-256 (`integridade.selar` / `conferir_selo`)

Serve para detectar mudança **fora do programa**:

- **Ao selar** (fim de sessão e fechamento):
  1. o banco é consolidado num arquivo só (`wal_checkpoint(TRUNCATE)`);
  2. o SHA-256 do arquivo é calculado;
  3. o hash é gravado em `inventario.db.selo`, junto com data e tamanho. A gravação é atômica.
- **Ao abrir, antes de abrir o banco**, o hash é recalculado e comparado:

| Situação | Significado |
|---|---|
| `ok` | o arquivo é exatamente o do último fechamento |
| `diferente` | o arquivo mudou (fechamento inesperado, que deixa um `-wal` com dados, ou alteração externa), ou o selo está ilegível. O programa avisa e a integridade é verificada. |
| `sem_selo` | primeira vez (não há selo) |
| `sem_banco` | banco novo |

**Limite:** o selo não tem chave secreta, então quem altera o banco de propósito também pode recalcular o selo. Ele detecta acidentes e mudanças externas comuns, não adulteração intencional. Contra isso valem os backups guardados em outro lugar.

### Quando a verificação roda

| Momento | Estrutura | Consistência | Selo |
|---|---|---|---|
| Ao abrir (tela inicial) | ✓ | ✓ | confere |
| Ao finalizar cada sessão ou contagem | ✓ | ✓ | grava (se íntegro) |
| "Verificar integridade agora" | ✓ | ✓ | grava (se íntegro) |
| Em cada backup criado (na cópia) | ✓ | ✓ | n/a |
| Ao fechar o programa | ✓ | ✓ | grava (se íntegro) |

## 3. Proteções contra escrita pela metade

- **Transações:** a leitura de um brinco muda o estoque **e** registra a leitura numa transação única. Uma queda no meio não deixa um brinco mudar de situação sem registro. Importação de planilha e as ações em lote também são "tudo ou nada".
- **WAL:** o SQLite em modo WAL grava primeiro num diário (`-wal`) e aplica depois. Uma queda nunca deixa o banco num estado intermediário: ao abrir de novo, o SQLite completa ou descarta o que estava pendente.
- **Gravação atômica de arquivos pequenos:** `config.json`, o selo e o marcador de recuperação passam por `arquivos.gravar_json_atomico`:
  1. grava num temporário;
  2. força a ida ao disco (`fsync`);
  3. troca pelo definitivo com `os.replace`.

  Nunca fica um arquivo pela metade.
- **Gravação que falha** (disco cheio): é desfeita na hora e o erro aparece. Nada fica pendente para entrar depois, sem aviso.
- **Só o dono lê:** a pasta de dados, o banco e os backups ficam fechados para outros usuários do computador.
- **Banco mais novo:** o banco guarda a versão das suas tabelas (`PRAGMA user_version`). Uma versão antiga do programa recusa um banco mais novo, em vez de gravar nele sem conhecer as regras.
- **Instância única:** uma trava (`fcntl.flock` em `dados/.programa_aberto`) impede duas cópias do programa abertas usando o mesmo banco.

## 4. Backup

O backup usa a API de backup do SQLite (`Connection.backup`), que copia com segurança mesmo com o programa aberto.

1. A cópia é criada com um nome único:
   - `inventario_backup_AAAA-MM-DD_HHMMSS.db` para os manuais;
   - `inventario_auto_….db` para os automáticos;
   - com sufixo `_1`, `_2`… se houver dois no mesmo segundo.
2. **A cópia é verificada** (estrutura e consistência):
   - **defeito de estrutura:** a cópia é apagada e um erro é mostrado;
   - **só inconsistência lógica:** o backup é mantido e a inconsistência aparece como aviso. Justamente quando há problema é que o backup é mais útil.
3. **Rotação** (só dos automáticos, ao fechar):
   - mantém os 30 mais recentes, ordenados pela data **no nome**;
   - só arquivos com o formato exato `inventario_auto_<data>.db` entram na conta;
   - **backups manuais e outros arquivos da pasta nunca são apagados**;
   - o backup recém-criado nunca é apagado.

## 5. Restauração

Em 📁 Banco de dados → **♻️ Restaurar backup…**:

1. O arquivo escolhido é verificado. Se estiver corrompido, não for um banco deste programa, for de uma versão mais nova ou for o próprio banco em uso, a restauração é recusada e nada muda. Um backup de versão antiga é conferido numa cópia em memória já atualizada; o arquivo não é alterado.
2. A sessão aberta só dá lugar à do backup quando a troca acontece: uma restauração recusada não a encerra.
3. Uma cópia do banco atual vai para `dados/antes_de_restaurar/`. Se o banco atual está com defeito e não dá para copiá-lo do modo normal, os arquivos dele são guardados como estão.
4. O conteúdo do backup é copiado para o banco aberto (API de backup do SQLite, sem trocar arquivos com o programa aberto).
5. As migrações são aplicadas (backups antigos ganham as colunas novas).
6. O banco é selado de novo e as telas são atualizadas.

### Quando o banco nem abre

Se o arquivo estiver tão danificado que o SQLite não consegue abri-lo, a abertura mostra o erro e o botão **Restaurar um backup…**:

1. O backup escolhido é verificado. Um arquivo que não é um banco válido é recusado.
2. O banco atual e os arquivos que o acompanham (`-wal`, `-shm`, selo) **não são apagados**: vão para `dados/banco_com_defeito_<data>/`.
3. O backup, já copiado por inteiro para um arquivo ao lado, toma o lugar do banco, e o carregamento recomeça da conferência do selo. Se a cópia falhar, nada sai do lugar.

## 6. Fechamento pedido pelo sistema

Fechar a janela do Terminal ou desligar o Mac com o programa aberto não derruba mais o programa "a seco". Ele recebe o pedido (sinais `SIGHUP`/`SIGTERM`) e faz o fechamento completo sem perguntas: backup automático (se ligado), verificação, selo e marca de fechamento normal.

O relatório geral só é emitido nesse caso se a opção **Emitir relatórios sozinho** estiver ligada.

Uma queda de energia ou um `kill -9` continuam sendo travamentos de verdade. Para eles vale a recuperação da próxima seção.

## 7. Recuperação após travamento

### O que é salvo e quando

- **Leituras:** gravadas no banco uma a uma, no momento em que aparecem na tela.
- **Contexto da sessão:** gravado em `dados/sessao_em_andamento.json` (sessão, modo, lote, local, motivo de saída, última leitura). É atualizado a cada leitura, troca de modo, nova sessão, finalização e mudança de opção.
- **Fechamento normal:** o marcador recebe `"fechado_normalmente": true`.

### Ao abrir

`recuperacao.interrupcao_anterior` lê o marcador. Se ele existe **sem** a marca de fechamento normal, a última execução foi interrompida. Se a sessão anotada ainda está aberta no banco, a abertura mostra o quadro de recuperação, com a sessão, os brincos salvos, a última leitura e as opções em uso. As escolhas são:

- **Retomar:** a sessão volta com o mesmo modo e opções. `sessoes.interrupcoes` aumenta em 1, e o relatório da sessão registra que ela foi retomada.
- **Finalizar:** a sessão é encerrada normalmente (verificação, selo, relatório se estiver configurado para sair sozinho, e a conciliação se for conferência).

Sem uma sessão interrompida nem problema no banco, a tela inicial não pergunta nada e o programa abre direto.

### Registro de falhas graves

Uma falha de segmentação (por exemplo, dentro da janela do sistema) não pode ser capturada pelo Python. Por isso o programa liga o `faulthandler` no início: se o processo morrer assim, a pilha de chamadas de todas as threads vai para `dados/travamentos.log`, para diagnóstico.

### Testado com queda de verdade

O teste `test_retomar_depois_de_sigkill` faz o seguinte:
1. Inicia um processo separado que faz entradas e saídas.
2. Mata esse processo com `SIGKILL`, que equivale a uma queda de energia: ele não tem chance de fechar nada.
3. Confere:
   - o travamento é detectado;
   - as leituras feitas antes da queda continuam gravadas;
   - o banco continua íntegro;
   - a retomada volta no modo e no motivo certos;
   - a próxima leitura continua na mesma sessão;
   - depois de um fechamento normal, o aviso não aparece mais.
