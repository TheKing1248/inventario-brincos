# Data, hora e outros comandos do bastão

**Situação em 22/12/2026: o comando que acerta a data e a hora foi encontrado no código do CT Data Helper 1.3.2.** Ele ainda não foi testado no bastão real, e nenhum comando foi enviado ao bastão.

## Como foi descoberto

O dono do bastão confirmou que acerta a hora pelo [CT Data Helper](https://play.google.com/store/apps/details?id=com.junfeng.wandevice.wandevice) (`com.junfeng.wandevice.wandevice`) e forneceu o arquivo da versão 1.3.2, baixado do APKPure. O arquivo só foi lido, sem instalar nem executar. A assinatura digital dele não foi verificada.

O aplicativo é feito em Flutter. O código compilado foi desmontado, e os comandos abaixo são todos os pontos em que ele escreve no bastão por Bluetooth. O aplicativo reconhece o nome `RFID_UART` e usa o serviço FFE0 com a característica FFE1, os mesmos deste bastão (veja [Protocolo do bastão](PROTOCOLO_DO_BASTAO.md)).

## Formato das mensagens

`0A FF TAMANHO COMANDO [dados] CONFERÊNCIA`

- **TAMANHO**: quantidade de bytes depois dele, incluindo a conferência.
- **CONFERÊNCIA**: complemento de dois da soma de todos os bytes anteriores, só o byte baixo: `(-soma) & 0xFF`.

## Data e hora

`0A FF 08 20 AA MM DD hh mm ss CONFERÊNCIA`

O ano vai com dois dígitos (`ano % 100`). Os valores são binários comuns, não BCD, e a hora é a local do celular. Exemplo para 22/12/2026 às 14:30:00: `0A FF 08 20 1A 0C 16 0E 1E 00 67`.

O aplicativo mostra "sucesso" um segundo depois de enviar, sem olhar a resposta do bastão. Por isso a mensagem na tela dele não prova que o relógio mudou.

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

O comando `23` também grava dois ajustes como zero, de função ainda desconhecida. Leia a configuração com o `24` antes de usá-lo.

Não há comando para baixar as leituras guardadas. O envio parte do menu do bastão.

## Simulador

`ferramentas/simulador_bastao.py` faz o Mac se apresentar como `RFID_UART` e registra tudo o que o aplicativo envia, sem envolver o bastão real. As respostas dele foram deduzidas do modo como o aplicativo as interpreta. A lógica tem testes automáticos; a parte de Bluetooth ainda precisa ser testada em um Mac.

```
.venv/bin/python ferramentas/simulador_bastao.py registro.txt
```

Desligue o bastão de verdade e feche o programa Inventário antes, para o celular não conectar no aparelho errado.

## Próximos passos

1. Rodar o simulador no Mac e comparar o que o aplicativo envia com a tabela acima.
2. Com autorização do dono, testar no bastão real primeiro os comandos que só consultam, e depois a data e a hora.
3. Não testar o `42` enquanto houver leituras que não foram copiadas.
