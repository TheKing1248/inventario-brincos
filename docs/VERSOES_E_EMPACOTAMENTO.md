# Versões e empacotamento para macOS

## Desde a 3.0.0: o GitHub publica e o programa se atualiza

É o mesmo esquema do aplicativo do celular.

**Publicar uma versão** são três passos, de qualquer computador:

1. Mude `VERSAO` em `inventario/__init__.py`.
2. Ponha a entrada dela no topo de [VERSOES.md](../VERSOES.md), com uma linha `- ` para cada novidade. São essas linhas que o programa mostra antes de atualizar.
3. Mande para a `main`.

O GitHub (`.github/workflows/publicar.yml`) roda os testes num Mac, monta o aplicativo, roda o autoteste dele, empacota num `.zip`, calcula o SHA-256 e cria a página da versão em **Releases**, com o pacote e um arquivo `versao.json`. Se um passo falha, nada é publicado. Nos ramos de trabalho (`claude/**`), ele só monta e testa; o pacote fica nos artefatos da execução.

**O programa instalado** (`inventario/atualizacao.py`):

1. Uma vez por dia, ao abrir, lê `releases/latest/download/versao.json`. Sem internet, não acontece nada.
2. Se o número publicado é maior que o dele, o **Início** mostra **Atualizar para a versão…**. **••• → Procurar versão nova…** procura na hora.
3. **Atualizar agora** baixa o pacote para a pasta de dados e confere o **tamanho e o SHA-256** com o `versao.json`. Arquivo diferente é apagado, e nada muda.
4. O pacote é aberto numa pasta à parte. O programa confere que é o Inventário de Brincos (identificador `br.inventario.brincos`), na versão anunciada, e que ele **abre neste Mac** (`--versao`).
5. Uma cópia do banco vai para `antes_de_atualizar/`, na pasta de dados (ficam as 3 últimas).
6. O programa fecha do jeito normal (backup automático, selo, relatório). Um roteiro pequeno espera ele fechar, guarda o aplicativo antigo em `atualizacao/anterior.app`, põe o novo no lugar e abre. Se a troca falhar, o antigo volta.
7. Ao abrir na versão nova, o aplicativo antigo guardado e o pacote são apagados.

| Campo do `versao.json` | Conteúdo |
|---|---|
| `versao` | o número publicado |
| `arquivo` | o endereço do pacote; só é aceito dentro de `releases/download/` deste repositório, por HTTPS |
| `sha256`, `tamanho` | do pacote |
| `arquitetura` | `arm64` (Mac com chip Apple). Noutro tipo de Mac, o programa avisa e não troca |
| `esquema` | a versão do banco de dados. O programa não troca por uma versão de banco mais antigo |
| `novidades` | as linhas da entrada em `VERSOES.md` |

**O que a conferência garante e o que não garante:** o SHA-256 acusa download incompleto ou arquivo trocado no caminho. Ele vem do mesmo GitHub que o pacote: quem conseguir publicar no repositório consegue publicar uma versão. Proteja a conta com verificação em duas etapas. O aplicativo não tem a assinatura de desenvolvedor da Apple (exige conta paga).

**Limites:**

- Só o aplicativo do Mac com chip Apple se troca sozinho. Quem roda pela pasta baixada (Windows, Linux) vê o aviso e baixa a pasta nova.
- A cada versão, o macOS pode perguntar de novo se o programa pode usar o Bluetooth.
- O aplicativo precisa estar numa pasta em que o usuário pode gravar, como **Aplicativos**.
- A primeira instalação da 3.0.0 é feita à mão: as versões anteriores não sabem se atualizar.

O que vem abaixo descreve o jeito anterior, pelo Mac (`ferramentas/nova_versao.py`), que continua funcionando para gerar um `.dmg`.

Cada alteração do programa vira uma **versão**: um número, uma anotação do que mudou, uma etiqueta no git e um instalador para macOS. Um comando só faz tudo isso.

## Gerar uma versão nova

Dê dois cliques em `Gerar nova versão.command`. Ele pergunta o tipo da versão e uma frase dizendo o que mudou.

Pelo terminal, o mesmo comando é:

```bash
.venv/bin/python ferramentas/nova_versao.py recurso "relatório por lote"
```

Antes de começar, ele traz as alterações que estiverem no GitHub e ainda não estiverem no computador (por exemplo, uma edição do README feita no site). Depois, nesta ordem:

1. **Testes:** roda a suíte inteira. Se um teste falhar, para aqui e nada muda.
2. **Número:** troca `VERSAO` em `inventario/__init__.py` e anota a mudança no topo de [VERSOES.md](../VERSOES.md).
3. **Empacotamento:** o PyInstaller gera `dist/Inventario de Brincos.app`.
4. **Autoteste:** o aplicativo empacotado é executado com `--autoteste`. Ele confere que a janela, as telas, o banco de dados e a parte de Bluetooth vieram dentro do pacote, e que a versão é a esperada. A assinatura do aplicativo também é conferida.
5. **Instalador e hash:** monta `versoes/Inventario-de-Brincos-<versão>.dmg`, calcula o hash SHA-256 dele, grava `<instalador>.dmg.sha256` ao lado e anota o hash em `SHA256SUMS.txt`.
6. **Git:** faz o commit de tudo o que estava alterado, cria a etiqueta `v<versão>` e envia ao GitHub. Com `--sem-enviar`, fica só no computador.

Se qualquer passo depois do 2 falhar, o número da versão e o `VERSOES.md` voltam ao que eram.

## Numeração

O número tem três partes, `GRANDE.RECURSO.CORRECAO`:

| Tipo | Quando usar | Exemplo |
|---|---|---|
| `correcao` | conserto ou ajuste pequeno | 1.4.2 → 1.4.3 |
| `recurso` | função nova | 1.4.2 → 1.5.0 |
| `grande` | mudança que quebra o jeito anterior de usar ou os dados | 1.4.2 → 2.0.0 |

A versão aparece na tela inicial, no rodapé dos relatórios, no log e em **Sobre** do aplicativo no Finder.

Para ver ou voltar a uma versão antiga pelo git:

```bash
git tag
```

```bash
git checkout v1.1.0
```

## Instalar o aplicativo

1. Abra o arquivo `.dmg` da pasta `versoes/`.
2. Arraste **Inventario de Brincos** para **Applications**.
3. Na primeira vez que conectar o bastão, o macOS pergunta se o aplicativo pode usar o Bluetooth. Permita.

O aplicativo empacotado pede a permissão de Bluetooth em nome próprio. Não depende mais do Terminal.

Para atualizar, repita os passos 1 e 2 com o `.dmg` novo e escolha **Substituir**. Os dados não são tocados.

## Hash (assinatura) de cada instalador

Todo `.dmg` gerado tem um hash SHA-256, que funciona como uma impressão digital do arquivo: se um único byte mudar, o hash muda. O mesmo hash fica em três lugares:

| Onde | O quê |
|---|---|
| `versoes/<instalador>.dmg.sha256` | arquivo ao lado do instalador, no formato do comando `shasum` |
| `SHA256SUMS.txt`, na raiz do repositório | lista com o hash de todas as versões, guardada no git |
| página da versão no GitHub (**Releases**) | o hash aparece no texto, e o `.dmg` e o `.sha256` ficam anexados |

**Conferir um instalador baixado**, na pasta onde estão o `.dmg` e o `.sha256`:

```bash
shasum -a 256 -c Inventario-de-Brincos-1.4.0.dmg.sha256
```

A resposta `OK` quer dizer que o arquivo é idêntico ao que foi gerado. Pelo projeto, o comando abaixo compara com o `.sha256` e também com `SHA256SUMS.txt`:

```bash
.venv/bin/python ferramentas/assinaturas.py conferir versoes/Inventario-de-Brincos-1.4.0.dmg
```

**O que o hash garante e o que não garante:** ele acusa download incompleto, arquivo estragado ou trocado por engano. Não é a assinatura de desenvolvedor da Apple (essa exige conta paga), então o aviso de "desenvolvedor não identificado" em outros Macs continua. E quem conseguir alterar o repositório pode trocar o instalador e o hash juntos: a proteção vale enquanto a conta do GitHub estiver segura.

Para publicar de novo uma versão já gerada: `.venv/bin/python ferramentas/assinaturas.py publicar 1.3.1`.

## Onde ficam os dados

| Como o programa roda | Pasta dos dados |
|---|---|
| Aplicativo empacotado | `~/Library/Application Support/Inventário de Brincos/` |
| Pelo código (`Iniciar Inventário.command`) | `dados/`, dentro do projeto |

São duas pastas separadas, com bancos separados. Em **••• → Backup… → Detalhes do banco de dados** o programa mostra a que está em uso.

## Limites

- **Só chip Apple (M1 em diante).** O Python usado para empacotar é `arm64`. Para Mac com Intel é preciso empacotar num Mac Intel ou com um Python "universal2".
- **Sem assinatura da Apple.** A assinatura é local ("ad hoc"). Em outro Mac, a primeira abertura mostra o aviso de desenvolvedor não identificado. Libera-se uma vez em Ajustes do Sistema → Privacidade e Segurança → **Abrir Mesmo Assim**. Para tirar o aviso é preciso uma conta de desenvolvedor da Apple (assinatura e autenticação).
- **O arquivo do aplicativo não tem acento** (`Inventario de Brincos.app`). Até a versão 2 era uma exigência das telas em Tk. O nome foi mantido para a versão nova substituir a instalada.
- **Os instaladores não entram no histórico do git** (as pastas `build/`, `dist/` e `versoes/` são ignoradas), para o repositório não inchar. Eles ficam anexados à página de cada versão no GitHub (aba **Releases**), junto com o hash.

## Arquivos do empacotamento

| Arquivo | Para que serve |
|---|---|
| `ferramentas/nova_versao.py` | o comando que faz tudo |
| `Gerar nova versão.command` | o mesmo, com perguntas, para abrir com dois cliques |
| `empacotamento/inventario.spec` | receita do PyInstaller: nome, ícone, versão e o texto da permissão de Bluetooth |
| `empacotamento/iniciar.py` | ponto de entrada do aplicativo, com `--versao` e `--autoteste` |
| `empacotamento/gerar_icone.py` | desenha o ícone (`icone.icns`) |
| `requirements-dev.txt` | PyInstaller e o que ele precisa, com versões fixas |
| `VERSOES.md` | histórico de versões |

Para preparar um computador novo para empacotar:

```bash
.venv/bin/pip install -r requirements-dev.txt
```
