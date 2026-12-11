# Versões e empacotamento para macOS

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
4. **Autoteste:** o aplicativo empacotado é executado com `--autoteste`. Ele confere que as janelas (Tk), o banco de dados e a parte de Bluetooth vieram dentro do pacote, e que a versão é a esperada. A assinatura do aplicativo também é conferida.
5. **Instalador:** monta `versoes/Inventario-de-Brincos-<versão>.dmg`.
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

## Onde ficam os dados

| Como o programa roda | Pasta dos dados |
|---|---|
| Aplicativo empacotado | `~/Library/Application Support/Inventário de Brincos/` |
| Pelo código (`Iniciar Inventário.command`) | `dados/`, dentro do projeto |

São duas pastas separadas, com bancos separados. O botão **📁 Banco de dados** do programa sempre mostra a que está em uso.

## Limites

- **Só chip Apple (M1 em diante).** O Python usado para empacotar é `arm64`. Para Mac com Intel é preciso empacotar num Mac Intel ou com um Python "universal2".
- **Sem assinatura da Apple.** A assinatura é local ("ad hoc"). Em outro Mac, a primeira abertura mostra o aviso de desenvolvedor não identificado. Libera-se uma vez em Ajustes do Sistema → Privacidade e Segurança → **Abrir Mesmo Assim**. Para tirar o aviso é preciso uma conta de desenvolvedor da Apple (assinatura e autenticação).
- **O arquivo do aplicativo não tem acento** (`Inventario de Brincos.app`). O Tcl/Tk embutido não abre a partir de um caminho com letra acentuada. Pelo mesmo motivo, não instale o aplicativo dentro de uma pasta com acento no nome.
- **Os instaladores não vão para o git.** As pastas `build/`, `dist/` e `versoes/` são ignoradas: o repositório guarda o código e as etiquetas, e qualquer versão pode ser empacotada de novo a partir da etiqueta.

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
