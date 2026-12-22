# Inventário de Brincos
Totalmente vibecodado, no modelo mais top da Claude, aproveite

Programa para macOS, Windows e Linux que faz o inventário de brincos de identificação de gado. Ele é feito em Python, com interface gráfica e banco de dados local, e trabalha com dois tipos de brinco:

- **Brincos eletrônicos (com chip):** lidos com um bastão RFID, por Bluetooth LE ou pelo cabo USB. O número do chip aparece na tela no momento da leitura.
- **Brincos visuais (sem chip):** numerados a laser e de várias cores, digitados com cor e número.

![Tela de Entrada](docs/imagens/entrada.png)

**A tela inteira muda de cor a cada leitura**, com o número do brinco gigante: dá para trabalhar no curral sem chegar perto do computador.

![As cores de cada resultado](docs/imagens/cores.png)

O menu no alto leva direto a cada tarefa, em dois grupos:

- **Estoque de brincos:** entrada, saída e conferência dos brincos, e a lista de todos eles.
- **Rebanho:** os animais. Cada brinco aplicado representa um animal, com chip, brinco numerado e marca de fogo, a fazenda onde está, as fazendas por onde passou e todo o histórico. Identificar o animal já dá saída no brinco. Tem também a **contagem do rebanho** para o balanço: escolhe-se a fazenda e o lote e passa-se o bastão. Ver [docs/REBANHO.md](docs/REBANHO.md).

O uso é pensado para o curral: você escolhe a tarefa e vai lendo os brincos em sequência, **sem confirmar nada no computador**. Cada resultado tem uma cor e um som.

| Tela | O que cada leitura faz |
|---|---|
| **Entrada** | coloca o brinco no estoque (e cadastra se for novo) |
| **Saída** | tira o brinco do estoque com o motivo escolhido (removido, vendido, morto, perdido) |
| **Conferência** | marca o brinco como presente; ao finalizar, mostra o que está **faltando** e deixa resolver de uma vez os lidos que não estão no estoque |
| **Brincos** | só mostra o brinco, sem mudar o estoque |

Brinco sem chip se digita na mesma tela, sem abrir janela e sem clicar: o cursor já fica no campo do número.

| Resultado da conferência | Identificar animais |
|---|---|
| ![Resultado](docs/imagens/resultado.png) | ![Identificar](docs/imagens/identificar.png) |
| **Contagem do rebanho** | **Lista de animais** |
| ![Contagem](docs/imagens/contagem.png) | ![Animais](docs/imagens/animais.png) |

## Recursos

- Conexão automática com o bastão, por **Bluetooth ou cabo USB**, e reconexão sozinha se ele desligar. Pelo cabo, é só ligar.
- **Conferência do código verificador** de cada leitura: um número que se corrompeu no caminho é recusado, com aviso para passar o bastão de novo.
- Abre direto na última tela usada; só pergunta algo se o programa caiu no meio de uma sessão ou se o banco tem problema.
- Lista de brincos com busca, edição e consulta pelo bastão.
- Importação e exportação de planilhas (CSV que abre direto no Excel).
- Histórico de sessões, que podem ser reabertas.
- Relatórios em HTML:
  - de cada sessão;
  - ao fechar o programa, com a situação geral e todos os brincos.
- Integridade do banco, verificada ao abrir, a cada sessão e ao fechar:
  - `PRAGMA integrity_check` do SQLite;
  - checagem da consistência dos dados;
  - selo SHA-256 do arquivo.
- Backup verificado numa pasta escolhida, inclusive automático, e restauração de backup.
- **Recuperação após travamento:** retoma a sessão de onde parou, sem perder leituras.
- Modo debug, que mostra tudo o que o programa faz: dados do Bluetooth, comandos SQL e ações.
- Funciona no macOS, no Windows e no Linux ([como instalar](#instalar-e-usar-no-macos-no-windows-e-no-linux)).
- Telas em HTML numa janela própria, sem navegador, internet nem servidor.
- 150 testes automatizados, rodados no GitHub nos três sistemas a cada alteração.
- Cada versão é publicada em **Releases** com o instalador `.dmg` e o hash SHA-256 dele (lista completa em `SHA256SUMS.txt`).
- Aplicativo para macOS (`.app` num `.dmg`) e versões numeradas, geradas por um comando só: [docs/VERSOES_E_EMPACOTAMENTO.md](docs/VERSOES_E_EMPACOTAMENTO.md). Histórico em [VERSOES.md](VERSOES.md).

## Instalar e usar no macOS, no Windows e no Linux

O programa é o mesmo nos três sistemas. Escolha o seu:

- [macOS](#macos)
- [Windows](#windows)
- [Linux](#linux)

**O que já foi testado em cada um:**

| | macOS | Windows | Linux |
|---|---|---|---|
| Abrir, gravar um brinco e fechar | ✅ em uso num MacBook Air, antes do ajuste para os outros sistemas; falta repetir | ✅ teste automático (Windows Server, Python 3.10 e 3.14) | ✅ teste automático (Ubuntu 24.04) |
| Bastão por Bluetooth | ✅ com o bastão real | ⚠️ ainda não testado | ⚠️ ainda não testado |
| Bastão pelo cabo USB | ⚠️ o bastão envia pelo cabo; falta testar dentro do programa | ⚠️ só simulado | ⚠️ só simulado |

Sem o bastão, dá para usar tudo digitando o número do brinco.

**Para baixar o programa** (em qualquer sistema): no alto desta página, clique no botão verde **Code** e em **Download ZIP**. Abra o ZIP e tire a pasta de dentro dele para um lugar fixo, como Documentos. Os seus dados ficam nessa pasta, em `dados`: **não a apague**.

### macOS

Há dois jeitos. O aplicativo pronto é o mais simples.

**Aplicativo pronto** (Mac com chip Apple, M1 em diante):

1. Em [Releases](https://github.com/TheKing1248/inventario-brincos/releases), baixe o arquivo `.dmg` da versão mais nova.
2. Abra o arquivo e arraste **Inventario de Brincos** para **Applications**. Se já houver um lá, escolha **Substituir**; os dados continuam.
3. Abra o programa. Se o Mac disser que o desenvolvedor não foi identificado, vá em **Ajustes do Sistema → Privacidade e Segurança** e clique em **Abrir Mesmo Assim**.
4. Quando ele perguntar do Bluetooth, clique em **Permitir**.

**Pela pasta baixada:**

1. Instale o Python 3.10 ou mais novo, de [python.org/downloads](https://www.python.org/downloads/).
2. Dê dois cliques em **`Iniciar Inventário.command`**. Na primeira vez ele instala o que falta; precisa de internet.
3. Permita o Bluetooth para o **Terminal**. Não feche a janela do Terminal enquanto usa o programa.

### Windows

Precisa do Windows 10 ou 11 (64 bits).

1. Instale o Python 3.10 ou mais novo, de [python.org/downloads](https://www.python.org/downloads/).
2. Baixe o programa e **extraia o ZIP**: botão direito nele, **Extrair Tudo**. Não funciona de dentro do ZIP.
3. Na pasta extraída, dê dois cliques em **`iniciar-windows.bat`**. Se o Windows mostrar um aviso azul, clique em **Mais informações** e em **Executar assim mesmo**.
4. Na primeira vez ele instala o que falta. Leva alguns minutos e precisa de internet. Depois o programa abre.
5. Não feche a janela preta enquanto usa o programa.

Nas próximas vezes, é só repetir o passo 3.

**Bastão por Bluetooth:** ligue o Bluetooth do Windows, ligue o bastão e, no programa, clique em **Conectar bastão**. O bastão tem de estar no modo **BLE**.

**Bastão pelo cabo:** é só ligar o cabo. Se em um minuto não aparecer **Bastão no cabo**, falta o driver **CH340**: rode o Windows Update com o cabo ligado ou instale o driver do fabricante, a WCH.

**Se a janela abrir em branco:** instale o **WebView2 Runtime**, da Microsoft. O Windows 11 já vem com ele.

### Linux

Os comandos são para Ubuntu, Debian e Linux Mint. Abra o Terminal:

1. Instale os pacotes de que a janela precisa:

   ```bash
   sudo apt install python3-venv python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1
   ```

2. Entre na pasta do programa (troque pelo lugar onde você a colocou) e abra:

   ```bash
   cd ~/Documentos/inventario-brincos-main
   bash iniciar-linux.sh
   ```

Na primeira vez ele instala o resto, com internet. Nas próximas, é só o passo 2. Se faltar algum pacote, o próprio atalho mostra o comando para instalar.

No Fedora, o passo 1 é `sudo dnf install python3-gobject gtk3 webkit2gtk4.1` (não testado).

**Bastão por Bluetooth:** ligue o Bluetooth do computador e o bastão, no modo **BLE**, e clique em **Conectar bastão**.

**Bastão pelo cabo:** o seu usuário precisa de permissão para usar a porta. Rode uma vez e reinicie o computador:

```bash
sudo usermod -aG dialout $USER
```

Se mesmo assim o cabo não for reconhecido (acontece no Ubuntu 22.04), o culpado costuma ser o `brltty`, programa para telas em braile que toma conta desse tipo de cabo. Se você não usa braile: `sudo apt remove brltty`.

### Atualizar sem perder os dados

Fique sempre com uma cópia só do programa.

- **Aplicativo do macOS:** arraste a versão nova por cima e escolha **Substituir**.
- **Pasta baixada (os três sistemas):** feche o programa, faça um backup (**••• → Backup…**), baixe o ZIP novo e copie a pasta **`dados`** da pasta antiga para a nova. Abra o programa novo, confira se os brincos estão lá e só então apague a pasta antiga.

### Levar os dados para outro computador

1. No computador antigo: **••• → Backup…**, e salve num pen drive.
2. No novo, na mesma tela, restaure esse arquivo. Funciona de um sistema para outro.
3. Clique em **Conectar bastão** e escolha o bastão de novo: cada computador guarda o seu.

O programa não junta os dados de dois computadores. Use um de cada vez: restaurar um backup substitui o que está no computador.

### Atalhos de teclado

Onde o manual diz **Cmd**, use **Ctrl** no Windows e no Linux.

## Documentação

| Documento | Conteúdo |
|---|---|
| [Manual do usuário](docs/MANUAL_DO_USUARIO.md) | como usar cada tela e cada recurso, passo a passo |
| [Arquitetura](docs/ARQUITETURA.md) | como o software funciona por dentro: módulos, fluxo de uma leitura, threads, banco de dados |
| [Protocolo do bastão](docs/PROTOCOLO_DO_BASTAO.md) | como o bastão foi investigado, o formato dos dados que ele envia por Bluetooth e por cabo USB, e o cálculo do código de verificação |
| [Integridade, backup e recuperação](docs/INTEGRIDADE_E_RECUPERACAO.md) | como os dados são protegidos contra corrupção, perda e travamentos |
| [Histórico do desenvolvimento](docs/HISTORICO_DO_DESENVOLVIMENTO.md) | tudo o que foi feito, em ordem: decisões, problemas encontrados e correções |
| [Módulo Rebanho](docs/REBANHO.md) | animais, fazendas, histórico, tela de campo e transferência |
| [Testes](docs/TESTES.md) | o que os testes automatizados cobrem e como rodá-los |

## Estrutura

```
Iniciar Inventário.command   atalho para abrir no macOS (cria o ambiente na primeira vez)
iniciar-windows.bat          o mesmo, no Windows
iniciar-linux.sh             o mesmo, no Linux
requirements.txt             dependências com versões fixas
inventario/                  código do programa
testes/                      testes automatizados
ferramentas/                 diagnóstico de bastões BLE desconhecidos, conferência da janela, versões
docs/                        documentação
dados/                       criado ao usar: banco, configuração, logs, relatórios (fora do git)
```

## Testes

```bash
.venv/bin/python -m unittest discover -s testes -t .
```

No Windows, troque `.venv/bin/python` por `.venv\Scripts\python`.
