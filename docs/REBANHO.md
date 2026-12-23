# Módulo Rebanho

O programa tem duas partes, que aparecem como dois grupos no menu do alto:

- **Estoque de brincos:** entrada, saída e conferência dos brincos (o que existia até a versão 1.6).
- **Rebanho:** os animais, com as telas Identificar, Transferir, Contagem e Animais. Cada brinco aplicado representa um animal.

Este documento descreve o módulo Rebanho: a ideia, as telas, as regras e o banco de dados. As regras ficam em `inventario/rebanho.py` e as telas em `inventario/interface/paginas/`.

## 1. A ideia central

**Identificar um animal e dar saída no brinco são a mesma ação.** Ao gravar um animal na tela de campo, o programa, numa única transação:

1. cria o animal;
2. liga os brincos a ele (chip, brinco numerado, ou os dois);
3. tira esses brincos do estoque, com a situação **aplicado**;
4. escreve os dois primeiros eventos do histórico: *Entrada* e *Identificação*.

Assim o estoque e o rebanho nunca ficam em desacordo e nada é digitado duas vezes.

Um animal pode ter **brinco com chip**, **brinco numerado** e **marca de fogo**, em qualquer combinação. Basta um dos três.

## 2. O histórico nunca é sobrescrito

Tudo o que acontece com o animal vira um **evento com data** (tabela `eventos_animal`), e a ficha mostra esses eventos como um extrato, do mais recente para o mais antigo.

| Evento | Quando é criado |
|---|---|
| Entrada | ao identificar o animal (traz a fazenda e o pasto) |
| Identificação | ao identificar o animal (traz os brincos e a marca de fogo) |
| Transferência | ao levar o animal para outra fazenda, ou outro pasto |
| Correção da ficha | ao alterar um dado da ficha; o texto diz o que era e o que ficou |
| Manejo | ao passar o animal num manejo (IATF, remédio, vacina, cura); ver [MANEJO.md](MANEJO.md) |
| Contagem | ao ler o animal numa contagem do rebanho; fica o registro de que ele foi visto naquele dia, naquela fazenda |

Mudar o animal de fazenda **não troca um campo**: cria uma transferência. A coluna `animais.fazenda_id` guarda só "onde está agora", e a verificação de integridade confere se ela bate com o último movimento do histórico.

A ficha mostra também **as fazendas por onde o animal passou**, com a data de chegada e de saída de cada uma, e **os brincos** que ele tem ou já teve.

## 3. As telas

### Identificar (a tela de campo)

![Tela Identificar](imagens/identificar.png)

Feita para o curral: letras grandes, só bastão e teclado.

1. **Leia o chip** com o bastão. O campo do chip é preenchido sozinho e o cursor vai para o número.
2. **Digite o número** do brinco numerado. As setas **↑** e **↓** trocam a cor.
3. **Enter** passa para a **marca de fogo**; digite e dê **Enter** de novo para gravar. Com a opção "Os animais têm marca de fogo" desmarcada, o primeiro Enter já grava.
4. A tela esvazia os três campos e fica pronta para o próximo animal.

- **Dados que se repetem:** fazenda, pasto, lote, nascimento, sexo, raça, categoria e origem são preenchidos uma vez (só a fazenda é obrigatória) e valem para todos os próximos animais, mesmo depois de reabrir o programa. O que está valendo aparece no botão de baixo; clique nele para mudar.
- **Brinco fora do estoque:** se o brinco não está cadastrado, ele é cadastrado na hora e a tela avisa.
- **Brinco que não pode ser usado:** um brinco que consta como vendido, perdido, etc. é recusado, com o motivo.
- **Animal que só tem o chip** (perfil criado num manejo): o número e a marca digitados completam o mesmo animal, sem criar outro.
- **Marca de fogo repetida:** é recusada. O número de fogo aponta para um animal só.
- **Nascimento ou idade:** aceita `15/03/2025`, `03/2025`, `2025`, `8 meses` ou `2 anos`. A idade vira o mês de nascimento.
- **Brinco que já está num animal:** a tela avisa em qual animal e não cria outro.
- **Apagar:** `Cmd+Z` apaga o último animal gravado; para apagar outro, clique nele e em **Apagar este animal**. Os brincos voltam ao que eram. Só vale para animais gravados agora e que ainda não têm outros eventos.

| Tecla | O que faz |
|---|---|
| Enter (comum ou do teclado numérico) | segue para o próximo campo, ou grava |
| ↑ e ↓, no campo do número | trocam a cor do brinco numerado |
| Cmd+Z | apaga o último animal gravado |
| Esc | limpa os três campos |

### Transferir

Escolha a **fazenda de destino** (e o pasto, se quiser) uma vez. Depois, cada animal lido com o bastão é transferido. Sem bastão, digite o chip, o número do brinco ou a marca de fogo e dê Enter.

- Animal que já está no destino: a tela avisa e nada muda.
- Número que serve para mais de um animal (a mesma numeração em cores diferentes): a tela pede o chip, ou a transferência pela tela Animais.
- `Cmd+Z` desfaz a última transferência. Só a última de cada animal pode ser desfeita.

### Contagem (balanço do rebanho)

![Tela Contagem](imagens/contagem.png)

Serve para contar o gado, por exemplo no balanço de fim de ano. É a conferência do estoque, só que de animais.

1. Escolha a **fazenda** e o **lote** (ou "fazenda inteira"). Se quiser, clique em **Pôr nome e responsável**.
2. Clique em **Começar contagem**. A tela mostra quantos animais são esperados ali.
3. **Passe o bastão nos animais.** Não é preciso tocar no computador. Sem bastão, digite o chip, o número do brinco ou a marca de fogo e dê Enter.
4. Clique em **Finalizar**. Se ainda faltar animal, o programa pede confirmação.

O placar, à direita, mostra os contados e os esperados. O número do animal lido aparece bem grande, com a categoria, a idade, a marca e o lote embaixo. Cada leitura responde com uma cor e um som:

| Resposta | Significado |
|---|---|
| **Contado** (verde) | o animal está onde deveria |
| **De outro lote** (amarelo) | é da fazenda, mas consta em outro lote |
| **De outra fazenda** (amarelo) | consta em outra fazenda |
| **Chip sem animal** (vermelho) | o chip lido não está em nenhum animal |
| **Já contado** (amarelo) | leitura repetida; não conta de novo |

Os três botões de baixo mudam a cada leitura e abrem as listas: **Contados**, **Faltando** e **De fora**.

- **Trazer os de fora para cá** (na lista **De fora**): os animais lidos que constavam em outra fazenda ou outro lote passam a constar aqui. Os de outra fazenda são transferidos, com registro no histórico, e passam a valer como contados.
- **Trocar brinco:** troca o brinco de um animal sem fechar a contagem. **Voltar à contagem** continua de onde parou.
- **Apagar:** `Cmd+Z` apaga a última leitura; para apagar outra, clique nela.
- **Observações:** podem ser alteradas durante a contagem, em **••• → Observações…**. Fazenda, lote, nome e responsável ficam travados até finalizar.
- **Se o programa fechar no meio:** cada leitura já está gravada. Ao voltar à tela, a contagem continua de onde parou. Só pode haver uma contagem em andamento.
- **Ao finalizar:** quem faltou e os totais ficam gravados. O resultado de uma contagem antiga não muda quando o rebanho mudar depois. O botão **Ver relatório** emite o **relatório da contagem**, com os faltantes, os de fora e os contados.
- **Contagens anteriores** (no botão •••): lista as contagens feitas e emite de novo o relatório de qualquer uma.

Só entram na conta dos esperados os animais que já foram identificados no módulo Rebanho. Um animal que nunca foi cadastrado aparece como "chip sem animal".

### Trocar brinco

![Trocar brinco](imagens/trocar.png)

Para o brinco perdido ou estragado, fora de um manejo.

1. Ache o animal: digite a **marca de fogo** ou o **número do brinco**, ou passe o bastão se o brinco ainda lê.
2. Escolha **Perdido** ou **Estragado**.
3. Passe o bastão no brinco novo. Se ele não tem chip, digite o número e a cor.

O perfil e o histórico continuam os mesmos, e a troca fica no histórico e na lista a lançar no Fertili. **Desfazer** traz o brinco antigo de volta.

### Animais

A lista do rebanho, com busca (chip, número, marca de fogo, raça, lote, pasto) e filtro por fazenda. Um clique abre a ficha. Dá para marcar vários animais e transferi-los, ou completar categoria, sexo, idade e raça de todos de uma vez, e exportar a lista para planilha.

Com esta tela ou a de Fazendas aberta, ler um chip abre a ficha do animal.

### Fazendas

Fica em **••• → Fazendas**, na tela Animais. Cadastro das fazendas (nome, município, observação) e quantos animais cada uma tem.

### Ficha do animal

À esquerda, os dados, que podem ser corrigidos. À direita, quatro abas: **Linha do tempo**, **Manejos**, **Fazendas por onde passou** e **Brincos**.

- **Pai, mãe, registro e mais:** abre peso ao nascer, desmame, número de partos, chifre, pai, mãe, RGN, RGD, categoria de registro e SISBOV. São dados de escritório: ficam só no computador e não vão para o celular.
- **Dar baixa…:** morte, venda ou desaparecimento, com data e motivo. O animal sai do rebanho e das contagens, e o histórico continua. **Voltar ao rebanho** desfaz.

## 4. O que muda no módulo Estoque

Um brinco aplicado tem a situação `aplicado` no cadastro. Enquanto ele estiver num animal:

- os modos **Entrada** e **Saída** não mexem nele: a leitura responde "está num animal do rebanho";
- ele não pode ser **excluído** do cadastro;
- a ficha do brinco, a importação de planilha e a janela dos lidos fora do estoque **não mudam a situação** dele (o resto da ficha pode ser alterado);
- na **Conferência**, ele não é esperado no estoque.

Só o módulo Rebanho põe e tira a situação `aplicado` (`Banco.salvar_brinco(..., pelo_rebanho=True)`).

## 5. Banco de dados

As tabelas novas ficam no mesmo arquivo do estoque.

| Tabela | Conteúdo |
|---|---|
| `fazendas` | nome (único), município, observação |
| `animais` | marca de fogo, nome, sexo, raça, categoria, nascimento, pelagem, origem, fazenda atual, pasto, lote, situação, observação |
| `animal_brincos` | quais brincos o animal tem ou já teve; o atual é o que tem `retirado_em` vazio |
| `eventos_animal` | a linha do tempo: data, tipo, descrição, fazenda de origem e de destino, pasto |
| `contagens` | cada contagem: nome, fazenda, lote, responsável, observações, início, fim e os totais |
| `contagem_itens` | o que foi lido em cada contagem e, ao finalizar, quem faltou |

**Atualização de um banco antigo.** Um banco da versão 1 ganha essas tabelas ao ser aberto pela versão 2. Antes disso, o programa guarda uma cópia dele ao lado, uma única vez: `inventario.db.antes-do-rebanho`.

**Integridade.** A verificação que já existia passou a conferir também:

- brinco marcado como aplicado que não está em nenhum animal;
- brinco que está num animal mas não consta como aplicado;
- brinco ligado a mais de um animal ao mesmo tempo;
- vínculo ou evento de um animal que não existe;
- animal sem fazenda, ou numa fazenda que não existe;
- animal cuja fazenda atual não bate com o último movimento do histórico;
- leitura de contagem ligada a uma contagem que não existe, contagem de uma fazenda que não existe, e mais de uma contagem em andamento.

## 6. O que ainda não existe

Planejado para as próximas fases:

| Fase | O que entra |
|---|---|
| 2 | conexão com a balança (a pesagem digitada já existe: [MANEJO.md](MANEJO.md)) |
| 3 | relatórios do rebanho por fazenda, importação de planilha |
| 4 | ligar a cria à mãe pelo perfil; hoje o parto guarda o número da cria como texto |
