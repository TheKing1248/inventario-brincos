# Integração com o aplicativo do celular

O aplicativo Android ([app-bastao](https://github.com/TheKing1248/app-bastao)) é a extensão deste programa no campo: tem as mesmas tarefas (Entrada, Saída, Conferência, Brincos e Contagem) e usa o mesmo bastão.

## Como usar

**Sincronizar por Bluetooth:** no celular, toque em **••• → Sincronizar por Bluetooth**. Aqui, clique no **ícone do celular**, no alto à direita, e em **Sincronizar**. Confira se os 4 números são iguais nas duas telas, clique em **É este** e toque em **Permitir** no celular. Vem o que foi feito no campo e vai o rebanho já atualizado. O bastão pode continuar conectado.

**Levar por arquivo:** clique no **ícone do celular**, no alto à direita, e em **Levar arquivo**. **Mostrar o arquivo** abre a pasta dele. Mande o arquivo por WhatsApp, e-mail ou Drive. No celular, toque em **••• → Receber arquivo do computador**. Vão as fazendas, os animais e o estoque de brincos.

**Trazer por arquivo:** lá, toque em **••• → Enviar arquivo ao computador** e mande por Bluetooth, WhatsApp, e-mail ou Drive. Aqui, clique no **ícone do celular** e em **Trazer arquivo**.

**A cor da tela é a resposta:** verde, o arquivo foi conferido e entrou; amarelo, entrou, mas há diferenças para escolher, ou alguma leitura não mudou o que está aqui ou tinha erro; vermelho, o arquivo foi recusado e nada mudou.

![Tela Celular](imagens/celular.png)

A planilha `.csv` que o aplicativo gera é só para o Excel. Este programa a recusa, porque ela não tem verificação.

## O que a importação faz

**Este banco é o principal.** O celular manda o que foi feito no campo, e este programa aplica as regras dele e decide o que muda.

- **Entrada, Saída e Conferência:** cada leitura passa pelas regras de `estoque.py`, na ordem em que foi feita no campo.
- **A situação do brinco mudou aqui depois da leitura no campo?** A tela pergunta qual manter, e até lá vale o que está aqui. Corrigir só a ficha (lote, descrição) não conta como mudança de situação.
- **Cada sessão do celular** aparece em **Sessões anteriores**, como "Celular: …", com as datas do campo. A sessão aberta aqui não é afetada.
- **Informações extras:** campo vazio no celular nunca apaga o que está aqui. O que só mudou no celular entra direto; o que mudou nos dois lados vira pergunta.
- **Relógio do celular adiantado:** uma data no futuro conta como a hora da importação.
- **Importar de novo não duplica nada.** A sessão é reconhecida pelo modo e pelo início.
- **O código de verificação é conferido outra vez.** Linha que não confere é ignorada e contada no aviso.
- **Cópia antes:** o banco é copiado para a pasta `antes_do_celular`, ao lado dele. Ficam as 10 últimas cópias.
- **É tudo ou nada:** se der erro no meio, nada é gravado.

### Escolher o que manter

![Diferenças](imagens/diferencas.png)

Uma pergunta por vez, com o valor e a data de cada lado. Só há pergunta quando **os dois lados mudaram** desde a última troca:

| O que aconteceu | O que o programa faz |
|---|---|
| O valor daqui é o que o celular tinha recebido, ou o que ele mesmo mandou antes | grava o do celular |
| O valor daqui já é igual ao do celular, ou o do celular está vazio | nada |
| O valor daqui está vazio | grava o do celular |
| Os dois mudaram, e estão diferentes | guarda a diferença e pergunta |
| O do celular deveria entrar, mas as regras daqui não aceitam | guarda a diferença e pergunta, para o que foi escrito não se perder |
| Entrada ou saída de um brinco cuja situação mudou aqui depois da leitura, ou que aqui saiu por outro motivo | guarda a diferença e pergunta |

- Enquanto não há escolha, vale o que está aqui. A troca não espera: o que não diverge entra na hora.
- Escolher o do celular passa pelas regras de sempre. Se elas não aceitam (uma marca de fogo que já é de outro animal, por exemplo), nada muda e a pergunta continua.
- O escolhido chega ao celular na próxima sincronização.
- As diferenças e as escolhas ficam na tabela `divergencias`, com as datas. Uma edição mais nova sobre o mesmo campo toma o lugar da pergunta anterior.
- Não viram pergunta, e só são contadas na tela: brinco que está num animal, saída de brinco que não está no cadastro e manejo de fêmea em animal que consta como macho.

### Contagens

- A contagem finalizada aparece em **Contagens anteriores**, com o resultado e a lista de quem faltou do dia em que foi feita. Cada animal que passou ganha a contagem no histórico.
- O animal é achado pelo brinco ou pela marca de fogo. O número interno só desempata uma marca repetida.
- **Contagem começada do zero no campo:** a fazenda e os animais que o celular cadastrou são cadastrados aqui. Se um deles não puder entrar, por exemplo porque o brinco consta como vendido, só ele fica de fora.
- Um manejo apagado neste programa não volta do celular.
- Um arquivo com mais de 20 MB é recusado antes de ser lido: não é do aplicativo.
- Se a fazenda da contagem não existe aqui e não foi criada no campo, nada é importado, e o aviso diz qual é.
- A mesma contagem não entra duas vezes: é reconhecida por nome e início.

## Formato dos arquivos

Os dois são JSON, com o mesmo envelope. O conteúdo vai dentro dele como texto:

```json
{"formato": "rebanho-para-o-celular", "versao": 7, "sha256": "…", "conteudo": "{\"fazendas\": …}"}
```

| Arquivo | `formato` | Conteúdo |
|---|---|---|
| Ida | `rebanho-para-o-celular` | `edicoes_recebidas` e `divergencias`; `fazendas`, `animais` e `brincos`, de todas as situações; `sessoes_recebidas` e `contagens_recebidas`, para o celular saber o que já chegou; `iatfs`, `manejos_do_animal`, `manejos_recebidos` e `sugestoes`; `pontos` e `pontos_apagados`; `vendas_recebidas`; `manejos_feitos` |
| Volta | `celular-para-o-computador` | `sessoes`, com as `leituras` de cada uma; `cadastros`, com as informações extras; `contagens`, com os `itens`; `iatfs`, `manejos`, com os `animais`; `perfis`; `pontos`; `vendas` |

### Manejos e perfis (versão 4)

A versão 4 só acrescentou campos. O arquivo de volta da versão 3 continua aceito aqui; o de ida é sempre da 4. Datas: dia em `AAAA-MM-DD`, hora em `AAAA-MM-DD HH:MM:SS`. `chave`: 32 algarismos hexadecimais (UUID sem traços), criada por quem começou o manejo ou a IATF.

**Ida**

| Campo | Conteúdo |
|---|---|
| `animais[].nascimento` | `15/03/2025`, `03/2025` ou `2025` |
| `animais[].atualizado_em` | quando o perfil mudou aqui: o celular descarta a edição mais antiga que isso |
| `iatfs[]` | as que estão em andamento: `chave`, `nome`, `dias` (`[0, 8, 10]`), `d0` e `etapas`: `{"0": [números dos animais], "8": […]}` |
| `manejos_do_animal` | `{"número do animal": [{"data", "texto"}]}`, os 20 últimos |
| `manejos_recebidos` | as chaves de todos os manejos que estão aqui |
| `manejos_feitos` | opcional, sem mudar a versão do formato: os manejos finalizados que têm animal, para o Histórico do celular. Cada um: `chave`, `lote` (o que foi feito junto tem o mesmo), `tipo`, `titulo`, `produto`, `data`, `fazenda` e `animais`, uma lista de `[id do animal, valor]`. O celular troca a cópia inteira a cada arquivo. Um aplicativo anterior ignora o campo; um programa anterior não o manda, e o celular mostra só o que foi feito nele. |
| `sugestoes` | `produtos` por tipo, `doses`, `motivos`, `nomes`, `semens` e `inseminadores` já usados |

**Volta**

| Campo | Conteúdo |
|---|---|
| `iatfs[]` | `chave`, `nome`, `dias`, `d0`. Só é preciso mandar as que começaram no celular |
| `manejos[]` | `chave`, `tipo` (`iatf`, `remedio`, `vacina`, `cura`, `pesagem`, `diagnostico`, `outro`), `nome`, `produto`, `dose`, `motivo`, `semen` e `inseminador` (só na última etapa da IATF), `observacao`, `iatf` (a chave) e `dia` se for IATF, `fazenda`, `fazenda_nova`, `categoria` (dos animais sem perfil), `data`, `inicio`, `fim`, `animais` |
| `manejos[].animais[]` | `chip`, `visual`, `marca_fogo`, `animal`, `linha_do_bastao`, `feito_em` e, só na pesagem e no diagnóstico, `valor`: o peso em kg (`"402,5"`) ou `"Prenha"` / `"Vazia"`. Sem ele, o animal é ignorado |
| `perfis[]` | `chip`, `visual`, `marca_fogo`, `animal`, `categoria`, `sexo`, `nascimento`, `raca`, `alterado_em` |

Regras:

- só vai manejo finalizado, e o enviado não pode ser continuado no celular: a `chave` basta para reconhecê-lo;
- animal que não existe aqui ganha perfil, com a data do campo;
- animal que já passou na etapa, ou que aqui é macho, fica de fora da IATF e a tela mostra em amarelo;
- no perfil, campo vazio não apaga, e o que mudou nos dois lados vira pergunta. Categoria e sexo são uma pergunta só;
- manejo sem data, incompleto ou de IATF desconhecida recusa o arquivo inteiro.

O código fica em `inventario/armazenamento/celular_manejo.py`, e os testes em `testes/test_celular_manejo.py`.

### Listas, lote e troca de brinco (versão 5)

A versão 5 acrescentou dois tipos de manejo e as listas. Um programa da versão 4 recusaria esses tipos, por isso o número subiu. Aqui, os arquivos de volta das versões 3 e 4 continuam aceitos; o de ida é sempre da 5.

| Campo | Sentido | Conteúdo |
|---|---|---|
| `conjuntos[]` | ida e volta | `chave`, `nome` (pode ser vazio) e `itens`, cada um com `tipo` e `nome`, `produto`, `dose`, `motivo`; na IATF, `dia` e `dias`. Na volta, `apagado: true` apaga |
| `conjuntos_apagados` | ida | chaves das listas que o celular deve tirar |
| `manejos[].lote` | volta | a mesma chave em todos os manejos de um trabalho |
| `manejos[]` com `tipo: "lugar"` | volta | `nome` é o lote. Cada animal leva `lote_antes`, o que o celular tinha |
| `manejos[]` com `tipo: "troca"` | volta | `nome` é `chip` ou `número`, `motivo` é `Perdido` ou `Estragado`. No animal, `chip`, `visual` e `marca_fogo` são os de antes, `valor` é o brinco novo e `linha_do_bastao` é a leitura dele |

- Uma lista não é alterada: mudar é apagar e criar outra. Assim não há conflito entre os dois lados. A inválida é contada como linha com erro, sem recusar o arquivo.
- As trocas são aplicadas antes do resto do arquivo, porque depois delas o celular chama o animal pelo brinco novo.
- **Troca que não serve aqui** (o brinco já é de outro animal, ou o deste já mudou neste computador): vale o computador, a recusa fica no histórico do animal, e as leituras do brinco novo nesse arquivo continuam sendo dele.
- **Lote:** se o animal mudou de lote ou de fazenda aqui sem o celular saber, fica onde está, com o aviso no histórico.

### Mais registros (versão 6)

Os campos não mudaram: a versão 6 só acrescentou tipos, que um programa da versão 5 recusaria. Aqui, os arquivos de volta das versões 3 a 6 continuam aceitos; o de ida é sempre da 7.

`valor` com mais de uma parte vem separado por ` / `. A parte vazia no meio é `-`, e as vazias do fim não vão.

| `tipo` | `produto` | `valor` de cada animal |
|---|---|---|
| `diagnostico` | | `Prenha`, `Vazia` ou, desde a 6, `Prenha 60 dias` (1 a 300) |
| `parto` | | número da cria e da segunda cria: `12 / 13`. Sem nenhum, `Sem número` |
| `monta` | o touro | não tem |
| `escore`, `tonus` | | número de 1 a 5: `3,5` |
| `ovarios` | | esquerdo e direito, em texto: `CL / Liso`, `- / CL` |
| `muco` | | muco e marca de bastão, em texto |
| `genetica` | o procedimento | escore ou resultado, em texto |
| `ordenha` | | quilos de até três ordenhas, de 0 a 80: `8 / 6,5`. A primeira é obrigatória |

Texto tem no máximo 60 letras, sem `/`. Cio, aborto, castração e desmame são do tipo `outro`, com esse `nome`. Os dados de registro do perfil (pai, mãe, RGD e outros) e a baixa são feitos só no computador; a `situacao` do animal já ia na ida.

### Pontos da fazenda (versão 7)

```json
"pontos": [{"chave": "4669f88b17a34f3fb3ca5547aa393eb4", "tipo": "Cocho de água", "observacao": "Arrumar a boia",
            "fazenda": "Boa Vista", "latitude": -15.8005, "longitude": -47.8612, "precisao": 4.2,
            "marcado_em": "2026-12-29 08:00:00"}]
```

| Campo | Conteúdo |
|---|---|
| `chave` | 32 letras ou números, de 0 a 9 e de a a f, criada no celular. É ela que evita o ponto repetido |
| `tipo` | um dos tipos de `inventario/pontos.py` ou o que foi escrito, com até 40 letras |
| `observacao`, `fazenda` | podem faltar |
| `fazenda_nova` | na volta, `true` se a fazenda foi criada no campo |
| `latitude`, `longitude` | graus, WGS 84, negativos ao sul e a oeste |
| `precisao` | erro estimado pelo GPS, em metros |

Na ida, `pontos` traz todos os que estão aqui, e `pontos_apagados`, as chaves dos que o celular deve tirar. As regras estão em [PONTOS.md](PONTOS.md).

### Vendas (campo opcional da versão 7)

O número do formato não mudou: quem não conhece o campo troca o resto normalmente, e o celular guarda a venda até o computador dizer que a recebeu.

```json
"vendas": [{"chave": "7f1c…", "fazenda": "Modelo", "fazenda_nova": false, "fazenda_numero": 1, "comprador": "Frigorífico Exemplo",
  "documento": "", "preco": "arroba:32000:50", "data": "2026-12-30", "observacao": "",
  "inicio": "2026-12-30 08:00:00", "fim": "2026-12-30 09:10:00",
  "animais": [{"animal": 12, "chip": "901025000010100", "visual": "", "marca_fogo": "210", "kg": "402,5", "da_balanca": true,
               "passou_em": "2026-12-30 08:05:00", "linha_do_bastao": ""}]}]
```

- `preco`: `arroba:centavos:rendimento`, `kg:centavos`, `cabeca:centavos` ou vazio;
- `kg` com vírgula; vazio quando o animal foi sem peso;
- só vão as vendas finalizadas. O computador dá a baixa e responde em `vendas_recebidas`, com as chaves. As regras estão em [VENDA.md](VENDA.md).

### Pesagens sem número (31/12/2026, campo opcional na versão 7)

```json
"pesagens": [{"chave": "3b9e…", "nome": "Bezerros do pasto 3", "inicio": "2026-12-31 08:00:00", "fim": "2026-12-31 08:40:00",
  "pesos": [{"kg": "202,5", "pesado_em": "2026-12-31 08:05:00", "da_balanca": true}]}]
```

- só vão as pesagens finalizadas, com os pesos na ordem em que foram feitos. O computador guarda e responde em `pesagens_recebidas`, com as chaves;
- nenhum animal é criado nem alterado.

### Edições e diferenças (versão 4)

Cada item de `cadastros` e de `perfis` traz só os campos que mudaram no celular e mais:

| Campo | Conteúdo |
|---|---|
| `chave` | 32 algarismos hexadecimais, um por edição |
| `antes` | `{campo: valor que o celular tinha recebido daqui}` |
| `alterado_em` | quando mudou no celular |

No perfil, `chip`, `visual` e `marca_fogo` vão sempre, para achar o animal; `visual` e `marca_fogo` só são edição se estiverem em `antes`.

Na ida, `edicoes_recebidas` são as chaves que já chegaram, aplicadas ou à espera da escolha; o celular só apaga a edição quando a chave volta. A edição de um brinco ou animal que não existe aqui não entra na lista e continua no celular. `divergencias` é quantas faltam escolher. Sem `antes`, como no aplicativo 0.9, dois valores preenchidos e diferentes viram pergunta.

### Verificação

`sha256` é o SHA-256 de `formato`, `versao` e `conteudo`, separados por quebra de linha, em UTF-8. Ele funciona como o dígito verificador do arquivo inteiro: se uma letra mudar no caminho, a conta não bate.

- Quem recebe confere o formato, a versão e a conta, nesta ordem, antes de ler o conteúdo. Se algo não bater, **nada é gravado**, e o aviso pede para enviar de novo.
- Cada leitura leva também a linha original do bastão, com o código dele (CRC-16), que é conferido outra vez aqui.
- O conteúdo vai como texto para a conta não depender de espaços ou da ordem dos campos.
- `manejos_recebidos` inclui o manejo em que nenhum animal pôde entrar: mandar de novo daria no mesmo. Se todas as linhas dele chegaram com erro, ele não entra na lista, e o celular manda outra vez.
- Arquivos das versões 0.3 a 0.7 do aplicativo usam formatos anteriores e são recusados, com o aviso de atualizar o aplicativo. Os dados continuam no celular.
- A conta detecta erro, e não falsificação: quem alterar o arquivo de propósito pode refazê-la.

Os testes dos dois programas usam o mesmo exemplo: formato `teste`, versão 2 e conteúdo `{"nome":"São João"}` dão `0eda766d4c5dc8d2ce0b37d520dc82d2820b419c65c1559107637ba0842a7fff`.

### Bluetooth

Passa o mesmo arquivo, com o mesmo envelope e a mesma conferência, comprimido em gzip. O celular anuncia e serve (GATT); o computador procura e conecta, em `inventario/celular_bluetooth.py`.

| O quê | UUID |
|---|---|
| Serviço | `7b1e0001-5c3a-4f0e-9d52-6a1f0c8e2b10` |
| Controle: um JSON por mensagem, até 180 bytes | `7b1e0002-…` |
| Dados: posição (uint32, big-endian) e conteúdo, até 512 bytes no total | `7b1e0003-…` |

As duas características aceitam escrita com resposta e avisam (notify). O anúncio leva, em *service data*, os 4 números que aparecem no celular.

1. Computador: `{"op":"ola","protocolo":1,"versao":4,"codigo":"4821"}`. Celular, depois do toque: `{"op":"permitido"}`.
2. Computador: `{"op":"trazer"}`. Celular: `{"op":"inicio","bytes":N}` e os dados.
3. O computador grava e só então responde `{"op":"recebido","sha256":"…"}`, com o SHA-256 do envelope.
4. Computador: `{"op":"inicio","bytes":N}` e os dados do rebanho. O celular grava e responde `recebido`, com o SHA-256 dele.

A qualquer momento, `{"op":"recusado","motivo":"…"}` encerra a troca; o motivo já vem pronto para a tela.

- Pedaço fora de ordem, sobra, queda ou 20 segundos sem dados: a troca para, e o que estava chegando não é gravado. A espera por Permitir é de 2 minutos, e a da gravação no celular, de 1 minuto.
- Se cair depois do passo 3, o que veio do campo já entrou. Sincronizar de novo não duplica.
- Os 4 números evitam ligar no celular errado. **Não são senha**: vão abertos no anúncio. O programa também não cifra o conteúdo.

O [documento técnico do app](https://github.com/TheKing1248/app-bastao/blob/main/docs/DOCUMENTO_TECNICO.md) tem um exemplo de cada um, campo por campo. Mudou um campo? Aumente a `versao` e mude juntos os dois programas e os dois documentos.

O código fica em `inventario/armazenamento/celular.py`, e os testes em `testes/test_celular.py`.
