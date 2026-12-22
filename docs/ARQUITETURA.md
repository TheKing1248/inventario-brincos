# Arquitetura: como o software funciona por dentro

## 1. Visão geral

```
            Bluetooth LE                     fila (queue.Queue)
 ┌────────┐  notificações  ┌──────────────┐  ("tag", ...)   ┌──────────────────┐
 │ Bastão │ ─────────────▶ │ thread BLE   │ ──────────────▶ │ thread principal │
 └────────┘   texto/linha  │ asyncio+bleak│  ("status", ..) │ Tkinter (janela) │
                           └──────────────┘                 └────────┬─────────┘
                                                                     │ chama
                                              ┌──────────────────────▼───────┐
                                              │ estoque.py (regras dos modos)│
                                              └──────────────────────┬───────┘
                                                                     │ grava (transação)
                                              ┌──────────────────────▼───────┐
                                              │ armazenamento/ (SQLite, WAL) │
                                              └──────────────────────────────┘
```

O programa tem **três threads**:

- **Thread do Bluetooth:** roda um laço `asyncio` com a biblioteca `bleak`. Procura e conecta ao bastão, recebe as notificações, monta as linhas de texto e extrai o número do brinco. Ela **nunca** mexe na janela nem no banco: só coloca eventos numa fila.
- **Thread do cabo USB:** procura a porta serial do bastão a cada segundo e, quando o cabo está ligado, lê as linhas. Só escuta: não envia nada ao bastão. Também só coloca eventos na fila.
- **Thread principal:** roda o Tkinter. A cada 100 ms, `_processar_fila` esvazia a fila e trata cada evento. Interface e banco de dados só são acessados por aqui.

Isso evita os problemas clássicos de concorrência. O Tkinter e o SQLite não são seguros para uso entre threads, e cada um fica numa thread só.

## 2. Módulos

```
inventario/
├── __init__.py            versão e mapa do pacote
├── __main__.py            python -m inventario  →  interface.janela_principal.main()
├── caminhos.py            onde ficam os arquivos (dados/, banco, config, log)
├── configuracao.py        Configuracao(dict): preferências em config.json (gravação atômica)
├── arquivos.py            gravar_json_atomico(): grava em arquivo temporário + os.replace
├── registro.py            logging: arquivo rotativo + memória (para o modo debug)
├── identificacao.py       tipos de brinco, cores, chaves, validação, formatação
├── estoque.py             REGRAS: o que uma leitura faz em cada modo
├── rebanho.py             REGRAS do módulo Rebanho: animais, fazendas, brincos aplicados, linha do tempo
├── contagem.py            REGRAS da contagem do rebanho (balanço): esperados, contados, faltando, de fora
├── relatorios.py          monta os relatórios HTML (independe da interface)
├── recuperacao.py         marcador de sessão em andamento e registro de travamentos
├── bastao/
│   ├── protocolo.py       como interpretar o texto do bastão (UUIDs, regex, código de verificação)
│   ├── leitor.py          LeitorBastao: junta Bluetooth e cabo USB para a interface
│   ├── conexao_usb.py     LeitorUSB: thread que lê a porta serial do cabo
│   └── conexao_ble.py     LeitorBLE: thread asyncio, busca, conexão, reconexão
├── armazenamento/
│   ├── esquema.py         tabelas, índices e migrações
│   ├── banco.py           Banco: consultas, transações, backup, restauração, selo
│   ├── integridade.py     integrity_check, consistência, hash SHA-256, selo
│   └── planilhas.py       exportar/importar CSV
└── interface/
    ├── __init__.py        localiza as bibliotecas Tcl/Tk (Python standalone)
    ├── inicio.py          tela de carregamento; só pergunta se houver algo a decidir (TelaInicial)
    ├── janela_principal.py App: monta a janela e coordena tudo
    ├── lateral.py         barra lateral: as oito tarefas, a situação do bastão e "Mais opções"
    ├── componentes.py     peças comuns: Cabecalho, MenuMais, Acoes, Segmentos, SeletorDeCor, Resultado, PainelLeitura
    ├── tema.py            cores, sons, textos de cada resultado, tabela padrão
    ├── util.py            datas, abrir no Finder, tocar som, escolher CSV
    ├── abas/              páginas do Estoque: estoque (Entrada, Saída e Conferência), cadastro (Brincos),
    │                      conferencia (Resultado), historico (Sessões anteriores), monitor
    ├── rebanho/           páginas do Rebanho: identificar, transferir, contagem, animais, fazendas; e a ficha
    └── dialogos/          editar brinco, lote (vários em sequência), escolher bastão, lidos fora do estoque,
                           banco de dados/backup, relatórios, debug
```

**Regra de dependência:** as camadas de baixo não conhecem as de cima.

- `armazenamento/`, `estoque.py`, `identificacao.py`, `relatorios.py` e `bastao/` não importam nada da interface. Por isso são testáveis sem abrir janela.
- A interface nunca executa SQL diretamente: sempre chama métodos do `Banco` ou funções de `estoque`.

## 3. O caminho de uma leitura, passo a passo

1. **Bastão → Bluetooth ou cabo USB.** O bastão lê o chip e envia por notificação BLE (característica `FFE1`) uma linha como `UFDXB    901 025000195597*BBC5\r`. A linha pode chegar em vários pedaços.
2. **`MontadorDeLinhas`** (usado por `LeitorBLE` e `LeitorUSB`) junta os pedaços e separa as linhas pelo `\r`/`\n`. Se uma linha ficar sem terminador por 0,5 s, ela é processada assim mesmo (`descarregar`).
3. **`protocolo.problema_da_linha`** confere o código de verificação depois do `*`. Se não bater, a linha vira `("recusada", linha, motivo)`: a tela avisa para passar o bastão de novo e nada é gravado. **`extrair_tag`** acha os 15 dígitos, `901025000195597`. **`extrair_tipo`** acha o tipo do chip, `FDXB`.
4. **Fila.** A thread coloca `("bruto", linha)` (para a página Monitor) e `("tag", número, tipo, linha)` na fila.
5. **`App._processar_fila`** (thread principal) retira o evento. Um erro num evento é registrado e mostrado em vermelho, mas **nunca para o laço**: a leitura do bastão continua.
6. **`App.leitura_do_bastao`** entrega a leitura à página que está na tela. Nas páginas do Rebanho ela não vira leitura de estoque. Em Brincos e em Sessões anteriores ela é só consulta. Em Entrada, Saída e Conferência segue para **`App.registrar_tag`**:
   - ignora a mesma tag repetida em menos de 1,5 s (o bastão às vezes manda duas vezes);
   - cria uma sessão se não houver uma aberta neste modo; a de outro modo é finalizada aqui, e não ao trocar de tela (`_garantir_sessao`);
   - chama `estoque.processar_leitura`.
7. **`estoque.processar_leitura`**, dentro de **uma transação** (`with banco.transacao()`):
   - vê se o brinco já foi lido nesta sessão;
   - aplica a regra do modo (tabela abaixo);
   - grava a leitura na tabela `leituras` com o resultado.

   Se algo falhar no meio, nada é gravado. Assim não existe brinco que muda de situação sem registro de leitura.
8. **`App._registrar_estado`** atualiza `dados/sessao_em_andamento.json` (recuperação após travamento).
9. **`App._mostrar_resultado`** pinta o painel e toca o som. **`atualizar_tudo`** redesenha só a página que está na tela; as outras se atualizam ao serem abertas.
10. `registrar_tag` guarda em `App.registros` o número da leitura e como o brinco era antes, para a tela poder apagá-la (`Banco.desfazer_leituras`, numa transação).

### Regras de cada modo (`estoque.py`)

| Modo | Situação do brinco | Ação | Resultado |
|---|---|---|---|
| qualquer | já lido nesta sessão | nada | `ja_lido` |
| entrada | não cadastrado | cadastra como `ativo` (com lote/local da tela) | `adicionado` |
| entrada | cadastrado e fora do estoque | volta a `ativo` | `readicionado` |
| entrada | já `ativo` | nada | `ja_no_estoque` |
| saída | `ativo` | situação = motivo (removido/vendido/morto/perdido) | `removido` |
| saída | já fora | nada | `ja_fora` |
| saída | não cadastrado | nada | `nao_cadastrado` |
| conferência | `ativo` | nada (conta como presente) | `encontrado` |
| conferência | fora do estoque | nada | `inativo` |
| conferência | não cadastrado | nada | `nao_cadastrado` |

A **conciliação** da conferência (`Banco.conciliacao`) cruza os brincos `ativo` com os lidos na sessão. Ela pode ser filtrada por lote, local e tipo e devolve encontrados, faltando, não cadastrados e lidos fora do estoque.

## 4. Identificação dos brincos (`identificacao.py`)

| Tipo | Chave no banco | Exibição | Validação |
|---|---|---|---|
| eletrônico (chip) | 15 dígitos: `901025000195597` | `901 025000195597` | exatamente 15 dígitos |
| visual (laser) | `V-COR-NÚMERO`: `V-AZUL-0077` | `Azul nº 0077` | cor da lista + número de 1 a 20 caracteres alfanuméricos |

- Cores, nesta ordem: as primárias (Amarelo, Azul, Vermelho) e depois Verde, Laranja, Branco, Preto, Rosa e Roxo.
- A função `chave_valida` é registrada **dentro do SQLite** (`create_function`). Assim a verificação de consistência usa no banco exatamente a mesma regra do Python.

## 5. Banco de dados (SQLite)

O arquivo é `dados/inventario.db`, em modo **WAL** (*write-ahead log*): leituras e escritas não se bloqueiam, e o arquivo resiste melhor a quedas.

### Tabelas

**`brincos`**: um registro por brinco.

| coluna | descrição |
|---|---|
| `id` | inteiro, chave primária |
| `tag` | chave única: 15 dígitos ou `V-COR-NÚMERO` |
| `tipo` | `eletronico` ou `visual` |
| `cor`, `numero_visual` | para brincos visuais (o número visual também pode ser usado em chips) |
| `descricao`, `lote`, `local`, `observacao` | texto livre |
| `status` | `ativo` (em estoque), `removido`, `vendido`, `morto`, `perdido` |
| `criado_em`, `atualizado_em` | `AAAA-MM-DD HH:MM:SS` |

**`sessoes`**: cada período de leitura.

| coluna | descrição |
|---|---|
| `id`, `nome`, `local` | |
| `modo` | `entrada`, `saida` ou `conferencia` |
| `inicio`, `fim` | `fim` nulo = sessão aberta (no máximo uma) |
| `interrupcoes` | quantas vezes foi retomada após travamento |

**`leituras`**: cada leitura, inclusive as repetidas (trilha de auditoria).

| coluna | descrição |
|---|---|
| `id`, `sessao_id`, `tag`, `lido_em` | |
| `tipo_chip` | FDXB, HDX… |
| `bruto` | a linha original enviada pelo bastão |
| `repetida` | 1 se já tinha sido lido nesta sessão |
| `resultado` | um dos resultados da tabela da seção 3 |

Índice: `ix_leituras_sessao (sessao_id, tag)`.

**Módulo Rebanho:** `fazendas`, `animais`, `animal_brincos`, `eventos_animal`, `contagens` e `contagem_itens`. Estão descritas em [REBANHO.md](REBANHO.md), seção 5.

### Migrações

Um banco só com o estoque (versão 1) ganha as tabelas do Rebanho ao ser aberto. Antes disso, `Banco._guardar_copia_antes_do_rebanho` guarda uma cópia dele ao lado, uma única vez.

Colunas novas são adicionadas com `ALTER TABLE` ao abrir o banco (`esquema.MIGRACOES`). Um banco criado por uma versão antiga é atualizado sozinho, e backups antigos restaurados também.

### Transações

Cada método de escrita do `Banco` grava sozinho (`commit`), **a menos que** esteja dentro de `with banco.transacao():`. Aí tudo é gravado junto no fim, ou desfeito (`rollback`) se der erro. Transações aninhadas são suportadas por contador.

Usam transação:
- `processar_leitura`;
- `definir_situacao` (ações da janela "lidos fora do estoque");
- `importar_cadastro`.

### Segurança do SQL

Todo valor vai como parâmetro (`?`), nunca colado no texto do SQL. Os únicos nomes montados dinamicamente (colunas) vêm de listas fixas no código (`CAMPOS_BRINCO` e a lista branca de `agrupar_brincos`).

## 6. Bluetooth (`bastao/conexao_ble.py`)

- `LeitorBLE` cria a própria thread com um laço `asyncio`. Os métodos públicos (`procurar`, `conectar`, `desconectar`, `encerrar`) só **agendam** trabalho nesse laço e voltam na hora: a janela nunca espera o Bluetooth.
- **`_trocar(endereco)`** cancela a conexão atual **e espera ela terminar** antes de abrir outra. Assim o aviso "desconectado" da antiga nunca chega depois do "conectado" da nova. Ele também limpa o buffer.
- **`_manter_conexao`** é um laço de reconexão: acha o aparelho, conecta, ativa as notificações e espera. Se cair, tenta de novo a cada 2 s.
- Para descobrir por onde os dados chegam, ele usa o serviço/característica conhecidos (`FFE0`/`FFE1`). Se não existirem, ativa notificação em **todas** as características que notificam, o que facilita suportar outros bastões.

### Cabo USB (`bastao/conexao_usb.py`) e a junção dos dois (`bastao/leitor.py`)

- `LeitorUSB` só abre a porta que o macOS (`ioreg`) diz ser do conversor do bastão (CH340, `1a86:7523`). Outros aparelhos seriais não são tocados. Se não der para conferir, não abre nenhuma.
- A porta é aberta só para leitura e com exclusividade, em 115200 8N1. Usa apenas a biblioteca padrão do Python (`termios`).
- `LeitorBastao` é o que a interface usa. Com o cabo e o Bluetooth ligados, a mesma leitura pode chegar pelos dois: só a primeira passa. Enquanto o cabo funciona, a situação do Bluetooth não aparece na barra lateral.
- A conexão do cabo segue a opção **Conectar ao bastão ao abrir**. **Desconectar o bastão** larga os dois; **Procurar bastão** volta a usar os dois.

## 7. Interface (`interface/`)

- **`main()`**:
  1. cria a janela raiz escondida;
  2. tenta a **trava de instância única** (`fcntl.flock` em `dados/.programa_aberto`);
  3. liga o registro de travamentos (`faulthandler`);
  4. passa a atender os sinais de encerramento do sistema (`atender_sinais_de_encerramento`);
  5. mostra a `TelaInicial`.
- **Encerramento pelo sistema:** fechar a janela do Terminal manda `SIGHUP` e desligar o Mac manda `SIGTERM`. O sinal só anota o pedido. Uma verificação periódica na thread da interface chama `App.sair(silencioso=True)`, que faz o fechamento completo (backup automático, verificação, selo, marca de fechamento normal) sem abrir nenhuma pergunta.
- **`App.sair`** roda uma vez só (um segundo clique em fechar é ignorado) e sempre termina: um erro num passo é registrado e os passos seguintes continuam.
- **Banco que não abre:** se a `TelaInicial` falhar ao abrir o banco, ela oferece **Restaurar um backup…**. `banco.substituir_por_backup` verifica o backup, guarda os arquivos atuais numa pasta `banco_com_defeito_<data>` e põe o backup no lugar; o carregamento recomeça.
- **`TelaInicial`** executa as etapas de carregamento uma por vez, com `after`, para a janela continuar respondendo. Ela entrega um objeto `Preparacao` (configuração, banco aberto e verificado, escolhas do usuário, dados de uma eventual interrupção) para a janela principal.
- **`App`** monta a janela, recebe a `Preparacao` e coordena bastão, páginas, sessões e diálogos.
- **Páginas** são `ttk.Frame` com `titulo` e `atualizar()`. As tabelas usam a chave do brinco como identificador da linha.
- **Diálogos** são funções `abrir(app, …)` em módulos separados.

### Detalhe de macOS: foco das janelas

`App.ativar_janela` apenas dá foco (`focus_force`), sem `lift()`/`raise` nem `-topmost`. No Tk 8.6.12 com macOS recente, trazer a janela para a frente derrubou o programa com falha de segmentação (veja o [histórico](HISTORICO_DO_DESENVOLVIMENTO.md)). Os diálogos aparecem na frente por serem `transient` da janela principal.

### Páginas

`App.paginas` liga o nome de cada página ao quadro dela, e `App.abrir(nome)` põe a página na tela, marca a linha na barra lateral e guarda a escolha em `config.json` (`pagina`). Entrada, Saída e Conferência são **o mesmo quadro** (`TelaEstoque`): o que muda é o modo. Uma página pode ter `focar()`, chamado ao abrir, para o cursor já ficar no campo certo.

As páginas `resultado`, `fazendas`, `historico` e `monitor` não têm linha na barra: chega-se a elas pelas outras páginas ou por "Mais opções".

`Cabecalho.mais` é o botão "•••" da página: cada item diz se está visível, e o botão some quando não há nenhum. `tema.arrumar` tira da tabela as colunas sem valor e, onde pedido, a própria tabela vazia.

`Acoes` (em `componentes.py`) guarda os botões de um cabeçalho ou de uma lista e só mostra os que servem naquele momento.

## 8. Registro (logging) e modo debug

Os loggers formam uma hierarquia:

| logger | o que registra |
|---|---|
| `inventario.bastao` | bastão: Bluetooth e cabo USB |
| `inventario.sql` | banco (cada comando SQL aparece em nível DEBUG, via `set_trace_callback`) |
| `inventario.estoque` | regras |
| `inventario.app` | interface |
| `bleak` | a biblioteca de Bluetooth |

Para onde vai cada registro:

- **Arquivo:** `dados/inventario.log`, rotativo (3 × 1 MB).
- **Memória:** `MemoriaHandler` guarda os últimos 5.000 registros, protegidos por trava. A janela de debug lê deles (`desde(último)`) a cada 300 ms.
- **Nível:** com o modo debug ligado, o nível vai para DEBUG. Desligado, fica em INFO.

## 9. Relatórios (`relatorios.py`)

- Os relatórios são funções puras: recebem o `Banco` e devolvem HTML.
- **Todo texto vindo do banco passa por `html.escape`**: uma descrição com `<script>` aparece como texto e não é executada.
- `salvar` grava com data e hora no nome, então nunca sobrescreve, e limpa caracteres do nome.
- `interface/dialogos/relatorios.py` decide quando gerar (fim de sessão, fechamento) e onde salvar.

## 10. Configuração

`dados/config.json` é gravado de forma atômica. Se o arquivo estiver ilegível, ele é renomeado para `config.json.ilegivel`, o erro vai para o log e o programa segue com os padrões.

| chave | significado |
|---|---|
| `endereco`, `nome` | bastão escolhido |
| `som`, `debug`, `conectar_auto` | itens de "Mais opções" |
| `pagina` | a última página usada, aberta ao iniciar |
| `modo`, `entrada_lote`, `entrada_local`, `motivo_saida` | modo e opções |
| `rapido_cor` | última cor escolhida para os brincos digitados |
| `pasta_backup`, `backup_auto`, `ultimo_backup` | backup |
| `relatorio_sessao_auto`, `relatorio_geral_auto`, `abrir_relatorio`, `pasta_relatorios` | relatórios |

## 11. Ambiente de execução

- **Python:** 3.10 ou mais novo com Tkinter. Testado em 3.10.8 (Tk 8.6.12) e **3.13.5 (Tk 8.6.14)**. O 3.13.5 é o recomendado, porque o Tk 8.6.12 tem problemas de clique e foco no macOS recente.
- **Dependência única:** `bleak` 3.1.0 (e as dependências dele, com versões fixas em `requirements.txt`).
- **Lançador** `Iniciar Inventário.command`:
  - confere o Python;
  - cria `.venv` na primeira vez;
  - **confere `import bleak` toda vez**, refazendo uma instalação interrompida;
  - abre com `python -m inventario`.
- **Permissão de Bluetooth:** o macOS concede ao app que inicia o processo (o Terminal). Um processo iniciado por outro programa sem essa permissão é encerrado pelo sistema ao tentar usar o Bluetooth.
