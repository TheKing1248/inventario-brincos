# Perfil do animal e manejos

O brinco com chip, o brinco numerado e a marca de fogo apontam para **um animal só**: o perfil. Nele ficam a categoria, o sexo, a idade e tudo o que foi feito, com a data. No final, tudo sai num pacote para outro sistema.

![Telas de manejo](imagens/manejo.png)

## 1. Lançar um manejo

1. Em **Manejo**, toque numa **lista** guardada ou num manejo só, e preencha o que a tela pede.

| Manejo | O que informar |
|---|---|
| **IATF** | dias das etapas (já vem 0, 8, 10) e o dia do D0. Produto e dose são opcionais. Na última etapa, a inseminação, também o sêmen e o inseminador |
| **Remédio** | o remédio. Dose e motivo são opcionais |
| **Vacina** | a vacina. Dose é opcional |
| **Cura** | o que foi curado: umbigo, bicheira, casco. Produto é opcional |
| **Pesagem** | nada no começo. Depois de cada animal, o peso em kg |
| **Diagnóstico** | nada no começo. Depois de cada animal, **Prenha** ou **Vazia** e, se souber, os dias de prenhez |
| **Parto** | nada no começo. Depois de cada vaca, o número da cria, ou das duas. Pode ficar vazio, se a cria ainda não tem brinco |
| **Lote** | o lote. O animal entra nele, na fazenda do trabalho; se estava em outra, é transferido |
| **Mais manejos…** | os da tabela abaixo, menos usados |

![Escolher o manejo e responder a pergunta](imagens/manejos.png)

| Em "Mais manejos…" | O que informar | Depois de cada animal |
|---|---|---|
| **Monta natural** | o touro | |
| **Escore corporal** | | nota de 1 a 5 (`3,5` vale) |
| **Tônus uterino** | | nota de 1 a 5 |
| **Ovários** | | o esquerdo e o direito, em texto. Basta um |
| **Muco e marca de bastão** | | os dois, em texto. Basta um. Feito no mesmo trabalho da inseminação, vai junto com ela para o Fertili |
| **Genética** | o procedimento | o escore ou resultado |
| **Ordenha** | | os quilos de até três ordenhas |
| **Cio, Aborto, Castração, Desmame** | | |
| **Outro** | o nome que quiser: brinco de mosca | |

As notas de 1 a 5 são uma escolha deste programa: o Fertili não mostra a escala que usa.

2. **Passe o bastão** nos animais. Cada um recebe a lista inteira, na hora, e o painel mostra o que ficou gravado nele.
3. **Finalizar.**

### Listas

Uma lista junta os manejos que são feitos de uma vez. Exemplo, "Compra de gado": lote, vacina de raiva, polivalente e brinco de mosca.

- **Montar antes:** **Nova lista…**, dê um nome e acrescente os manejos. Ela vai para o celular na sincronização, e a que for criada lá vem para cá.
- **Alterar ou apagar:** toque na lista; as duas opções ficam na janela de começar.
- **Usadas no curral:** ao finalizar, cada combinação de dois ou mais manejos usada no trabalho fica guardada também, sem nome.

### Mudar no meio do trabalho

| O que fazer | Onde | Vale para |
|---|---|---|
| Tirar, pôr ou acrescentar um manejo | **Mudar…** | os próximos animais, até mudar de novo |
| Voltar a uma lista já usada neste trabalho | o botão dela, abaixo do número | os próximos animais |
| Corrigir o que ficou gravado num animal | **Mudar só este**, ou clique nele nos últimos | só esse animal |

Quem já passou não muda quando a lista muda. Ler de novo o mesmo animal também não acrescenta nada.

### Animal sem chip e troca de brinco

- **Sem chip:** digite a marca de fogo ou o número do brinco. Se houver mais de um animal com o número, a tela pergunta qual. Se não houver nenhum, oferece criar o perfil.
- **Trocar brinco:** ache o animal pela marca, pelo número ou pelo chip antigo, diga se o antigo foi **perdido** ou está **estragado** e leia o novo. O perfil e o histórico continuam os mesmos. O brinco antigo fica no histórico, com a data e o motivo, e sai do estoque. O animal que ainda não passou recebe também a lista.
- Serve do mesmo jeito para pôr o primeiro chip num animal que só tinha marca ou número.

| Cor | Significado |
|---|---|
| Verde | gravado. "Animal novo, perfil criado" quer dizer que o chip não estava em nenhum animal |
| Amarelo | já tinha passado e nada mudou; ou foi gravado, mas não passou no D0 da IATF |
| Vermelho | não gravado, com o motivo |

- **Manejo com pergunta** (pesagem, diagnóstico, parto e outros)**:** o animal só é gravado depois da resposta. Ler outro antes disso deixa o anterior sem gravar, e a tela avisa. **Pular** desiste do animal que está na tela.
- **Data anterior:** mude a data para lançar o que já foi feito. Data futura é recusada.
- **Engano:** `Cmd+Z` tira o último animal. Para tirar outro, clique nele.
- **Histórico:** botão **Histórico** na tela de escolher o manejo, ou **••• → Histórico de manejos**. É uma tela, com os dias de curral à esquerda e o dia escolhido à direita. Em cima, **Tudo**, **Vacina**, **Pesagem** e os outros tipos já usados filtram a lista. O dia mostra quantos animais passaram, o peso médio, prenhas e vazias, e cada animal com o que recebeu. **Faltaram N** mostra quem é do mesmo lote e não passou: vale para os lotes em que pelo menos a metade passou, e só nos 7 dias seguintes, porque usa o lote de hoje. Clicar num animal, ou passar o bastão nele, abre a ficha, com o último peso, o ganho entre as duas últimas pesagens e um cartão por dia. **Editar** abre a ficha completa.
- **Continuar depois:** no **Histórico**, clique no dia e em **Continuar**. Se o programa fechar no meio, ele continua de onde parou.

## 2. IATF

Cada etapa é lançada no dia em que é feita. Depois do D0, a IATF aparece na tela Manejo com a próxima etapa e a data prevista ("D8 em 30/12").

- O placar mostra quantos passaram e quantos eram esperados. **Faltando** abre a lista de quem passou no D0 e ainda não passou nesta etapa.
- A mesma etapa pode ser feita em mais de um dia: a conta soma tudo.
- Animal cadastrado como macho é recusado, aqui e no diagnóstico.
- A IATF sai da tela quando a última etapa fica completa, ou em **Encerrar esta IATF**. Os dados continuam no perfil.

## 3. Categoria, sexo e idade

- **Categorias:** Bezerro, Bezerra, Garrote, Novilha, Vaca, Boi, Tourinho e Touro. A categoria preenche o sexo, e a combinação errada (vaca macho) é recusada.
- **Idade:** digite `8 meses` ou `2 anos`, ou o nascimento. O programa guarda o nascimento, então a idade se atualiza sozinha. A categoria **não** muda sozinha com a idade.
- **Animal sem perfil lido num manejo:** o perfil é criado com o chip, a fazenda e a "categoria dos sem perfil". Para dar o número, passe o chip em **Identificar** e digite o brinco e a marca de fogo.
- **Vários de uma vez:** em **Animais**, marque e clique em **Completar perfil…**.

## 4. Banco de dados

| Tabela | Conteúdo |
|---|---|
| `iatf` | nome, dias das etapas, data do D0, quando foi encerrada |
| `conjuntos` | as listas guardadas: nome e manejos (JSON). A apagada fica marcada, para não voltar do celular |
| `manejo_telas` | as combinações usadas no trabalho em andamento |
| `manejos` | o trabalho de que faz parte (`lote`) e se está na lista dos próximos (`na_lista`); tipo, produto, dose, motivo, sêmen, inseminador, observação, data; na IATF, qual protocolo e qual etapa |
| `manejo_animais` | os animais de cada manejo, com o evento na linha do tempo; o peso, o resultado ou o brinco novo (`valor`; com mais de uma parte, separadas por ` / `, e `-` na vazia), como o animal estava antes do lote ou da troca, para desfazer (`antes`), e quando foi lançado no Fertili (`fertili_em`) |

`iatf` e `manejos` têm uma `chave` própria, igual em qualquer aparelho, para a troca com o celular. A verificação de integridade confere se cada manejo está na linha do tempo do animal.

**Atualização.** Um banco da versão anterior ganha as três tabelas ao ser aberto, e a tabela `animais` ganha a coluna `numero_fertili`. Antes, uma cópia fica ao lado: `inventario.db.antes-do-manejo`.

## 5. Levar para outro sistema

Em **Animais → ••• → Exportar perfis e manejos…** sai um `.zip`:

| Arquivo | Conteúdo |
|---|---|
| `animais.csv` | um perfil por linha |
| `manejos.csv` | um manejo de um animal por linha |
| `iatf.csv` | uma linha por animal e IATF, com a data de cada etapa em colunas |
| `SHA256SUMS.txt` | código de verificação de cada planilha |

As planilhas se ligam pela coluna `animal` e trazem também chip, brinco e marca de fogo. O pacote é relido e conferido ao salvar. 

### Fertili 360

É o sistema de destino, analisado em 22/12/2026. Não foi visto botão de enviar arquivo: cada tela de importação é uma grade onde se cola o bloco copiado de uma planilha, e depois se salva.

| Daqui | Tela de importação de lá | Colunas |
|---|---|---|
| Perfil | Importar Animais | Nome, Brinco Eletrônico, Numeração, Sexo, Idade em Meses, Data de Nascimento, Lote, Raça, pesos, Observação e outras |
| IATF, primeira etapa | Aplicações de Implantes | Animal, Data, Observação |
| IATF, etapa do meio | Remoções de Implantes | Animal, Data, Observação |
| IATF, última etapa | Inseminações | Animal, Data, Sêmen, Inseminador, Muco, Marca de Bastão, Observação |
| Diagnóstico | Diagnósticos de Gestação | Animal, Data, Resultado, Exposição, Período Gestacional |
| Parto | Partos | Animal, Data, Cria 1, Cria 2, Observação |
| Monta natural | Montas Naturais | Animal, Data, Touro |
| Escore corporal | Escores Corporais | Animal, Data, Escore, Observação |
| Tônus uterino | Tônus Uterinos | Animal, Data, Escore |
| Ovários | Avaliações Ovarianas | Animal, Data, Ovário Esquerdo, Ovário Direito |
| Genética | Manejos de Genética | Animal, Data, Procedimento, Escore, Observação |
| Ordenha | Ordenhas | Animal, Data, Primeira, Segunda e Terceira Ordenha (kg) |
| Cio, aborto, castração, desmame | Detecções de Cio, Abortos, Castrações, Desmames | Animal, Data, Observação |
| Pesagem | Pesagens | Animal, Data Peso, Peso (kg), Observação |
| Remédio, vacina, cura | Manejos Sanitários | Animal, Data, Procedimento Sanitário (já cadastrado lá), Observação |
| Troca de brinco com chip | Alterações de Brinco Eletrônico | Animal, Data, Número, Observação |

- A ligação entre as etapas da IATF e essas telas é uma interpretação: lá não existe lançamento com o nome IATF.
- **Exposição**, no diagnóstico, sai em branco: não se sabe o que o Fertili espera nela.
- **Só à mão lá:** morte, observação avulsa e transferência de embrião não têm tela de importação.
- **Não é guardado aqui:** financeiro, compras e vendas, estoque de ração e áreas, que não são dados do animal.
- A **categoria** não tem coluna na importação.
- O **número de controle** de lá pode ser diferente da marca de fogo. Por isso o perfil tem o campo **Número no Fertili**.
- O programa **não acessa** o Fertili. Quem exporta, cola e salva lá é o usuário.

**Comparar.** No Fertili, exporte a lista de Bovinos em `.csv`. Aqui, em **Animais → ••• → Comparar com o Fertili…**, escolha o arquivo. Se ele for de uma fazenda só, escolha a fazenda na janela.

| Lista | O que mostra |
|---|---|
| Diferentes | sexo, nascimento, chip ou número que não batem; e quem trocou de brinco e lá ainda está com o antigo |
| Só no Fertili | está lá e não está aqui |
| Só aqui | está aqui e não está lá |
| Repetidos | o mesmo número, ou o mesmo chip, em mais de um animal de lá |

A ligação é pelo chip. Sem ele, vale o número, desde que não se repita. Nada muda sozinho: **Guardar números do Fertili** põe no perfil o número de lá, só em quem ainda não tem. Lote e peso não são comparados.

**Lançar.** Em **Manejo → ••• → Lançar no Fertili…** ficam os manejos finalizados que faltam lançar. Clique em um e em **Copiar para o Fertili**; lá, abra a tela de importação indicada, cole e salve. A grade abre com 50 linhas: para mais animais, acrescente linhas antes. Depois, **Já lancei no Fertili** tira os animais da lista, para não lançar duas vezes. **Salvar planilha…** guarda o mesmo bloco em arquivo.

- Animal sem número do Fertili, ou com número repetido, fica fora do bloco e continua a lançar.
- "Lançar à mão": não há tela de importação para esse manejo, como o lote.
- **Remédio, vacina e cura:** o nome tem de ser igual ao procedimento cadastrado lá.
- **Não conferido no Fertili:** a colagem em si, os formatos de data e de resultado, e o arquivo exportado de verdade. As colunas foram copiadas das telas de lá.

## 6. O que ainda não existe

- Carência do remédio.
- Lançamento direto no Fertili: o bloco é copiado e colado por quem usa.
