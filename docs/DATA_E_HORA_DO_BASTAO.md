# Data, hora e outros comandos do bastão

**Situação em 22/12/2026: o comando que acerta a data e a hora está confirmado.** Ele foi encontrado no código do CT Data Helper 1.3.2 e visto em uma gravação do Bluetooth entre o aplicativo e o bastão real, que respondeu sem erro. O programa do computador envia os comandos `20`, `22` e `25` ao conectar por Bluetooth; isso foi testado com o bastão simulado e ainda falta testar com o real.

## Como foi descoberto

O dono do bastão confirmou que acerta a hora pelo [CT Data Helper](https://play.google.com/store/apps/details?id=com.junfeng.wandevice.wandevice) (`com.junfeng.wandevice.wandevice`) e forneceu o arquivo da versão 1.3.2, baixado do APKPure. O arquivo só foi lido, sem instalar nem executar. A assinatura digital dele não foi verificada.

O aplicativo é feito em Flutter. O código compilado foi desmontado, e os comandos abaixo vêm de todos os pontos em que ele escreve no bastão por Bluetooth. O aplicativo reconhece o nome `RFID_UART` e usa o serviço FFE0 com a característica FFE1, os mesmos deste bastão (veja [Protocolo do bastão](PROTOCOLO_DO_BASTAO.md)).

Depois, o dono gravou no Android (registro HCI) uma conexão com o bastão real, com acerto da hora e leitura de um brinco. A gravação confirmou os comandos `20`, `22`, `24`, `25`, `29` e `40`. Ela tem dados pessoais e não está no repositório.

## Formato das mensagens

`0A FF TAMANHO COMANDO [dados] CONFERÊNCIA`

- **TAMANHO**: quantidade de bytes depois dele, incluindo a conferência.
- **CONFERÊNCIA**: complemento de dois da soma de todos os bytes anteriores, só o byte baixo: `(-soma) & 0xFF`.

As respostas do bastão têm outro início e **não repetem o código do comando**, então é preciso esperar cada resposta antes de enviar o próximo:

`0B 00 TAMANHO [dados] CONFERÊNCIA`

| Resposta a | Dados recebidos | Significado |
|---|---|---|
| `20` | `00` | aceito (dedução: `00` = sem erro) |
| `22` | `00 04 37` | versão 4.55 (`37` hexadecimal = 55), igual à da tela do bastão |
| `24` | `00 00 04 01 14 00 00` | configuração; significado dos campos ainda não confirmado |
| `25` | `00 64` | bateria em 100% (`64` hexadecimal = 100) |
| `29` | `00` + 4 bytes | número de identificação |
| `40` | `00` + 4 bytes | quantidade de leituras guardadas, byte mais alto primeiro (o aplicativo lê só os 2 últimos) |

O bastão levou cerca de 0,1 segundo para responder a cada comando.

O aplicativo também usa um segundo formato, curto, logo ao conectar: `FE 00 FE 01`, respondido com `80` (pronto), e `FE 00 0E FE 01`, respondido com `8E 02 64` (bateria em 100%).

## Leitura com temperatura

A linha de leitura pode trazer a temperatura depois do número: `UFDXB    900 000000000000 35.0*CCCC` (número fictício). O código de verificação cobre a temperatura também. O programa do computador guarda e mostra essa temperatura.

## Data e hora

`0A FF 08 20 AA MM DD hh mm ss CONFERÊNCIA`

O ano vai com dois dígitos (`ano % 100`). Os valores são binários comuns, não BCD, e a hora é a local do celular. Exemplo para 22/12/2026 às 14:30:00: `0A FF 08 20 1A 0C 16 0E 1E 00 67`.

O aplicativo mostra "sucesso" um segundo depois de enviar, sem olhar a resposta do bastão. Por isso a mensagem na tela dele não prova que o relógio mudou. Na gravação, o bastão respondeu `0B 00 02 00 F3`.

## Comandos

| Código | Função | Mensagem | Altera o bastão |
|---|---|---|---|
| `20` | acertar data e hora | ver acima | relógio |
| `22` | ler versão | `0A FF 02 22 D3` | não |
| `23` | leitura automática e bipe ligados | `0A FF 06 23 00 00 01 01 CC` | configuração |
| `23` | só bipe ligado | `0A FF 06 23 00 00 00 01 CD` | configuração |
| `23` | os dois desligados | `0A FF 06 23 00 00 00 00 CE` | configuração |
| `24` | ler configuração | `0A FF 02 24 D1` | não |
| `25` | ler bateria | `0A FF 02 25 D0` | não |
| `29` | ler identificação | `0A FF 02 29 CC` | não |
| `40` | contar leituras guardadas | `0A FF 02 40 B5` | não |
| `42` | **apagar a memória** | `0A FF 02 42 B3` | **apaga as leituras** |
| `90` | ler um brinco agora | `0A FF 02 90 65` | pode guardar a leitura |

**Cuidado com o `23`.** Ele grava quatro valores, e não se sabe a que campos da configuração lida pelo `24` eles correspondem. Se a ordem for a mesma, ele troca o terceiro campo, que neste bastão vale `04`, por `00` ou `01`. Não use sem entender esse campo.

O aplicativo não tem comando de atualização de firmware, modo de fábrica nem senha.

Não há comando para baixar as leituras guardadas. O envio parte do menu do bastão.

## Simulador

`ferramentas/simulador_bastao.py` faz o Mac se apresentar como `RFID_UART` e registra tudo o que o aplicativo envia, sem envolver o bastão real. As respostas seguem a gravação do bastão real. No teste de 22/12/2026, em um Mac, ele ficou visível, mas o celular não conseguiu conectar; a causa não foi descoberta.

```
.venv/bin/python ferramentas/simulador_bastao.py registro.txt
```

Desligue o bastão de verdade e feche o programa Inventário antes, para o celular não conectar no aparelho errado.

## Próximos passos

1. Feito em 22/12/2026: o programa do computador acertou a hora do bastão real e leu a bateria. Falta comparar com o visor do bastão.
2. Fazer o mesmo no aplicativo do celular.
3. O programa já oferece o `42`, com confirmação, mas a resposta do bastão real a ele não é conhecida. Não testar enquanto houver leituras que não foram copiadas.
