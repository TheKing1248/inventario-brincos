# Perfil do animal e manejos

O brinco com chip, o brinco numerado e a marca de fogo apontam para **um animal só**: o perfil. Nele ficam a categoria, o sexo, a idade e tudo o que foi feito, com a data. No final, tudo sai num pacote para outro sistema.

![Telas de manejo](imagens/manejo.png)

## 1. Lançar um manejo

1. Em **Manejo**, toque no que vai ser feito e preencha o que a tela pede.

| Manejo | O que informar |
|---|---|
| **IATF** | dias das etapas (já vem 0, 8, 10) e o dia do D0. Produto e dose são opcionais |
| **Remédio** | o remédio. Dose e motivo são opcionais |
| **Vacina** | a vacina. Dose é opcional |
| **Cura** | o que foi curado: umbigo, bicheira, casco. Produto é opcional |
| **Outro** | o nome: castração, desmama |

2. **Passe o bastão** nos animais. Cada um é gravado na hora. Sem chip, digite o número do brinco ou a marca de fogo.
3. **Finalizar.**

| Cor | Significado |
|---|---|
| Verde | gravado. "Animal novo, perfil criado" quer dizer que o chip não estava em nenhum animal |
| Amarelo | já tinha passado e nada mudou; ou foi gravado, mas não passou no D0 da IATF |
| Vermelho | não gravado, com o motivo |

- **Data anterior:** mude a data para lançar o que já foi feito. Data futura é recusada.
- **Engano:** `Cmd+Z` tira o último animal. Para tirar outro, clique nele.
- **Continuar depois:** **••• → Manejos feitos**, clique no manejo e em **Continuar este manejo**. Se o programa fechar no meio, ele continua de onde parou.

## 2. IATF

Cada etapa é lançada no dia em que é feita. Depois do D0, a IATF aparece na tela Manejo com a próxima etapa e a data prevista ("D8 em 30/12").

- O placar mostra quantos passaram e quantos eram esperados. **Faltando** abre a lista de quem passou no D0 e ainda não passou nesta etapa.
- A mesma etapa pode ser feita em mais de um dia: a conta soma tudo.
- Animal cadastrado como macho é recusado.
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
| `manejos` | tipo, produto, dose, motivo, observação, data; na IATF, qual protocolo e qual etapa |
| `manejo_animais` | os animais de cada manejo, com o evento na linha do tempo |

`iatf` e `manejos` têm uma `chave` própria, igual em qualquer aparelho, para a troca com o celular. A verificação de integridade confere se cada manejo está na linha do tempo do animal.

**Atualização.** Um banco da versão anterior ganha as três tabelas ao ser aberto; nenhuma tabela existente muda. Antes, uma cópia fica ao lado: `inventario.db.antes-do-manejo`.

## 5. Levar para outro sistema

Em **Animais → ••• → Exportar perfis e manejos…** sai um `.zip`:

| Arquivo | Conteúdo |
|---|---|
| `animais.csv` | um perfil por linha |
| `manejos.csv` | um manejo de um animal por linha |
| `iatf.csv` | uma linha por animal e IATF, com a data de cada etapa em colunas |
| `SHA256SUMS.txt` | código de verificação de cada planilha |

As planilhas se ligam pela coluna `animal` e trazem também chip, brinco e marca de fogo. O pacote é relido e conferido ao salvar. 
**Fertili 360.** É o sistema de destino. Pelo [guia dele](https://fertili.com.br/docs/importar-rebanho), ele importa por planilha os bovinos (número de controle, categoria, raça, sexo, datas) e manejos antigos, como pesagem, diagnóstico e inseminação, nesta ordem: áreas, lotes, bovinos, manejos. O **número de controle** liga tudo. As colunas exatas só aparecem dentro do sistema, então a planilha no formato dele depende de um exemplo exportado de lá. O guia não cita remédios nem as etapas D0 e D8.

## 6. O que ainda não existe

- Lançar manejo no celular. Este programa já recebe os manejos dele ([formato](INTEGRACAO_COM_O_CELULAR.md)); falta a tela no aplicativo.
- Planilha no formato do Fertili 360.
- Diagnóstico de gestação, pesagem e carência do remédio.
