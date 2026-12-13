# Auditoria do Inventário de Brincos — versão 2.1.0

Feita em 12/12/2026. Nenhuma linha do programa foi alterada: este relatório só lista o que deve ser modificado.

## Resultado

A auditoria levantou 243 achados. Juntando os repetidos, são **186 modificações**:

| Parte | Arquivo | Modificações | Crítica | Alta | Média | Baixa |
|---|---|---|---|---|---|---|
| 1. Backend (dados e regras) | [01-backend.md](01-backend.md) | 54 | 1 | 5 | 24 | 24 |
| 2. Telas: janela principal e Estoque | [02-frontend-estoque.md](02-frontend-estoque.md) | 53 | 0 | 6 | 10 | 37 |
| 3. Telas: Rebanho | [03-frontend-rebanho.md](03-frontend-rebanho.md) | 40 | 0 | 1 | 10 | 29 |
| 4. Testes, documentação e empacotamento | [04-testes-documentacao-empacotamento.md](04-testes-documentacao-empacotamento.md) | 39 | 0 | 1 | 6 | 32 |
| **Total** | | **186** | **1** | **13** | **50** | **122** |

Cada modificação tem um código (B-, E-, R-, T-), o arquivo e a linha, o que acontece, o que mudar e como foi conferida. Os achados brutos, com a evidência de cada um, estão em [achados.json](achados.json).

## As 14 mais graves

| Código | O que acontece | Conferência |
|---|---|---|
| **B-01** (crítica) | Nenhum backup feito antes da 2.1.0 pode ser restaurado: a restauração para com "no such table". Vale também para a cópia `antes-do-rebanho`. | confirmado |
| **B-02** | Banco com defeito que ainda abre não consegue ser restaurado pelo programa: a cópia de segurança obrigatória herda o defeito e cancela tudo. | confirmado |
| **E-02** | Banco com defeito no meio do arquivo: a tela inicial só oferece Fechar, e o programa não abre mais. | confirmado |
| **E-01** | Depois de restaurar um backup com janelas abertas, Apagar/Cmd+Z apaga dados errados do banco restaurado. | confirmado |
| **B-03** | Cada leitura fica mais lenta conforme o histórico cresce (0,7 s por leitura com 2.000 leituras). Falta um índice no banco e todas as abas são redesenhadas a cada leitura. | confirmado |
| **R-01** | No Rebanho, chip lido com uma ficha ou janela aberta é descartado, só com um som. Numa contagem, os animais seguintes aparecem como faltando. | confirmado |
| **B-04** | Chip lido como "sem animal" e identificado durante a contagem continua errado no balanço. | confirmado |
| **B-05** | Marca de fogo com espaço, hífen ou acento não é encontrada; "AB 12" acha o animal "AB12". | confirmado |
| **B-06** | Erro de identificação descoberto depois de fechar o programa não tem conserto: nenhuma tela apaga o animal nem troca o brinco dele. | confirmado |
| **E-04** | Ao abrir uma janela, o cursor não fica no campo e o que se digita é perdido. | confirmado |
| **E-05** | F4 cola a área de transferência no campo do número e F2 recorta o texto (atalhos do próprio Tk no macOS). Pode gravar brinco com número errado. | confirmado |
| **E-06** | O topo da janela Digitar brincos continua mostrando o modo antigo depois da troca de modo: diz Entrada e o próximo número sai do estoque. | só um revisor; causa conferida no código |
| **E-03** | Leitura do bastão durante uma pergunta de relatório pode deixar duas sessões abertas. | plausível, não reproduzido com janela real |
| **T-01** | Gerar versão havendo alterações no GitHub e no computador ao mesmo tempo pode publicar arquivo com marcas de conflito. | confirmado |

## Ordem sugerida de correção

Cada lote pode virar uma versão.

1. **Segurança dos dados:** B-01, B-02, E-02, E-01, B-07 (escolher o próprio banco como backup deixa o banco com 0 byte), B-08 (programa antigo abrindo banco novo), B-09 (trabalho no Rebanho nunca dispara selo nem backup).
2. **Uso no curral:** B-03, R-01, B-04, B-05, B-06, E-04, E-05, E-06, E-03 e as médias R-02 a R-09 da contagem e da identificação.
3. **Planilhas e conferência:** B-15, B-17, B-18 (importação), B-20, B-24, B-14, E-07 a E-16.
4. **Geração de versões e documentação:** T-01 a T-07.
5. **Baixas:** as 122 restantes, na maioria texto cortado, rótulos diferentes para a mesma coisa, documentação desatualizada e testes fracos.

## O que depende de decisão sua

Cada arquivo termina com uma seção "Depende de decisão". As principais:

- **R-11 / B-06:** não existe como dar baixa num animal (venda, morte) nem trocar brinco perdido. Isso é a fase 3 do plano do Rebanho. Enquanto não existir, animal morto aparece como faltando em toda contagem. Antecipar a fase 3 ou só avisar na tela e no manual?
- **R-03:** na contagem, fixar a lista de esperados ao iniciar, ou recalcular e mostrar à parte os que saíram durante a contagem?
- **R-04:** o lote da contagem deve ser só de escolha, ou livre com confirmação quando não houver nenhum animal?
- **R-08:** segundo chip lido antes do Enter: aceitar com aviso ou recusar?
- **E-11:** em Sessões anteriores, separar "Ver" de "Reabrir e continuar"?
- **T-19:** nomes definitivos de abas e janelas que hoje aparecem com dois nomes.

## Limites desta auditoria

- **Bastão real e teclado físico:** não foram usados. As leituras entraram pela mesma fila que o bastão usa.
- **Seus dados e o aplicativo instalado:** não foram tocados. Tudo rodou com bancos temporários.
- **Segundo revisor:** 12 dos 25 achados das telas do Estoque ficaram sem conferência independente (A171, A173, A175, A177, A179, A181, A183, A185, A187, A189, A191, A193). Cinco deles repetem achados confirmados; os outros estão marcados como "não verificado" na Parte 2.
- **Plausíveis:** 10 achados não puderam ser reproduzidos (dependem de queda de energia, de desligar o Bluetooth ou de uma janela de pergunta real na tela).
- **Refutados:** nenhum achado foi derrubado por inteiro; só um item do A199.
- **Fotos das telas:** feitas com dados de exemplo, nos tamanhos 1040×640 e 1400×860, modo escuro.

## Como foi feita

Onze revisores, um por área (dados, regras do estoque, regras do rebanho, interação entre os módulos, telas do Estoque, telas do Rebanho, inspeção visual, concorrência, testes, documentação, empacotamento). Cada achado passou por um segundo revisor encarregado de tentar derrubá-lo. Um crítico apontou cinco frentes que tinham ficado de fora (relatórios do Rebanho, migração de banco antigo, aplicativo empacotado, um dia inteiro de curral com virada de ano, uso só pelo teclado), e elas foram auditadas do mesmo jeito.
