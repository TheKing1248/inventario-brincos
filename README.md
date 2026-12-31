# Inventário de Brincos
Totalmente vibecodado, no modelo mais top da Claude, aproveite

> 📱 **Aplicativo Android:** fica em outro repositório, [app-bastao](https://github.com/TheKing1248/app-bastao).

Programa para macOS, Windows e Linux que faz o inventário de brincos de identificação de gado. Ele é feito em Python, com interface gráfica e banco de dados local, e trabalha com dois tipos de brinco:

- **Brincos eletrônicos (com chip):** lidos com um bastão RFID, por Bluetooth LE ou pelo cabo USB. O número do chip aparece na tela no momento da leitura. Testado com o **bastão PecFort CT**, azul e branco ([detalhes](docs/PROTOCOLO_DO_BASTAO.md)).
- **Brincos visuais (sem chip):** numerados a laser e de várias cores, digitados com cor e número.

![Tela de Entrada](docs/imagens/entrada.png)

**A tela inteira muda de cor a cada leitura**, com o número do brinco gigante: dá para trabalhar no curral sem chegar perto do computador.

![As cores de cada resultado](docs/imagens/cores.png)

O programa abre com **três botões**, um para cada modo, e o menu mostra só as tarefas do modo escolhido:

![Tela inicial](docs/imagens/inicio.png)

- **Estoque de brincos:** os brincos que ainda não estão no gado. Entrada, saída, conferência e a lista de todos eles.
- **Manejo com gado:** os animais que já têm brinco. Contagem, manejo, troca de brinco, a lista e a ficha de cada um. Cada brinco aplicado representa um animal, com chip, brinco numerado e marca de fogo, a fazenda onde está, as fazendas por onde passou e todo o histórico. Identificar o animal já dá saída no brinco. Tem também a **contagem do rebanho** para o balanço: escolhe-se a fazenda e o lote e passa-se o bastão. Ver [docs/REBANHO.md](docs/REBANHO.md).
- **Manejo:** IATF com a data de cada etapa (D0, D8, D10), remédio, vacina, cura, pesagem, diagnóstico de gestação, parto, monta natural, escore corporal, tônus, ovários, muco, genética, ordenha, cio, aborto, castração, desmame e qualquer outro. São os tipos de informação que o Fertili 360 guarda de cada animal. Escolhe-se uma lista (por exemplo, "Compra de gado": lote, vacinas e brinco de mosca) ou um manejo só e passa-se o bastão: cada animal recebe tudo de uma vez. A lista pode mudar no meio, e o brinco perdido ou estragado é trocado sem perder o histórico. Tudo fica no perfil do animal, junto com categoria, sexo e idade. Ver [docs/MANEJO.md](docs/MANEJO.md).
- **Pontos da fazenda:** cochos de água, de ração e de sal, porteiras, currais, represas, poços, cercas e o que mais for marcado no campo com o GPS do celular. Aparecem num mapa que funciona sem internet e numa lista, com filtro por tipo e por fazenda, e saem para o Google Earth ou para o Excel. Ver [docs/PONTOS.md](docs/PONTOS.md).
- **Celular no campo:** o aplicativo Android faz as mesmas tarefas no curral. O estoque e o rebanho vão para ele, e o que foi feito no campo volta para cá, onde este banco decide o que entra. Ver [docs/INTEGRACAO_COM_O_CELULAR.md](docs/INTEGRACAO_COM_O_CELULAR.md).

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
| **Celular:** leva o rebanho e traz as contagens, com o arquivo conferido | |
| ![Celular](docs/imagens/celular.png) | |
| **Diferenças:** celular e computador não batem, e você escolhe o que manter | |
| ![Diferenças](docs/imagens/diferencas.png) | |

**Manejo:** montar a lista, passar o bastão, mudar a lista no meio e trocar o brinco

![Manejo](docs/imagens/manejo.png)

**Pontos da fazenda:** o mapa e a ficha de cada ponto (coordenadas inventadas)

![Pontos da fazenda](docs/imagens/pontos.png)

## Recursos

- Conexão automática com o bastão, por **Bluetooth ou cabo USB**, e reconexão sozinha se ele desligar. Pelo cabo, é só ligar.
- **Conferência do código verificador** de cada leitura: um número que se corrompeu no caminho é recusado, com aviso para passar o bastão de novo.
- Abre nos três botões, e cada modo volta para a última tela usada nele, ou para o trabalho que ficou aberto; só pergunta algo se o programa caiu no meio de uma sessão ou se o banco tem problema.
- **Hora do bastão acertada sozinha** e bateria na tela, por Bluetooth, e opção de **apagar as leituras guardadas no bastão**, com confirmação.
- Lista de brincos com busca, edição e consulta pelo bastão.
- Importação e exportação de planilhas (CSV que abre direto no Excel).
- **Integração com o celular:** tela própria (ícone do celular, no alto) para sincronizar direto por Bluetooth ou, por arquivo, levar o estoque e o rebanho e trazer entradas, saídas, conferências, contagens, manejos, vendas, perfis e pontos do aplicativo Android. O que mudou nos dois lados vira uma pergunta na tela, com os dois valores e as datas. O banco é copiado antes de cada importação. Todo arquivo é conferido com SHA-256, e o corrompido é recusado. Ver [docs/INTEGRACAO_COM_O_CELULAR.md](docs/INTEGRACAO_COM_O_CELULAR.md).
- **Exportar perfis e manejos** num pacote de planilhas conferido com SHA-256, para levar a outro sistema. Ver [docs/MANEJO.md](docs/MANEJO.md), seção 5.
- **Fertili 360:** compara o rebanho com a lista exportada de lá e prepara cada manejo para copiar e colar na tela de importação dele. O programa não acessa o site.
- **Venda de gado com balança:** o animal passa na balança, o brinco é lido e o peso entra sozinho. Lê a Datamars / Tru-Test **S3** por Bluetooth ou pelo cabo USB, também na pesagem do manejo; sem ela, o peso é digitado. Preço por arroba, por kg vivo ou por cabeça, com os totais na hora, romaneio e baixa de todos ao finalizar. Ainda não testada com a balança de verdade. Ver [docs/VENDA.md](docs/VENDA.md).
- **Só pesar:** para animais sem brinco nem número. Um peso depois do outro, da balança ou digitado, com contagem, total e média, sem criar animal no cadastro. Recebe também as pesagens feitas no celular. Ver [docs/VENDA.md](docs/VENDA.md).
- **Bastão** e **Balança**, dois botões iguais no alto de todas as telas, mostram se cada um está ligado, a bateria e o peso. O menu de cada um tem a situação, a bateria, o sinal (no Mac) e **Conectar**.
- **Baixa de animal** (morte, venda ou desaparecimento), com data e motivo, e volta ao rebanho se foi engano. Dá para dar baixa em **vários de uma vez**.
- **Histórico de manejos** como tela do programa: um cartão por **dia de curral** (o que foi feito junto, vacinas e pesagem do mesmo dia, é um só), com o número de animais em destaque e filtro por tipo (Vacina, Pesagem…). Clicar no dia mostra o resumo (animais, peso médio, prenhas e vazias), cada animal com o que recebeu e **quem faltou do lote**. Clicar num animal, ou passar o bastão nele, abre a **ficha**: último peso, quanto ganhou e tudo o que já recebeu, por data.
- **Fim do manejo com resumo:** ao finalizar, o painel diz quantos passaram, o peso médio e quem faltou do lote, com os botões **Faltaram N** e **Ver o dia**.
- A tela inicial avisa **o que chegou do celular** no dia.
- **Avisos no Início:** etapa de IATF atrasada e backup atrasado. O bastão que cai ou fica com pouca bateria avisa na tela.
- **Atualização pelo GitHub:** o aplicativo do Mac procura versão nova uma vez por dia, baixa, confere (SHA-256), troca e reabre sozinho. Cada versão é montada, testada e publicada pelo GitHub. Ver [docs/VERSOES_E_EMPACOTAMENTO.md](docs/VERSOES_E_EMPACOTAMENTO.md).
- **Celular e backup no mesmo lugar:** a tela do ícone do celular também abre o backup e mostra a última troca.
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
- 438 testes automatizados, rodados no GitHub nos três sistemas a cada alteração.
- Cada versão é publicada em **Releases** com o pacote do aplicativo e o hash SHA-256 dele.
- Aplicativo para macOS e versões numeradas: [docs/VERSOES_E_EMPACOTAMENTO.md](docs/VERSOES_E_EMPACOTAMENTO.md). Histórico em [VERSOES.md](VERSOES.md).

## Instalar e usar no macOS, no Windows e no Linux

O programa é o mesmo nos três sistemas. Escolha o seu:

- [macOS](#macos)
- [Windows](#windows)
- [Linux](#linux)

**O que já foi testado em cada um:**

| | macOS | Windows | Linux |
|---|---|---|---|
| Abrir, gravar um brinco e fechar | ✅ teste automático, e em uso num MacBook Air | ✅ teste automático (Windows Server, Python 3.10 e 3.14) | ✅ teste automático (Ubuntu 24.04) |
| Bastão por Bluetooth | ✅ com o bastão real | ⚠️ ainda não testado | ⚠️ ainda não testado |
| Bastão pelo cabo USB | ⚠️ o bastão envia pelo cabo; falta testar dentro do programa | ⚠️ só simulado | ⚠️ só simulado |

Sem o bastão, dá para usar tudo digitando o número do brinco.

**Para baixar o programa** (em qualquer sistema): no alto desta página, clique no botão verde **Code** e em **Download ZIP**. Abra o ZIP e tire a pasta de dentro dele para um lugar fixo, como Documentos. Os seus dados ficam nessa pasta, em `dados`: **não a apague**.

### macOS

Há dois jeitos.

**Aplicativo pronto** (Mac com chip Apple, M1 em diante):

1. Em [Releases](https://github.com/TheKing1248/inventario-brincos/releases/latest), baixe o arquivo `.zip` da versão mais nova.
2. Abra o arquivo e arraste **Inventario de Brincos** para a pasta **Aplicativos**. Se já houver um lá, escolha **Substituir**; os dados continuam.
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

**Bastão por Bluetooth:** ligue o Bluetooth do Windows, ligue o bastão e, no programa, clique em **Bastão**, no alto, e em **Conectar**. O bastão tem de estar no modo **BLE**.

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

**Bastão por Bluetooth:** ligue o Bluetooth do computador e o bastão, no modo **BLE**, clique em **Bastão**, no alto, e em **Conectar**.

**Bastão pelo cabo:** o seu usuário precisa de permissão para usar a porta. Rode uma vez e reinicie o computador:

```bash
sudo usermod -aG dialout $USER
```

Se mesmo assim o cabo não for reconhecido (acontece no Ubuntu 22.04), o culpado costuma ser o `brltty`, programa para telas em braile que toma conta desse tipo de cabo. Se você não usa braile: `sudo apt remove brltty`.

### Atualizar sem perder os dados

Fique sempre com uma cópia só do programa.

- **Aplicativo do macOS:** ele se atualiza sozinho. Quando sai versão nova, o **Início** mostra **Atualizar para a versão…**. Clique, confira o que mudou e clique em **Atualizar agora**: o programa baixa, confere o arquivo, fecha e abre de novo, já atualizado. **••• → Procurar versão nova…** procura na hora. Os dados não são tocados, e uma cópia do banco fica guardada antes da troca.
- **Pasta baixada (os três sistemas):** feche o programa, faça um backup (**••• → Backup…**), baixe o ZIP novo e copie a pasta **`dados`** da pasta antiga para a nova. Abra o programa novo, confira se os brincos estão lá e só então apague a pasta antiga.

### Levar os dados para outro computador

1. No computador antigo: **••• → Backup…**, e salve num pen drive.
2. No novo, na mesma tela, restaure esse arquivo. Funciona de um sistema para outro.
3. Clique em **Bastão → Conectar** e escolha o bastão de novo: cada computador guarda o seu.

O programa não junta os dados de dois computadores. Use um de cada vez: restaurar um backup substitui o que está no computador.

### Atalhos de teclado

Onde o manual diz **Cmd**, use **Ctrl** no Windows e no Linux.

## Documentação

| Documento | Conteúdo |
|---|---|
| [Manual do usuário](docs/MANUAL_DO_USUARIO.md) | como usar cada tela e cada recurso, passo a passo |
| [Arquitetura](docs/ARQUITETURA.md) | como o software funciona por dentro: módulos, fluxo de uma leitura, threads, banco de dados |
| [Protocolo do bastão](docs/PROTOCOLO_DO_BASTAO.md) | como o bastão foi investigado, o formato dos dados que ele envia por Bluetooth e por cabo USB, e o cálculo do código de verificação |
| [Data, hora e comandos do bastão](docs/DATA_E_HORA_DO_BASTAO.md) | como acertar o relógio do bastão, os outros comandos dele e o simulador |
| [Integridade, backup e recuperação](docs/INTEGRIDADE_E_RECUPERACAO.md) | como os dados são protegidos contra corrupção, perda e travamentos |
| [Histórico do desenvolvimento](docs/HISTORICO_DO_DESENVOLVIMENTO.md) | tudo o que foi feito, em ordem: decisões, problemas encontrados e correções |
| [Módulo Rebanho](docs/REBANHO.md) | animais, fazendas, histórico, tela de campo e transferência |
| [Manejo](docs/MANEJO.md) | perfil do animal, IATF, remédios, vacinas, cura e o pacote para outro sistema |
| [Pontos da fazenda](docs/PONTOS.md) | os cochos, porteiras e cercas marcados com o GPS do celular: uso, regras e formato |
| [Venda de gado, só pesar e balança](docs/VENDA.md) | como vender, como pesar sem número, as regras da venda e o que a balança S3 envia |
| [Revisão geral](docs/REVISAO_GERAL.md) | o pente fino de 22/12/2026: defeitos achados, correções e limites conhecidos |
| [Pente fino de 30/12/2026](docs/REVISAO_2026-12-30.md) | a segunda revisão: defeitos corrigidos, melhorias para o dia a dia, julgamento das decisões e limites |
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
