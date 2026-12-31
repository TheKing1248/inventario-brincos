# Arquitetura: como o software funciona por dentro

## 1. Visão geral

```
 ┌────────┐ notificações ┌─────────────┐  fila   ┌───────────────────┐  JSON  ┌──────────────────┐
 │ Bastão │ ───────────▶ │ thread BLE  │ ──────▶ │ thread "programa" │ ◀────▶ │ página (HTML/JS) │
 └────────┘ Bluetooth LE │ asyncio     │         │ Programa          │ Ponte  │ janela própria   │
                         └─────────────┘         └─────────┬─────────┘        └──────────────────┘
                                                           │ chama
                                           ┌───────────────▼──────────────┐
                                           │ estoque.py, rebanho.py, ...  │
                                           └───────────────┬──────────────┘
                                                           │ grava (transação)
                                           ┌───────────────▼──────────────┐
                                           │ armazenamento/ (SQLite, WAL) │
                                           └──────────────────────────────┘
```

As threads:

- **Do Bluetooth:** roda um laço `asyncio` com a biblioteca `bleak`. Procura e conecta ao bastão, recebe as notificações, monta as linhas de texto e extrai o número do brinco. Ela **nunca** mexe na tela nem no banco: só coloca eventos numa fila.
- **Do cabo USB:** procura a porta serial do bastão a cada segundo e, quando o cabo está ligado, lê as linhas. Só escuta: não envia nada ao bastão. Também só coloca eventos na fila.
- **"programa"** (`ponte.py`): a única que usa o banco e o estado do programa. Atende os pedidos da página, um de cada vez, e entre eles esvazia a fila do bastão (a cada 50 ms).
- **Principal:** é da janela do sistema (pywebview, que usa o WebKit no Mac e no Linux, e o Edge WebView2 no Windows). Não roda nada do programa.
- **Da página:** o pywebview chama cada método da `Ponte` numa thread nova; o método passa o pedido para a thread "programa" e espera a resposta.

O SQLite só pode ser usado pela thread que abriu a conexão. Concentrar tudo numa thread só resolve isso e dispensa travas.

## 2. Módulos

```
inventario/
├── __init__.py            versão e mapa do pacote
├── __main__.py            python -m inventario  →  interface.janela.main()
├── caminhos.py            onde ficam os arquivos (dados/, banco, config, log)
├── configuracao.py        Configuracao(dict): preferências em config.json (gravação atômica)
├── arquivos.py            gravar_json_atomico(): grava em arquivo temporário + os.replace
├── registro.py            logging: arquivo rotativo + memória (para o modo debug)
├── identificacao.py       tipos de brinco, cores, chaves, validação, formatação
├── estoque.py             REGRAS: o que uma leitura faz em cada modo
├── rebanho.py             REGRAS do módulo Rebanho: animais, fazendas, brincos aplicados, linha do tempo
├── venda.py               REGRAS da venda de gado; ver VENDA.md
├── pesagem.py             REGRAS da pesagem sem número (Só pesar); ver VENDA.md
├── preco.py               a conta do preço: arroba, kg vivo, cabeça
├── balanca/               a balança S3: protocolo, cabo USB, Bluetooth, quando um peso vale e como aprender o formato
├── manejo.py              REGRAS dos manejos: IATF em etapas, remédio, vacina, cura; ver MANEJO.md
├── idade.py               nascimento e idade: "8 meses" vira o mês de nascimento
├── conjuntos.py           as listas de manejo guardadas
├── pontos.py              REGRAS dos pontos da fazenda marcados com o GPS do celular; ver PONTOS.md
├── exportacao.py          pacote de planilhas (perfis e manejos) para outro sistema, com SHA-256
├── contagem.py            REGRAS da contagem do rebanho (balanço): esperados, contados, faltando, de fora
├── relatorios.py          monta os relatórios HTML (independe da interface)
├── recuperacao.py         marcador de sessão em andamento e registro de travamentos
├── celular_bluetooth.py   troca direta com o aplicativo Android: procura, conecta e passa os arquivos
├── bastao/
│   ├── protocolo.py       como interpretar o texto do bastão (UUIDs, regex, código de verificação)
│   ├── leitor.py          LeitorBastao: junta Bluetooth e cabo USB para a interface
│   ├── conexao_usb.py     LeitorUSB: thread que lê a porta serial do cabo
│   ├── porta_unix.py      achar e abrir essa porta no macOS e no Linux
│   ├── porta_windows.py   o mesmo no Windows
│   └── conexao_ble.py     LeitorBLE: thread asyncio, busca, conexão, reconexão
├── armazenamento/
│   ├── esquema.py         tabelas, índices e migrações
│   ├── banco.py           Banco: consultas, transações, backup, restauração, selo
│   ├── integridade.py     integrity_check, consistência, hash SHA-256, selo
│   ├── celular.py         trocar dados com o aplicativo Android
│   ├── divergencias.py    o que mudou nos dois lados, à espera da escolha
│   └── planilhas.py       exportar/importar CSV
└── interface/
    ├── janela.py          main(): cria a janela, trava de instância única, fechamento e sinais do sistema
    ├── ponte.py           Ponte: o que a página pode chamar; a thread do programa
    ├── inicio.py          preparação ao abrir; só pergunta se houver algo a decidir (Inicio)
    ├── programa.py        Programa: página na tela, painel, sessões, destino das leituras, fechamento
    ├── acoes.py           @acao marca o que a página pode pedir; Recado é o erro que vira aviso
    ├── paginas/           o que cada página mostra (dados) e o que cada botão faz: estoque (Entrada, Saída e
    │                      Conferência), brincos, resultado, sessoes, monitor, identificar, transferir, contagem,
    │                      animais, fazendas, celular, diferencas, pontos
    ├── janelas.py         o mesmo para as fichas e janelinhas: brinco, lote, animal, backup, relatórios, debug…
    ├── textos.py          cor, som e frase de cada resultado; o número em partes, para destacar o final
    ├── emissao.py         quando e onde salvar os relatórios
    ├── backup.py          backup e restauração pedidos pela tela
    ├── util.py            datas, mostrar um arquivo na pasta, tocar som
    └── web/               a aparência: index.html, estilo.css, pecas.js (peças), telas.js (páginas),
                           janelas.js (janelinhas), app.js (liga tudo, teclado) e a fonte Archivo
```

**Regra de dependência:** as camadas de baixo não conhecem as de cima.

- `armazenamento/`, `estoque.py`, `identificacao.py`, `relatorios.py` e `bastao/` não importam nada da interface. Por isso são testáveis sem abrir janela.
- A interface nunca executa SQL diretamente: sempre chama métodos do `Banco` ou funções de `estoque`.

## 3. O caminho de uma leitura, passo a passo

1. **Bastão → Bluetooth ou cabo USB.** O bastão lê o chip e envia por notificação BLE (característica `FFE1`) uma linha como `UFDXB    901 025000195597*BBC5\r`. A linha pode chegar em vários pedaços.
2. **`MontadorDeLinhas`** (usado por `LeitorBLE` e `LeitorUSB`) junta os pedaços e separa as linhas pelo `\r`/`\n`. Se uma linha ficar sem terminador por 0,5 s, ela é processada assim mesmo (`descarregar`).
3. **`protocolo.problema_da_linha`** confere o código de verificação depois do `*`. Se não bater, a linha vira `("recusada", linha, motivo)`: a tela avisa para passar o bastão de novo e nada é gravado. **`extrair_tag`** acha os 15 dígitos, `901025000195597`. **`extrair_tipo`** acha o tipo do chip, `FDXB`.
4. **Fila.** A thread coloca `("bruto", linha)` (para a página Monitor) e `("tag", número, tipo, linha)` na fila.
5. **`Programa.processar_fila`** (thread "programa") retira o evento. Um erro num evento é registrado e mostrado em vermelho, mas **nunca para o laço**: a leitura do bastão continua.
6. **`Programa.leitura_do_bastao`** entrega a leitura à página que está na tela. Nas páginas do Rebanho ela não vira leitura de estoque. Em Brincos e em Sessões anteriores ela é só consulta. Em Entrada, Saída e Conferência segue para **`Programa.registrar_tag`**:
   - ignora a mesma tag repetida em menos de 1,5 s (o bastão às vezes manda duas vezes);
   - cria uma sessão se não houver uma aberta neste modo; a de outro modo é finalizada aqui, e não ao trocar de tela (`_garantir_sessao`);
   - chama `estoque.processar_leitura`.
7. **`estoque.processar_leitura`**, dentro de **uma transação** (`with banco.transacao()`):
   - vê se o brinco já foi lido nesta sessão;
   - aplica a regra do modo (tabela abaixo);
   - grava a leitura na tabela `leituras` com o resultado.

   Se algo falhar no meio, nada é gravado. Assim não existe brinco que muda de situação sem registro de leitura.
8. **`Programa._registrar_estado`** atualiza `dados/sessao_em_andamento.json` (recuperação após travamento).
9. **`Programa.mostrar`** monta o painel (cor, frase, número) e toca o som. A `Ponte` acorda a página, que estava parada em `esperar`; ela pede o estado novo e redesenha só o que mudou.
10. `registrar_tag` guarda em `Programa.registros` o número da leitura e como o brinco era antes, para a tela poder apagá-la (`Banco.desfazer_leituras`, numa transação).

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
| `situacao_em` | quando a situação mudou. Decide, na troca com o celular, se vale a leitura do campo ou o que está aqui. Vazia em registros antigos: vale `atualizado_em` |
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

**`temperaturas`**: chip, temperatura em °C e quando, para as leituras que trouxeram a temperatura, em qualquer tela.

| coluna | descrição |
|---|---|
| `id`, `sessao_id`, `tag`, `lido_em` | |
| `tipo_chip` | FDXB, HDX… |
| `bruto` | a linha original enviada pelo bastão |
| `repetida` | 1 se já tinha sido lido nesta sessão |
| `resultado` | um dos resultados da tabela da seção 3 |

Índices: `ix_leituras_sessao (sessao_id, tag)` e `ix_leituras_tag (tag, lido_em)`, este para a última leitura de cada brinco.

**Módulo Rebanho:** `fazendas`, `animais`, `animal_brincos`, `eventos_animal`, `contagens` e `contagem_itens`, descritas em [REBANHO.md](REBANHO.md), seção 5; `iatf`, `manejos`, `manejo_animais`, `manejo_telas` e `conjuntos`, em [MANEJO.md](MANEJO.md), seção 4; `pontos`, em [PONTOS.md](PONTOS.md).

### Migrações

Um banco de uma versão anterior ganha as tabelas novas ao ser aberto. Antes disso, `Banco._guardar_copia_antes_de_atualizar` guarda uma cópia dele ao lado, uma única vez: `.antes-do-rebanho` ou `.antes-do-manejo`.

Colunas novas são adicionadas com `ALTER TABLE` ao abrir o banco (`esquema.MIGRACOES`). Um banco criado por uma versão antiga é atualizado sozinho, e backups antigos restaurados também. `esquema.VERSAO_DO_ESQUEMA` fica gravada no banco: aumente-a ao mudar tabelas ou colunas, para que uma versão antiga do programa recuse o banco novo.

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

- Depois de conectar ao `RFID_UART`, **`_conversar`** envia três pedidos, um de cada vez: versão, hora e bateria (de novo a cada 5 minutos). A resposta não diz a qual pedido pertence, então o primeiro pedido sem resposta encerra a conversa. A conexão e as leituras não dependem dela. As respostas são separadas das linhas de leitura em `_recebeu`.
- **`apagar_guardadas(confirmadas)`** conta as leituras, confere com o número que o usuário confirmou, apaga e conta de novo. O resultado chega pela fila, no evento `guardadas`. Quem pergunta é a janela `ApagarGuardadas`; nenhum outro lugar chama este método.

### Cabo USB (`bastao/conexao_usb.py`) e a junção dos dois (`bastao/leitor.py`)

- `LeitorUSB` só abre a porta que o sistema diz ser do conversor do bastão (`ioreg` no macOS, `/sys` no Linux, a lista de portas COM no Windows) (CH340, `1a86:7523`). Outros aparelhos seriais não são tocados. Se não der para conferir, não abre nenhuma.
- A porta é aberta só para leitura e com exclusividade, em 115200 8N1. No macOS e no Linux usa apenas a biblioteca padrão do Python (`termios`); no Windows, `pyserial`.
- `LeitorBastao` é o que a interface usa. Com o cabo e o Bluetooth ligados, a mesma leitura pode chegar pelos dois: só a primeira passa. Enquanto o cabo funciona, a situação do Bluetooth não aparece na tela.
- A conexão do cabo segue a opção **Conectar ao bastão ao abrir**. **Desconectar o bastão** larga os dois; **Conectar bastão** volta a usar os dois.

## 7. Interface (`interface/`)

As telas são uma página HTML numa janela própria, aberta pelo **pywebview**. Não há navegador, servidor nem internet: `janela.pagina()` junta estilos, código e fonte num texto só e entrega à janela.

### Como a página e o programa conversam

A página usa os métodos da `Ponte`:

| Método | O que faz |
|---|---|
| `chamar(ação, dados, conhecido)` | executa uma ação e devolve, em JSON, `{valor, erro, versao, estado}` |
| `esperar(versao)` | só volta quando houver algo novo, como uma leitura do bastão |
| `escolher_arquivo(tipo, …)` | janelas do sistema para abrir, salvar e escolher pasta |
| `tingir(cor)` | no Mac, a barra de título acompanha a cor da tela |

- **O estado manda.** `Programa.estado()` descreve a tela inteira: página, painel, janelinhas abertas, situação do bastão. A página desenha o que recebe e não decide nada. O conteúdo da página, que pode ser uma lista grande, só vai junto quando mudou (`conteudo_n`).
- **Só ações.** O nome diz o alvo: `app.abrir`, `pagina.finalizar`, `janela:7.salvar`. Só métodos marcados com `@acao` são aceitos. `Recado` e `ErroRebanho` viram aviso na tela; qualquer outro erro vai também para o log.
- **Para criar uma página:** uma classe em `paginas/` com `dados()` e suas ações, registrada em `Programa.paginas`, e um desenho em `TELAS`, no `telas.js`. Para uma janelinha, uma classe em `janelas.py` e um desenho em `JANELAS`, no `janelas.js`.
- **Texto na página** é sempre inserido como texto, nunca como HTML: uma descrição com `<script>` aparece escrita e não é executada.

### Abertura e fechamento

- **`main()`** bloqueia os sinais de encerramento (abaixo), tenta a **trava de instância única** (`fcntl.flock` em `dados/.programa_aberto`), liga o registro de travamentos (`faulthandler`) e abre a janela.
- **`Inicio`** executa as etapas de carregamento uma por vez e entrega uma `Preparacao` (configuração, banco aberto e verificado, escolhas do usuário, dados de uma eventual interrupção) para o `Programa`.
- **Banco que não abre:** a abertura oferece **Restaurar um backup…**. `banco.substituir_por_backup` verifica o backup, guarda os arquivos atuais numa pasta `banco_com_defeito_<data>` e põe o backup no lugar; o carregamento recomeça.
- **Fechar** (botão vermelho, Cmd+Q, Dock) dispara `closing`, que espera `Programa.sair`: backup automático, verificação, selo e marca de fechamento normal. Se o backup automático falhar, a janela continua aberta e pergunta.
- **`Programa.sair`** roda uma vez só e sempre termina: um erro num passo é registrado e os seguintes continuam.
- **Encerramento pelo sistema:** fechar a janela do Terminal manda `SIGHUP` e desligar o Mac manda `SIGTERM`. A thread principal está dentro da janela do sistema e não roda funções Python de sinal. Por isso os dois sinais ficam bloqueados e uma thread só espera por eles (`signal.sigwait`); ela faz o fechamento completo sem perguntas. No Windows não há esses sinais: o aviso de que a janela preta foi fechada chega por `SetConsoleCtrlHandler`.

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
- **Memória:** `MemoriaHandler` guarda os últimos 5.000 registros, protegidos por trava. A janela de debug lê deles (`desde(último)`) a cada 500 ms.
- **Nível:** com o modo debug ligado, o nível vai para DEBUG. Desligado, fica em INFO.

## 9. Relatórios (`relatorios.py`)

- Os relatórios são funções puras: recebem o `Banco` e devolvem HTML.
- **Todo texto vindo do banco passa por `html.escape`**: uma descrição com `<script>` aparece como texto e não é executada.
- `salvar` grava com data e hora no nome, então nunca sobrescreve, e limpa caracteres do nome.
- `interface/emissao.py` decide quando gerar (fim de sessão, fechamento) e onde salvar.

## 10. Configuração

`dados/config.json` é gravado de forma atômica. Se o arquivo estiver ilegível, ele é renomeado para `config.json.ilegivel`, o erro vai para o log e o programa segue com os padrões.

| chave | significado |
|---|---|
| `endereco`, `nome` | bastão escolhido |
| `som`, `debug`, `conectar_auto` | itens do botão ••• |
| `pagina` | a última página usada, aberta ao iniciar |
| `modo`, `entrada_lote`, `entrada_local`, `motivo_saida` | modo e opções |
| `rapido_cor` | última cor escolhida para os brincos digitados |
| `pasta_backup`, `backup_auto`, `ultimo_backup` | backup |
| `relatorio_sessao_auto`, `relatorio_geral_auto`, `abrir_relatorio`, `pasta_relatorios` | relatórios |

## 11. Ambiente de execução

- **Python:** 3.10 ou mais novo.
- **Dependências:** `bleak` 3.1.0 (Bluetooth) e `pywebview` 6.2.1 (janela), com as dependências deles em versões fixas em `requirements.txt`.
- **Dependências de cada sistema:** separadas em `requirements.txt` com `sys_platform`. No Linux, a janela usa pacotes do sistema (GTK e WebKit), por isso o `.venv` é criado com `--system-site-packages`.
- **Lançadores** `Iniciar Inventário.command`, `iniciar-windows.bat` e `iniciar-linux.sh`:
  - confere o Python;
  - cria `.venv` na primeira vez;
  - **confere `import bleak, webview` toda vez**, refazendo uma instalação interrompida;
  - abre com `python -m inventario`.
- **Permissão de Bluetooth:** o macOS concede ao app que inicia o processo (o Terminal). Um processo iniciado por outro programa sem essa permissão é encerrado pelo sistema ao tentar usar o Bluetooth.
