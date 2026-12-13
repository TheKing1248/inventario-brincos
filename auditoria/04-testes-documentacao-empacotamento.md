# Parte 4 — Testes, documentação e empacotamento

Auditoria da versão 2.1.0. Esta parte trata do que cerca o programa: a geração de versões e do instalador, os manuais e os testes automáticos.

São **39 modificações**, saídas de 48 achados (os repetidos foram juntados): **nenhuma crítica, 1 alta, 6 médias e 32 baixas**. Nenhuma delas põe em risco os dados do estoque ou do rebanho no uso diário. A alta e três das médias estão na ferramenta que gera versões ("Gerar nova versão.command"), que pode deixar o projeto ou o GitHub em estado errado quando algo falha no meio. As outras médias são: o instalador que não abre se o aplicativo for aberto de dentro do .dmg, o manual que manda o usuário do aplicativo instalado procurar os dados na pasta errada, e as regras de verificação do banco do Rebanho que nenhum teste protege. As baixas são, na maioria, textos desatualizados e testes que faltam.

Como ler a linha **Conferência**: "confirmado" quer dizer que um segundo revisor reproduziu o problema ou o viu diretamente no código; "plausível" quer dizer que a causa foi confirmada, mas o efeito final não pôde ser visto (em geral porque exigiria abrir janela na tela ou cortar a energia).

---

## Gravidade crítica

Nenhuma.

---

## Gravidade alta

### Geração de versão

#### T-01 — Gerar versão com alterações no GitHub e no computador ao mesmo tempo pode publicar arquivo estragado

**Onde:** `ferramentas/nova_versao.py:139-153` (bloco do `stash`) e `:178` (`git add -A`)

**O que acontece:** se um arquivo foi editado no site do GitHub e o mesmo arquivo tem alteração local ainda não registrada, a ferramenta tenta juntar as duas, não consegue, e o arquivo fica com marcas de conflito (`<<<<<<<`, `>>>>>>>`) no meio do texto. A mensagem diz só "git stash falhou" e sugere `--sem-enviar`. Na execução seguinte, mesmo sem essa opção, a ferramenta não percebe mais nada de errado, registra o arquivo com as marcas e o envia ao GitHub. Os testes não leem README nem docs, então não barram.

**O que mudar:**
1. Antes de qualquer coisa: se houver commits novos no GitHub **e** `git status --porcelain` não estiver vazio, parar com a mensagem "há alterações no GitHub e alterações locais não registradas; faça o commit das locais ou descarte-as e rode de novo". Não usar `stash`. (Alternativa automática: `git pull --rebase --autostash`; em falha, `git rebase --abort` e avisar que as alterações estão em `git stash list`.)
2. Antes do `git add -A`, abortar se `git diff --name-only --diff-filter=U` listar algo ou se `git grep -l '^<<<<<<< '` achar marcas.
3. Tirar da mensagem de erro a sugestão de usar `--sem-enviar`.

**Conferência:** confirmado. Reproduzido em repositórios temporários com a sequência exata do código: arquivo com marcas, `stash` ainda guardado, e o commit seguinte levou as marcas.

**Achados:** A102

---

## Gravidade média

### Geração de versão

#### T-02 — Fechar a janela do Terminal durante a geração deixa o número da versão trocado

**Onde:** `ferramentas/nova_versao.py:166-187`

**O que acontece:** fechar a janela do Terminal (ou encerrar o processo) durante o "Empacotando", que leva cerca de um minuto, mata a ferramenta sem dar chance de desfazer. `inventario/__init__.py` e `VERSOES.md` ficam com a versão nova, sem commit, sem etiqueta e sem instalador. Na próxima geração a ferramenta parte desse número, e a versão interrompida entra no histórico sem nunca ter existido.

**O que mudar:**
1. Em `main()`, antes do passo 2, instalar tratadores de `SIGHUP` e `SIGTERM` (uma função simples que faz `raise SystemExit(...)`) para a interrupção cair no bloco que desfaz.
2. No início, recusar a execução se `inventario/__init__.py` ou `VERSOES.md` aparecerem alterados em `git status --porcelain` e a `VERSAO` não tiver etiqueta `v<VERSAO>`; dizer: "geração anterior interrompida; rode `git checkout -- inventario/__init__.py VERSOES.md`".

**Conferência:** confirmado. Simulação com o mesmo desenho de código: com os sinais HUP e TERM o bloco de desfazer não roda e o arquivo fica com o valor novo.

**Achados:** A101

#### T-03 — O "desfazer" da geração só desfaz parte do que foi feito

**Onde:** `ferramentas/nova_versao.py:174-187`

**O que acontece:** quando um passo falha, só o número da versão e o `VERSOES.md` voltam. Ficam para trás a linha da versão que não existe em `SHA256SUMS.txt`, o `.dmg` e o `.sha256` em `versoes/`, e o que o `git add` já tinha separado para commit. Exemplo: num computador novo sem nome/e-mail configurados no git, o commit falha, a mensagem diz "o número da versão voltou", mas a próxima versão gerada leva junto a linha da versão fantasma. Se a falha for entre o commit e a etiqueta, o commit "Versão X" fica no histórico e a mensagem continua dizendo que voltou. Um `.dmg` sem linha na lista ainda faz os testes falharem em toda tentativa seguinte, sem dizer o motivo.

**O que mudar:**
1. Guardar também o conteúdo original de `SHA256SUMS.txt` e restaurá-lo.
2. Apagar `versoes/Inventario-de-Brincos-<nova>.dmg` e o `.sha256` correspondente (obrigatório junto com o item 1, senão o teste de hashes passa a falhar).
3. Se a falha ocorrer depois do `git add`: `git reset -q`. Se o commit já existir e a etiqueta falhar: `git reset --soft HEAD~1` e depois `git reset -q`, antes de restaurar os arquivos.
4. Ajustar a mensagem ao que foi de fato desfeito.
5. No passo 1, quando os testes falharem, mostrar o final da saída deles.

**Conferência:** confirmado. Leitura das linhas 182-187 e simulação em repositório temporário (`M  SHA256SUMS.txt`, `MM inventario/__init__.py` depois do "desfazer").

**Achados:** A104

#### T-04 — Versão gerada sem internet nunca mais ganha etiqueta nem instalador no GitHub

**Onde:** `ferramentas/nova_versao.py:188-196`

**O que acontece:** o envio manda só a etiqueta da versão que acabou de ser gerada. Se o envio de uma versão falhar (sem internet, credencial vencida) ou ela for gerada com `--sem-enviar`, a próxima geração envia o commit antigo, mas não a etiqueta antiga. Aquela versão fica no GitHub sem etiqueta, sem página de release e sem `.dmg`, e `assinaturas.py publicar` é recusado. O aviso na tela não diz o que fazer e a ferramenta termina com "Versão pronta".

**O que mudar:**
1. Trocar o envio por `git push --follow-tags origin HEAD` (conferi que as etiquetas são criadas com `git tag -a`, isto é, anotadas, condição para essa opção levar as pendentes).
2. Depois do envio, para cada etiqueta `v*` local sem release (`gh release view`), chamar `assinaturas.publicar` se o `.dmg` existir em `versoes/`.
3. Separar em dois blocos o envio e a publicação, cada um com sua mensagem.
4. Em falha, imprimir os comandos de recuperação (`git push --follow-tags origin main` e `.venv/bin/python ferramentas/assinaturas.py publicar <versão>`) e sair com código diferente de zero.

**Conferência:** confirmado. Simulação em repositório temporário: duas versões locais, o envio da segunda deixou só a etiqueta dela no remoto.

**Achados:** A103

### Instalador

#### T-05 — Abrir o aplicativo de dentro do instalador (.dmg) não abre nada e não avisa

**Onde:** `ferramentas/nova_versao.py:116` (nome do volume), `empacotamento/inventario.spec` (Info.plist), `empacotamento/iniciar.py`

**O que acontece:** o volume do instalador se chama "Inventário de Brincos 2.1.0", com acento. Quem dá dois cliques no aplicativo na janela do instalador, sem arrastar para Aplicativos, roda o programa de um caminho com "á"; nessa situação a parte gráfica (Tcl/Tk) não inicia. O ícone pula no Dock e some, sem janela e sem registro. O mesmo vale se o aplicativo for renomeado com acento ou guardado numa pasta com acento. Quem arrasta para Aplicativos, como o documento ensina, não é afetado.

**O que mudar:**
1. Linha 116: usar o nome sem acento no volume: `-volname f"{ARQUIVO} {versao}"`.
2. No `info_plist` do `inventario.spec`, acrescentar `"LSEnvironment": {"LC_CTYPE": "UTF-8"}`. Testar no pacote, abrindo pelo Finder de uma pasta com acento, antes de dar a limitação por resolvida.
3. Em `empacotamento/iniciar.py`, envolver a partida em `try/except`; se o Tk não iniciar, mostrar um aviso nativo (`osascript -e 'display alert ...'`) mandando mover o aplicativo para Aplicativos.
4. Só depois de validar o item 2, ajustar `docs/VERSOES_E_EMPACOTAMENTO.md:97` ("o arquivo do aplicativo não tem acento").
5. Fazer o autoteste da geração rodar também nessa condição (ver T-12).

**Conferência:** confirmado. O próprio `.dmg` da 2.1.0 foi montado e o executável de dentro dele, com o ambiente mínimo que o Finder usa, saiu com erro do Tcl; com `LC_CTYPE=UTF-8` ou em pasta sem acento, passou. O duplo clique real no Finder não foi visto (a auditoria não podia abrir janelas). Um `.dmg` baixado da internet pode esconder o problema, porque o macOS o abre de um caminho temporário sem acento.

**Achados:** A213

### Documentação

#### T-06 — O manual só explica o uso pelo Terminal e a pasta `dados/`; no aplicativo instalado isso não vale

**Onde:** `docs/MANUAL_DO_USUARIO.md:5-7, 270, 280, 292, 296-307, 313-320`; `README.md:44-54`; `docs/INTEGRIDADE_E_RECUPERACAO.md:71, 96, 106, 122, 136`

**O que acontece:** quem usa o aplicativo instalado em Aplicativos e segue o manual para achar o banco, o log, os relatórios ou a cópia "antes de restaurar" é mandado para uma pasta `dados/` "ao lado do programa", onde não há nada: os arquivos estão em `~/Library/Application Support/Inventário de Brincos`. Se o bastão não conecta, o manual manda conferir a permissão de Bluetooth do Terminal, quando a permissão é do próprio aplicativo. A lista de arquivos da seção 9 também não cita `inventario.db.antes-do-rebanho`, `config.json.ilegivel`, `banco_com_defeito_<data>/` nem `.programa_aberto`.

**O que mudar:**
1. Reescrever as seções 1, 9 e 10 do manual e "Instalação e uso" do README com as duas formas de uso: aplicativo instalado pelo `.dmg` como a principal; "Iniciar Inventário.command" como alternativa de desenvolvimento.
2. Trocar `dados/…` por "pasta de dados", com uma tabela dos dois caminhos e a indicação de que o botão **Banco de dados** mostra e abre a pasta.
3. Em "Bastão não conecta": permissão de Bluetooth do aplicativo (do Terminal só quando roda pelo `.command`).
4. Completar a tabela de arquivos da seção 9.
5. Corrigir os mesmos caminhos em `INTEGRIDADE_E_RECUPERACAO.md`.

As mensagens do próprio programa que citam `dados/` fixo são tratadas na parte da tela do Estoque deste relatório.

**Conferência:** confirmado. Busca no manual por "dmg", "Aplicativos" e "Application Support" não devolve nada; `inventario/caminhos.py:20-26` confirma a pasta do aplicativo instalado.

**Achados:** A106, A118

### Testes

#### T-07 — As regras que denunciam banco inconsistente no Rebanho não têm teste

**Onde:** `inventario/armazenamento/integridade.py:72-95, 103, 162-163`; `testes/test_rebanho.py:210`; `testes/test_integridade.py`

**O que acontece:** a verificação de integridade tem 10 regras para o Rebanho; só 2 são provocadas por algum teste. As outras 8 (brinco aplicado sem animal, brinco em mais de um animal, vínculo ou evento de animal inexistente, item de contagem sem contagem, contagem de fazenda inexistente, mais de uma contagem aberta, animal sem fazenda) podem ser apagadas do código e os 112 testes continuam passando. No Estoque faltam: identificação inválida de brinco e de leitura, mais de uma sessão aberta, e a conferência do selo com arquivo `-wal` pendente. Essas regras são o que avisa o usuário de um banco estragado; se uma delas quebrar numa alteração futura, ninguém fica sabendo.

**O que mudar:** um teste com `subTest` que, para cada regra, estraga um banco temporário por SQL direto e exige a mensagem correspondente em `verificar_integridade()['consistencia']`. Incluir "mais de uma sessão aberta" e `conferir_selo` com `-wal` pendente.

**Conferência:** confirmado. Com as regras retiradas em memória (ficando só as cinco citadas nos testes), a suíte passou inteira. O achado original falava em "9 de 11"; o verificador contou 10 regras, 8 sem teste, e é esse o número usado aqui.

**Achados:** A144

---

## Gravidade baixa

### Geração de versão e instalador

| Código | Onde | O que acontece | O que mudar | Conferência | Achados |
|---|---|---|---|---|---|
| T-08 | `ferramentas/nova_versao.py:155-191` e docstring `:16-24`; `docs/VERSOES_E_EMPACOTAMENTO.md:17-24` | A tela mostra os passos 1/6, 2/6, 3/6, 5/6, 6/6 e 7/7 (pula o 4 e muda o total). O documento lista 6 passos; o código tem 7. Os dois textos prometem que "qualquer falha desfaz", o que não vale para falha no envio. | Numerar de 1/7 a 7/7 (6 com `--sem-enviar`), imprimindo "4/7 Autoteste" dentro de `empacotar()`. No documento, acrescentar o passo 7 e trocar a frase por: "se algum passo de 3 a 6 falhar antes do commit, o número e o VERSOES.md voltam; se só o envio ao GitHub falhar, a versão fica criada no computador e basta enviar depois". Corrigir o docstring no mesmo sentido. | Confirmado (leitura dos `print` e dos dois textos) | A111, A130 |
| T-09 | `ferramentas/assinaturas.py:133, 140-147, 161-164` | `publicar` recalcula o hash do `.dmg` local e grava por cima do registrado, em vez de comparar. Se o arquivo local tiver sido estragado ou trocado, a republicação envia o arquivo errado e passa a dizer que ele "confere". Falha do `gh` aparece como erro técnico bruto. | Em `publicar()`: se já houver registro do arquivo em `SHA256SUMS.txt` (ou no `.sha256`), comparar com o hash atual e levantar `RuntimeError('o instalador local não confere com o hash registrado')` se diferir; só gravar o `.sha256` se não existir. Em `main()`, capturar `RuntimeError` por versão, imprimir "<versão>: falhou (<motivo>)" e devolver código 1. | Confirmado pela leitura do código; não executado (exigiria rede) | A108 |
| T-10 | `ferramentas/nova_versao.py:178`; `.gitignore` | O commit da versão leva qualquer arquivo novo que estiver na pasta do projeto. Uma planilha de animais exportada para lá vai para o GitHub, sem aviso. | Antes do commit, imprimir `git status --short`; se houver arquivo não rastreado fora de `inventario/`, `testes/`, `docs/`, `ferramentas/`, `empacotamento/` e dos arquivos conhecidos da raiz, parar e pedir confirmação. Acrescentar ao `.gitignore`: `/*.csv`, `/*.html`, `/*.zip`. | Confirmado pela leitura; não executado | A110 |
| T-11 | `Iniciar Inventário.command:13-16`; `Gerar nova versão.command:3-18` | O lançador só confere se o pacote `bleak` existe; não reinstala quando `requirements.txt` muda. Se a pasta do projeto for movida, a instalação falha e a mensagem culpa a internet. "Gerar nova versão" não confere se o empacotador (PyInstaller) está instalado. | Usar `.venv/bin/python -m pip install -q -r requirements.txt`; decidir a reinstalação por um carimbo (hash de `requirements.txt` gravado dentro de `.venv`); na falha, mostrar o erro do pip, sem supor falta de internet. Em "Gerar nova versão.command": conferir antes `.venv/bin/python -c 'import PyInstaller'`, orientar `.venv/bin/python -m pip install -r requirements-dev.txt`, e parar se a linha 4 falhar. | Confirmado pela leitura dos lançadores e de `.venv/bin/pip`; não executados | A112 |
| T-12 | `empacotamento/iniciar.py:12-17`; `ferramentas/nova_versao.py:102-103` | O autoteste do pacote roda com o ambiente do Terminal, diferente do que o Finder usa (por isso não pegou o T-05); só cria uma janela vazia; não confere o Info.plist; deixa uma pasta temporária a cada geração; fora do pacote falha sem dizer por quê. | Em `iniciar.py`: `tempfile.TemporaryDirectory()`; imprimir o motivo quando `empacotado=False`; conferir no Info.plist `CFBundleShortVersionString == VERSAO` e a presença de `NSBluetoothAlwaysUsageDescription`; opcionalmente montar `App(raiz, iniciar_bastao=False)` escondida e gerar um relatório na pasta temporária. Em `nova_versao.py:102`: rodar o autoteste com ambiente mínimo (só `HOME` e `TMPDIR`) e repetir a partir de uma cópia em pasta com acento. | Confirmado (três execuções deixaram três pastas; diferença de ambiente reproduzida no T-05) | A215 |
| T-13 | `empacotamento/inventario.spec:23-42`; `docs/VERSOES_E_EMPACOTAMENTO.md:52-56` | O aplicativo é assinado sem identidade fixa; para o macOS cada versão é outro programa, e a permissão de Bluetooth tende a ser pedida de novo a cada atualização. O documento diz "na primeira vez". | Corrigir o documento: "o macOS pode pedir a permissão de Bluetooth de novo a cada atualização; permita. Se negar por engano: Ajustes > Privacidade e Segurança > Bluetooth". Opcional: assinar com certificado autoassinado estável (`codesign_identity` no EXE/BUNDLE) e testar ao vivo antes de documentar que resolve. | Plausível: a assinatura "adhoc" foi confirmada com `codesign`; a pergunta do macOS não foi vista ao vivo | A105 |
| T-14 | `empacotamento/inventario.spec:31` | O pacote não declara idioma. As janelas do sistema (abrir/salvar arquivo, itens do menu do aplicativo) tendem a sair em inglês. | No `info_plist`: `"CFBundleDevelopmentRegion": "pt_BR"` e `"CFBundleLocalizations": ["pt_BR", "pt"]`. Conferir na tela depois de empacotar; se não bastar, incluir uma pasta `pt_BR.lproj` vazia em `Contents/Resources`. | Plausível: ausência das chaves confirmada com `plutil`; efeito não visto na tela | A219 |
| T-15 | `ferramentas/diagnostico_ble.py:3-4, 16, 71-74`; `docs/PROTOCOLO_DO_BASTAO.md:54` | `explorar` sem o endereço faz uma busca de 15 s em silêncio, em vez de avisar que faltou o argumento. Os exemplos mandam usar um Python que pode não ter o `bleak`. | Aceitar só `scan` ou `explorar ENDERECO [segundos]`; caso contrário imprimir o texto de ajuda e sair com código 2. Trocar os exemplos para `.venv/bin/python ferramentas/diagnostico_ble.py …`. Imprimir no fim o caminho completo do arquivo de log. | Confirmado pela leitura; não executado (faria busca Bluetooth) | A117 |
| T-16 | `empacotamento/gerar_icone.py:62`; `empacotamento/icone.png`; pasta `.venv-python3.10-tk8.6.12` | Sobras: `icone.png` está no git e nada o usa; a pasta `.venv-python3.10-tk8.6.12` não é citada em lugar nenhum. | Tirar `icone.png` do git (ou usá-lo de fato); apagar a pasta `.venv-python3.10-tk8.6.12` se não for mais usada. As pastas temporárias do autoteste e dos testes estão em T-12 e T-35. | Confirmado (`git ls-files` e buscas) | A115 |

### Documentação para o usuário

| Código | Onde | O que acontece | O que mudar | Conferência | Achados |
|---|---|---|---|---|---|
| T-17 | `docs/VERSOES_E_EMPACOTAMENTO.md:38-46, 56`; `VERSOES.md` (entradas 2.0.0 e 2.1.0); `docs/INTEGRIDADE_E_RECUPERACAO.md`; `inventario/interface/inicio.py:106-108` | O documento diz que na atualização "os dados não são tocados" e ensina a voltar a uma versão antiga sem avisar que o banco já aberto pela versão 2 não serve para a versão 1 (o programa antigo acusa "banco com problemas"). Nada explica a cópia `inventario.db.antes-do-rebanho`. | Trocar a frase por: "Os dados são mantidos; na primeira abertura a versão nova atualiza o banco e, vindo da versão 1, guarda uma cópia do banco anterior em `inventario.db.antes-do-rebanho`". Acrescentar a seção "Voltar à versão anterior" (fechar o programa, guardar o `inventario.db` atual, pôr no lugar a cópia ou backup da época, apagar o `.selo`; o que foi feito na versão nova não volta junto) e um aviso junto ao `git checkout`. Em `VERSOES.md`, marcar nas entradas 2.0.0 e 2.1.0 que o formato do banco muda. Em `INTEGRIDADE_E_RECUPERACAO.md`, criar a seção "Atualização de versão". Na tela inicial, mostrar "banco atualizado; cópia em …" na etapa de abertura. | Confirmado pela leitura dos documentos e de `inicio.py` | A211 |
| T-18 | `docs/VERSOES_E_EMPACOTAMENTO.md:56` | A instrução de atualização não manda fechar o programa antes de substituir o aplicativo. Com o programa aberto, a janela antiga continua rodando (o usuário pensa que já está na versão nova) e pode dar erro ao carregar partes do programa depois da troca. | Texto: "Para atualizar, feche o programa (Cmd+Q), depois repita os passos 1 e 2 com o .dmg novo e escolha Substituir". Opcional: registrar no log, na abertura, "atualizado de X para Y". | Plausível: texto e mecanismo do empacotador confirmados; a troca com o programa aberto não foi reproduzida | A217 |
| T-19 | `docs/MANUAL_DO_USUARIO.md:69, 78, 80, 146, 148, 204-208`; `inventario/interface/abas/cadastro.py:135`; `inventario/interface/abas/conferencia.py:86`; `inventario/interface/dialogos/cadastro_rapido.py:86` | O manual não bate com a tela: fala em "três itens" no menu Opções (são dois); chama as abas de "Leituras", "Sessões" e "Monitor" (na tela: "Leituras da sessão", "Sessões anteriores", "Monitor do bastão"); dá outro título à janela dos lidos fora do estoque; chama de "Fora do estoque" o grupo que a tela chama de "Outros"; diz que "Procurar bastão" mostra uma lista (com um só bastão provável, conecta direto); não explica o botão Desconectar (que também esquece o bastão salvo). A mensagem de importação diz que linhas foram ignoradas "por não ter um número de 15 dígitos", mas linhas com cor e número visual são aceitas. O botão "Inserir brincos" abre uma janela chamada "Cadastro rápido de brincos". | No manual: "dois itens"; nomes completos das abas (inclusive no desenho da linha 69); título "Brincos lidos que não constam no estoque"; "se achar um só bastão, conecta direto; se houver mais de um ou nenhum reconhecido, mostra a lista"; uma linha sobre Desconectar. Na tela: trocar "Outros" por "Fora do estoque" em `conferencia.py:86`; mensagem de importação "…ignorada(s) por não ter chip de 15 dígitos nem cor e número válidos"; alinhar o título da janela ao botão. | Confirmado item a item. Sobre a mensagem de importação os dois verificadores divergiam; conferi `ler_cadastro_csv` em `inventario/armazenamento/planilhas.py`: linha sem chip, com cor e número visual, vira brinco visual, logo a mensagem está mesmo incompleta | A121, A122, A135, A194 |
| T-20 | `docs/MANUAL_DO_USUARIO.md:252-270`; `inventario/relatorios.py:3-4` | A seção de relatórios não cita a opção "Perguntar antes de emitir" (ligada por padrão), nem o relatório da contagem, nem a parte Rebanho do relatório geral. Dá a entender que o relatório sai sozinho; por padrão o programa pergunta. | Completar a seção 6: as quatro opções, o comportamento padrão, o relatório da contagem e onde reemiti-lo (remeter a `REBANHO.md`), e o Rebanho no relatório geral. Atualizar o docstring de `relatorios.py`. | Confirmado; não foi conferido se a janela Relatórios tem botão para o relatório da contagem | A132 |
| T-21 | `docs/MANUAL_DO_USUARIO.md:87-88, 159, 169-170, 180, 198, 236-242` | O manual não avisa que, em teclado Apple, F2, F3 e F4 só chegam ao programa com a tecla Fn (sem ela abrem brilho, Mission Control etc.). A tabela de teclas do cadastro rápido não lista o F4. | Acrescentar a nota: "em teclados Apple, aperte Fn+F2/F3/F4, ou ative 'Usar as teclas F1, F2 etc. como teclas de função padrão' em Ajustes do Sistema > Teclado". Incluir o F4 na tabela. | Confirmado quanto ao texto; a necessidade de Fn não foi testada em teclado físico | A243 |
| T-22 | `docs/REBANHO.md:60-61, 105` | O guia do Rebanho não diz que ler um chip desconhecido nas abas Animais ou Fazendas leva para a aba Identificar; não cita Delete/Backspace na lista; não diz o que acontece com a leitura quando há ficha aberta, nem que a leitura segue a aba aberta mesmo com contagem em andamento. | Completar esses quatro pontos, ajustando o texto ao que for decidido nas correções da tela do Rebanho (outra parte deste relatório). A linha do README sobre o Rebanho está em T-23. | Confirmado (reproduzido o desvio para Identificar) | A033 |
| T-23 | `README.md:64-72, 76-84` | O bloco "Estrutura" parou na versão 1.0: não cita "Gerar nova versão.command", `empacotamento/`, `versoes/`, `VERSOES.md`, `SHA256SUMS.txt`, `requirements-dev.txt`, e descreve `ferramentas/` só como diagnóstico. A tabela de documentos não tem `VERSOES_E_EMPACOTAMENTO.md` e descreve o Rebanho sem a contagem. | Atualizar o bloco e a tabela. | Confirmado (comparação com a listagem da pasta) | A131 |

### Documentação técnica

| Código | Onde | O que acontece | O que mudar | Conferência | Achados |
|---|---|---|---|---|---|
| T-24 | `docs/ARQUITETURA.md:52-61, 92-103, 132, 168-175, 212-218, 237-245`; `inventario/armazenamento/esquema.py:29`; `inventario/registro.py:3-7`; `docs/INTEGRIDADE_E_RECUPERACAO.md:30`; `docs/MANUAL_DO_USUARIO.md:109-113` | A Arquitetura não acompanhou o Rebanho: faltam a situação "aplicado", o resultado "no_animal", a pasta `interface/rebanho/`, o registro `inventario.rebanho`, as chaves de configuração `confirmar_relatorio`, `modulo` e `rebanho_*`, e as transações do Rebanho. A tabela de cores do manual não cita o vermelho "ESTÁ NUM ANIMAL do rebanho". | Atualizar as tabelas de status, regras (com link para `REBANHO.md` na regra do "aplicado"), loggers e configuração, a árvore de módulos e as listas de transações e SQL; acrescentar "aplicado" ao comentário de `esquema.py:29` e `inventario.rebanho` ao docstring de `registro.py`; completar a camada 2 de `INTEGRIDADE_E_RECUPERACAO.md` com as três checagens de contagem; incluir "está num animal" na tabela de cores do manual. As outras partes do mesmo achado estão em T-25 e T-26. | Confirmado ponto a ponto | A125, A058 |
| T-25 | `inventario/armazenamento/esquema.py:7, 13`; `docs/ARQUITETURA.md:144` | Os textos dizem que as leituras "nunca são apagadas" e que o histórico do animal "nunca é sobrescrito"; mas Cmd+Z e Apagar excluem a leitura ou o evento do banco (só o log guarda). | Corrigir os textos: "as leituras e os eventos só saem quando o usuário desfaz a operação na tela (Cmd+Z / Apagar); o log registra". A alternativa de guardar a leitura marcada como anulada está em "Depende de decisão". | Confirmado pela leitura (`DELETE` em `banco.py`, `rebanho.py` e `contagem.py`) | A124 |
| T-26 | `docs/PROTOCOLO_DO_BASTAO.md:50` | O documento descreve `parece_bastao(nome)`; a função é `parece_bastao(nome, servicos)`, reconhece também pelo serviço FFE0 e usa a palavra "tru", não "tru-test". | Corrigir a assinatura, acrescentar "ou pelo serviço FFE0 anunciado" e trocar por "tru (Tru-Test)". Alinhar com a lista real `NOMES_BASTAO`. | Confirmado (`inventario/bastao/protocolo.py:16-17, 46-48`) | A134 |
| T-27 | `inventario/interface/rebanho/contagem.py:355`; `docs/ARQUITETURA.md:67` | A Arquitetura afirma que a tela nunca consulta o banco diretamente; a aba Contagem faz uma consulta direta (a única). Sem efeito para o usuário. | Criar em `inventario/contagem.py` uma função (por exemplo `animal_do_item(banco, item_id)`) e usá-la na tela; ajustar a frase para "métodos do Banco ou funções de estoque, rebanho e contagem". | Confirmado (busca por `.execute(` na interface) | A126 |
| T-28 | `inventario/configuracao.py:5, 10`; `inventario/interface/__init__.py:3-8`; `inventario/__init__.py:3-11`; `inventario/interface/inicio.py:3-4`; `inventario/armazenamento/integridade.py:10-12`; `inventario/armazenamento/esquema.py:92`; `inventario/arquivos.py:1` | Cabeçalhos de arquivos de código desatualizados: citam a opção "pedir_cadastro" (removida) e o "painel da última leitura" (removido); não listam arquivos e pastas novos; a tela inicial tem sete etapas e o texto cita seis. | Em `configuracao.py`: tirar `pedir_cadastro` e acrescentar `confirmar_relatorio`. Atualizar os demais cabeçalhos citados. | Confirmado; não foi conferido se o marcador de recuperação usa mesmo `arquivos.py` | A127, A133 |
| T-29 | `docs/INTEGRIDADE_E_RECUPERACAO.md:142`; `inventario/recuperacao.py:1-5`; `docs/MANUAL_DO_USUARIO.md:36, 49`; `Banco.__init__` em `inventario/armazenamento/banco.py` | Os textos prometem que nenhuma leitura confirmada se perde numa queda de energia. No macOS, com a configuração atual do banco, isso só é garantido para travamento do programa, não para falta de energia: as últimas gravações podem não ter chegado ao disco. O teste citado mata o processo, o que não equivale a cortar a energia. | Em `Banco.__init__`, executar `PRAGMA fullfsync=ON` e `PRAGMA checkpoint_fullfsync=ON` (custo pequeno para uma gravação por leitura). Corrigir a frase da linha 142: o teste prova resistência à morte do processo, não à falta de energia. | Plausível: medidos `synchronous=2`, `fullfsync=0`, `checkpoint_fullfsync=0`; a perda numa queda real não pôde ser reproduzida. O achado citava a linha 64; conferi e o texto está na 142 (a 115 também fala em queda de energia, corretamente) | A100 |
| T-30 | `docs/TESTES.md:77, 88, 90, 123, 149, 155, 157`; `testes/__init__.py:1` | O guia dos testes diz "test_versao.py (4 testes)" e lista 10; a seção está fora do lugar; três descrições prometem mais do que os testes conferem (janela de debug, ficha e planilha, "finalizar com relatório"); a lista do que não é coberto está incompleta; o comando de `testes/__init__.py` difere do documentado; o comando documentado solta 27 avisos que o guia não menciona. O total de 112 confere. | Título "(10 testes)" e seção dentro de "O que é coberto"; ajustar as três descrições (ou fortalecer os testes, T-34); ampliar a lista do que não é coberto (restaurar e fazer backup pela janela, importar/exportar CSV pela tela, janela dos lidos fora, janela Relatórios, escolha do bastão, montagem das linhas do Bluetooth); usar `-s testes -t .` no docstring de `testes/__init__.py`. | Confirmado (contagem por arquivo e leitura do guia) | A116, A128, A148 |

### Testes

| Código | Onde | O que acontece | O que mudar | Conferência | Achados |
|---|---|---|---|---|---|
| T-31 | `testes/test_rebanho.py`, `testes/test_contagem.py`; linhas sem teste em `inventario/rebanho.py` (133, 178, 199, 204, 206, 257, 265, 288, 290, 313, 333, 356) e `inventario/contagem.py` (145, 189) | As recusas do Rebanho (chip no campo do brinco numerado, sexo inválido, transferir animal fora do rebanho etc.) e a transferência só de pasto nunca rodam nos testes. Remover uma dessas verificações não faz nenhum teste falhar. | Um teste por recusa (`assertRaises` com trecho da mensagem). Prioridade: chip no campo errado (204/206), transferir animal fora do rebanho (290), transferência só de pasto com `descrever_evento` (333), operações em contagem finalizada, renomear fazenda para nome existente, `trazer_de_fora` seguido de `desfazer_item`. | Confirmado (cobertura medida de novo: 95,1% e 98,8%, mesmas linhas) | A142 |
| T-32 | `testes/test_interface_rebanho.py`; `inventario/interface/rebanho/` (`contagem.py:314, 347, 387`; `animais.py:93, 98, 101`; `identificar.py:198, 310`; `fazendas.py:31, 34`; `modulo.py:61, 65-66, 76-77`) | Caminhos de tela do Rebanho sem teste: "Apagar selecionada" na contagem, abrir ficha a partir das listas, exportar CSV do rebanho, relatório da contagem (sempre simulado), leitura do bastão com ficha aberta, mensagens de recusa. | Prioridade: "Apagar selecionada" nas duas listas; relatório da contagem gerado de verdade em pasta temporária (`abrir_relatorio=False`); exportação CSV com `pedir_arquivo_csv` simulado e conferência das colunas; leitura do bastão com ficha aberta, repetição em menos de 1,5 s e chip desconhecido na aba Animais. | Confirmado (mesma medição de cobertura) | A143 |
| T-33 | `testes/test_interface.py`; `inventario/interface/dialogos/banco_dados.py` (48%), `lidos_fora.py` (11%), `escolher_bastao.py` (18%), `relatorios.py` (34%); `inventario/bastao/conexao_ble.py` (16%); `inventario/configuracao.py:37-46`; `inventario/armazenamento/banco.py:268-272, 324-326` | No Estoque ficam sem teste: fazer e restaurar backup pela janela, backup automático ao fechar, `config.json` ilegível, conferência filtrada por lote/local, backup descartado por defeito, janela dos lidos fora, exportações, nova sessão, e a montagem das linhas recebidas do bastão. Cobertura total: 80,9%. | Priorizar o que mexe em dados: restaurar e fazer backup pela janela (inclui o automático no `sair()`), `config.json` ilegível, conciliação por lote/local, backup descartado, janela `lidos_fora` (aplicar em lote) e `LeitorBLE._recebeu/_processar` com bytes simulados. | Confirmado (cobertura medida de novo) | A149 |
| T-34 | `testes/test_interface.py:62, 187-196, 514`; `testes/test_integridade.py:41-51, 88-94`; `testes/test_interface_rebanho.py:262, 286`; `testes/test_rebanho.py:155-166` | Testes que passam sem conferir o que prometem: o da janela de debug não olha a janela de debug; o de "arquivo corrompido" aceita também uma exceção (o contrário do que outro teste exige); o de "restaurar arquivo corrompido" aceita qualquer erro; "finalizar com relatório" não gera relatório; o de "ficha ou planilha" não usa nem ficha nem planilha; a janela dos lidos fora é sempre simulada. | (a) conferir que `app._win_debug` existe e tem o título; fechar a ficha pelo botão em vez de zerar `dialogo_aberto`. (b) tirar o `try/except` e exigir `r['ok']` falso com `r['estrutura']` preenchido. (c) `assertRaises(RuntimeError)` com o trecho "corrompido" (depois de corrigido o defeito da restauração, tratado na parte de dados). (e) gerar o relatório de verdade em pasta temporária. (f) usar `importar_cadastro` e a janela `editar_brinco`. (g) teste próprio para `lidos_fora.abrir`. A simulação do `messagebox` inteiro (item d) pode ficar como está ou usar `autospec`. | Confirmado (leitura e reexecução: os testes passam com a função de debug vazia e com `verificar_arquivo` sempre levantando erro) | A145 |
| T-35 | `testes/test_interface.py:35, 393`; `testes/test_interface_rebanho.py:44`; `testes/__init__.py:6`; `inventario/registro.py:64-75` | Cada execução da suíte deixa 47 conexões de banco abertas, 105 pastas temporárias (13 MB) e solta 27 avisos. O arquivo de log é reaberto sem fechar o anterior, o que também acontece no programa real quando a tela inicial refaz a preparação. Não há dependência de ordem entre os testes. | Nos `setUp`: `self.addCleanup(shutil.rmtree, pasta, ignore_errors=True)` e `self.addCleanup(db.fechar)`; em `testes/__init__.py`, `atexit.register(shutil.rmtree, pasta, ignore_errors=True)`; fechar `app2.db` em `test_cmd_q…`; em `registro.configurar`, chamar `close()` nos handlers de arquivo antigos (de "inventario" e de "bleak") antes de substituí-los. | Confirmado (medição repetida) | A146 |
| T-36 | `testes/test_interface.py:524-545`; `testes/test_recuperacao.py:119-130`; `testes/test_versao.py:91-96`; blocos `__main__` dos 11 arquivos de teste | Testes frágeis: um manda um sinal real de encerramento ao próprio executor; outros esperam tempo fixo curto (falham em máquina lenta); a janela de debug aparece na tela durante a suíte e os diálogos puxam o foco; relatórios vão para uma pasta comum; rodar um arquivo de teste sozinho (`python testes/test_x.py`) não funciona. | Esconder ou simular a janela de debug e `ativar_janela` nos testes; chamar o tratador de sinal direto (`signal.getsignal(SIGHUP)(SIGHUP, None)`); esperar por condição com prazo de até 10 s; definir `config['pasta_relatorios']` por teste; `import testes` em `test_versao.py`; remover os blocos `__main__` ou documentar `python -m unittest testes.test_x`. | Confirmado pela leitura e pela reprodução do `ModuleNotFoundError`; a janela visível não foi reproduzida de propósito | A147 |
| T-37 | `testes/test_rebanho.py:185-207` | O único teste de atualização de banco antigo usa um banco montado à mão que nenhuma versão publicada gerou. Não cobre selo depois da atualização, falha no meio, passagem 2.0.0 → 2.1.0 nem banco de versão mais nova. | Guardar como constantes de teste os esquemas da 1.6.1 e da 2.0.0; montar a pasta de dados da época (banco com dados, selo, marcador, config) e abrir por `preparar_sem_tela`, conferindo: dados preservados e banco íntegro; selo "ok" também depois de fechar sem usar; cópia válida e refeita se estiver com 0 byte; atualização repetível após falha injetada; recusa de banco com `user_version` maior que a suportada. | Confirmado (comparado com o esquema da etiqueta v1.1.0) | A212 |
| T-38 | `testes/test_versao.py:25, 91-96` | Nenhum teste garante que os registros da versão concordam entre si (número no código, topo do `VERSOES.md`, linha em `SHA256SUMS.txt`, Info.plist). Hoje todos dizem 2.1.0. Num clone novo, sem a pasta `versoes/`, o teste dos instaladores é pulado. | Acrescentar: (1) `AS.nome_do_dmg(VERSAO)` consta em `SHA256SUMS.txt` com 64 dígitos hexadecimais; (2) a primeira entrada `## x.y.z` de `VERSOES.md` é a `VERSAO`; (3) a expressão do `inventario.spec` aplicada a `inventario/__init__.py` devolve `VERSAO`; (4) se `dist/Inventario de Brincos.app` existir, o Info.plist traz `VERSAO` nos dois campos. | Confirmado pela leitura; estado atual coerente | A218 |
| T-39 | `docs/TESTES.md:98`; `inventario/interface/dialogos/editar_brinco.py:15, 101-118`; `testes/test_interface.py:190, 497` | O guia dos testes, um comentário e dois testes ainda falam do botão "Novo" e da ficha em branco, que nenhuma tela abre mais (o cadastro novo é feito por "Inserir brincos"). É código sem uso. | Escolher um dos caminhos (ver "Depende de decisão"): repor um botão para a ficha em branco, ou remover esse trecho de `editar_brinco.py`, os dois testes e a linha do guia, corrigindo o docstring e o comentário. | Confirmado (busca pelos chamadores de `editar_brinco`) | A129 |

---

## Refutados

Nenhum dos 48 achados desta parte foi refutado. Ajustes feitos pelos verificadores dentro de achados mantidos:

- T-07: o achado dizia "9 de 11 regras sem teste"; o correto é 8 de 10 no Rebanho, mais 3 do Estoque.
- T-29: o texto apontado está na linha 142 do documento, não na 64.
- T-17: o achado citava `ARQUITETURA.md` como um dos lugares que mencionam a cópia `antes-do-rebanho`; ela só aparece em `REBANHO.md` e `TESTES.md`.
- T-34: a crítica à simulação do `messagebox` inteiro foi considerada discutível e ficou opcional.
- T-15: o documento do protocolo não usa a palavra `python` no exemplo, mas também não indica o `.venv`.

Doze achados tiveram a gravidade reduzida pelo verificador (de alta para média: T-02, T-04, T-05; de média para baixa: T-09, T-12, T-13, T-17, T-25, T-31, T-32, T-34, T-35), sempre pelo mesmo motivo: não afetam os dados do usuário no uso diário.

---

## Depende de decisão

| Código | A escolha |
|---|---|
| T-01 | Quando houver alterações no GitHub e locais ao mesmo tempo: **parar e pedir para resolver** (mais simples e seguro; recomendado) ou tentar juntar sozinho com `git pull --rebase --autostash`. |
| T-05 | Corrigir só o nome do volume (resolve o caso do `.dmg`, é imediato) ou também tentar eliminar a limitação do acento com `LSEnvironment` (resolve pasta e renomeação, mas precisa de teste no aplicativo empacotado). |
| T-13 | Só corrigir o documento (a permissão de Bluetooth pode ser pedida a cada atualização) ou criar um certificado próprio para assinar o aplicativo, o que exige um passo manual único no Acesso às Chaves e teste ao vivo. |
| T-19 | Qual nome fica: "Outros" ou "Fora do estoque" no resumo da conferência; "Inserir brincos" ou "Cadastro rápido de brincos" para a janela. O relatório sugere alinhar a tela ao manual no primeiro caso e o título ao botão no segundo. |
| T-25 | As leituras e os eventos apagados com Cmd+Z/Apagar devem **sumir do banco** (como hoje; basta corrigir os textos) ou **ficar guardados como anulados** (trilha de auditoria completa; exige coluna nova e ajuste em relatórios e contagens). |
| T-29 | Ligar a gravação reforçada no disco (`fullfsync`; cada leitura fica um pouco mais lenta, em geral imperceptível) ou só corrigir a promessa nos textos. O relatório recomenda fazer as duas coisas. |
| T-39 | Repor um botão "Novo" (ficha completa, para cadastrar um brinco já com descrição e observação) ou remover de vez a ficha em branco. O mesmo assunto aparece na parte da tela do Estoque. |
| T-22 | O texto do guia do Rebanho depende de como forem corrigidos os comportamentos da leitura com ficha aberta e durante a contagem, tratados na parte da tela do Rebanho. |
