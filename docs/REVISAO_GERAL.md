# Revisão geral de 22/12/2026

O programa foi lido por inteiro à procura de defeitos, falhas de segurança, estouro de memória e problemas de arquitetura. Os defeitos principais foram repetidos por 36 testes em `testes/test_revisao.py`; 35 falhavam antes da correção.

A revisão do aplicativo Android está no repositório dele: [app-bastao](https://github.com/TheKing1248/app-bastao).

## Corrigido

### Backup e restauração

| O que acontecia | Agora |
|---|---|
| Escolher o próprio banco em uso como backup travava o programa | é recusado, com aviso |
| Um arquivo SQLite qualquer era aceito como backup | só serve um banco deste programa |
| Com o banco atual danificado, a restauração falhava ao tentar copiá-lo | os arquivos são guardados como estão, e a restauração segue |
| Se a cópia do backup falhasse no meio, o banco já tinha saído do lugar | o backup é copiado por inteiro antes de tomar o lugar |
| Uma restauração recusada encerrava a sessão aberta | a sessão continua |
| Um disco cheio deixava uma cópia pela metade | a cópia incompleta é apagada |
| Uma gravação que falhava podia entrar depois, sem aviso | é desfeita na hora |
| Uma versão antiga do programa abria um banco mais novo | é recusado, com o pedido de atualizar |

### Estoque, contagem e rebanho

| O que acontecia | Agora |
|---|---|
| Numa sessão reaberta, reler um brinco que tinha mudado não fazia efeito | a regra é aplicada de novo |
| Desfazer uma leitura podia devolver a situação "aplicado" a um brinco sem animal | a situação não volta para "aplicado" |
| Chip lido como "sem animal" e identificado durante a contagem ficava contado duas vezes, ou como faltante | passa a contar para o animal, com a hora da leitura |
| Animal que mudava de fazenda ou de lote durante a contagem deixava a soma errada | contados mais faltantes é sempre igual aos esperados |
| Finalizar uma contagem não conferia o banco | confere e sela, como no fim de uma sessão |
| Dava para apagar um animal que já estava numa contagem | é recusado |
| "São João" e "SÃO JOÃO" viravam duas fazendas | é a mesma fazenda |
| Um relógio errado no computador trocava a ordem das fazendas do animal | vale a ordem em que foi registrado |
| `%` e `_` na busca traziam tudo; "Lote 1", com espaço, não achava nada | valem como letras |
| Dois relatórios no mesmo segundo se sobrescreviam | cada um tem o seu arquivo |

### Planilhas e celular

| O que acontecia | Agora |
|---|---|
| Uma célula vazia apagava o que estava no cadastro | célula vazia não muda nada |
| Planilha gravada pelo Excel em Windows-1252 perdia os acentos | os dois formatos são lidos |
| O apóstrofo que protege o Excel de fórmulas voltava para o cadastro | é retirado na importação |
| Planilha só com cor e número era ignorada | cria os brincos visuais |
| Brinco "aplicado" na planilha entrava no cadastro sem animal | é ignorado e contado no aviso |
| Corrigir a ficha de um brinco no computador fazia a saída feita no campo ser desprezada | só uma mudança de situação tem precedência |
| Um arquivo enorme era lido inteiro para a memória | acima de 20 MB, é recusado |

### Manejo

| O que acontecia | Agora |
|---|---|
| Um manejo apagado no computador voltava na próxima sincronização com o celular | não volta: a chave dele fica guardada |
| Ao tirar de um manejo um animal que faltou numa contagem, o perfil podia ser apagado, e a contagem ficava com um animal que não existe | o perfil continua |
| Finalizar um manejo não conferia o banco | confere e sela, como no fim de uma sessão |

### Tela de escolha entre celular e computador

Revisada depois, antes de ser instalada pela primeira vez (seção 49 do [histórico](HISTORICO_DO_DESENVOLVIMENTO.md)).

| O que acontecia | Agora |
|---|---|
| Uma edição que as regras recusavam (a marca de fogo já é de outro animal) sumia do celular sem ninguém ver | vira pergunta, e nada se perde |
| A mesma edição, enviada duas vezes, travava a sincronização se o chip tivesse passado para outro animal | a repetida é ignorada |
| Corrigir só a maiúscula de um texto no celular não tinha efeito | a correção entra |

### Bastão e segurança

| O que acontecia | Agora |
|---|---|
| Um aparelho que nunca mandasse fim de linha faria a memória crescer sem limite | a linha tem no máximo 512 caracteres |
| O programa se conectava sozinho a qualquer aparelho com nome parecido | sozinho, só ao `RFID_UART`; os outros continuam na lista |
| Ao desconectar, a tela às vezes continuava como conectada | o aviso sempre chega |
| Com o Bluetooth desligado, o registro crescia com o mesmo erro completo a cada tentativa | o erro completo vai uma vez |
| Outros usuários do mesmo computador podiam ler o banco e os backups | só o dono lê |
| A lista de brincos ficava lenta com muitas leituras | há um índice para isso |

## Conferido e sem problema

- Todo valor vai ao banco como parâmetro, nunca colado no SQL.
- A tela só chama as funções marcadas com `@acao`, e tudo o que é digitado aparece como texto, nunca como HTML.
- O programa não abre porta de rede e não envia nada pela internet.
- Python não tem o estouro de buffer clássico da linguagem C. O risco equivalente é o de crescer sem limite, tratado acima.
- Não há senha, chave nem dado do rebanho no repositório ou no histórico dele.

## Limites conhecidos

- **SHA-256 mostra que o arquivo chegou inteiro, não quem o mandou.** A troca por Bluetooth não tem cifra própria, e os 4 números evitam engano, não são senha. Só sincronize com o seu celular.
- **O banco e os backups não são cifrados.** Quem usa a sua conta no computador consegue ler. A proteção é a senha do computador e o disco cifrado (FileVault no Mac).
- **Um brinco identificado no animal errado** só pode ser desfeito enquanto o animal não tem histórico. Depois disso, corrige-se a ficha.
- **Relatórios antigos emitidos de novo** usam os dados de hoje do cadastro. O arquivo emitido na época não muda.
- **Uma contagem começada não pode ser cancelada,** só finalizada.
