# Protocolo do bastão leitor

## O aparelho

| Item | Valor |
|---|---|
| Aparência | bastão pequeno, branco com azul |
| Nome no Bluetooth | `RFID_UART` |
| Módulo Bluetooth | MUYU MY-BT102 (firmware 109a, software 2.0.7) |
| Conexão | Bluetooth Low Energy (BLE), sem pareamento |
| Serviço | `0000ffe0-0000-1000-8000-00805f9b34fb` (FFE0) |
| Característica de dados | `0000ffe1-0000-1000-8000-00805f9b34fb` (FFE1): notify, write, read |
| Padrão dos brincos | ISO 11784/11785, 134,2 kHz (FDX-B e HDX) |

O módulo funciona como uma "porta serial sem fio" (UART sobre BLE): o que o leitor mandaria por cabo serial chega como notificações na característica FFE1.

### Modos de Bluetooth do bastão

O bastão permite escolher entre três modos de Bluetooth (informado pelo dono do aparelho em 22/12/2026): **BLE**, **SPP** e **HID** (teclado). Este programa usa o modo **BLE**; deixe o bastão nele.

## Como foi descoberto

Não havia documentação. O protocolo foi investigado com a ferramenta `ferramentas/diagnostico_ble.py`:

1. **`scan`:** listou os aparelhos BLE por perto, com nome, endereço, intensidade do sinal (RSSI), serviços anunciados e dados do fabricante. O bastão apareceu como `RFID_UART`.
2. **`explorar ENDERECO segundos`:** conectou, listou todos os serviços e características com as propriedades de cada um e leu as que permitem leitura (assim surgiram o fabricante e as versões do módulo). Depois ativou notificação em **todas** as que notificam e ficou registrando tudo o que chegava enquanto brincos eram lidos.
3. **Resultado:** cada leitura gera uma linha de texto na característica FFE1. Sete brincos lidos deram sete linhas no formato abaixo.

> O macOS só permite Bluetooth a processos de um app com permissão. Por isso o diagnóstico (e o programa) roda pelo Terminal, por arquivos `.command`. Iniciado de outra forma, o processo é encerrado pelo sistema ao tentar usar o Bluetooth (código de saída 134).

## Formato de uma leitura

```
UFDXB    901 025000195597*BBC5\r
│└─┬─┘    └┬┘ └────┬─────┘ └┬─┘
│  │       │       │        └── código de verificação (4 caracteres hexadecimais)
│  │       │       └── número do animal (12 dígitos)
│  │       └── código do país ou fabricante (3 dígitos; 901 = faixa de teste/fabricante)
│  └── tipo do chip: FDXB ou HDX
└── prefixo
```

- A linha termina com `\r` e pode chegar dividida em mais de uma notificação. O programa junta os pedaços até o terminador.
- O **código de verificação** depois do `*` não pôde ser identificado (não é um CRC comum sobre o texto). Ele é sempre igual para o mesmo brinco. O programa o descarta e valida o número pelo formato (15 dígitos).
- O número salvo no banco é a junção país + animal, sem espaço: `901025000195597`. Na tela ele aparece como `901 025000195597`.

## Como o programa interpreta (`inventario/bastao/protocolo.py`)

- `extrair_tag(texto)`:
  - corta tudo a partir do `*`;
  - procura `3 dígitos + separador opcional + 12 dígitos`, sem dígitos colados antes ou depois;
  - aceita também o formato de 16 dígitos com o país em 4 dígitos (`0982 000123456789`), usado por outros leitores.
- `extrair_tipo(texto)` reconhece `FDX-B`, `FDX-A`, `HDX` e `EM4xxx`.
- `parece_bastao(nome)` reconhece pelo nome os bastões mais comuns na busca: rfid, uart, eid, fdx, hdx, reader, stick, allflex, tru-test, xrs, gallagher, agrident, datamars.

## Conexão por cabo USB (em investigação, 22/12/2026)

O bastão é genérico, sem marca nem modelo. A tela dele mostra algo como "LF RFID Reader", versão 4.55 (texto lido em voz alta, ainda não conferido por foto).

Com ele no cabo, o Mac detectou um conversor USB-serial. **Muito provavelmente é o bastão**, por ser o único aparelho serial ligado, mas falta confirmar desligando o cabo e vendo se a porta some.

| Item | Valor |
|---|---|
| Produto informado pelo USB | `USB Serial` (sem fabricante nem número de série) |
| VID/PID | `0x1a86` / `0x7523` (conversor CH340, da WCH) |
| Porta no macOS | `/dev/cu.usbserial-120` (o número pode mudar) |
| Driver | `AppleUSBCHCOM`, do próprio macOS |
| Aparece como disco? | não |
| Aparece como teclado? | nenhum teclado/HID atribuível a ele foi encontrado |

A verificação foi só de consulta (`system_profiler`, `ioreg`, `diskutil`, `ls /dev`): a porta não foi aberta e nada foi enviado ao bastão.

Ainda não se sabe a velocidade da porta, se as leituras saem pelo cabo no mesmo formato do Bluetooth, nem se as leituras guardadas podem ser descarregadas. Abrir a porta pode acionar os sinais DTR/RTS, que reiniciam alguns aparelhos; por isso, salve antes as leituras que só existam no bastão.

## Suportando outro bastão

1. Rode `ferramentas/diagnostico_ble.py scan` e depois `explorar ENDERECO 60` pelo Terminal, lendo alguns brincos.
2. Veja em `dados/diagnostico.log` qual característica notifica e o formato do texto.
3. Ajuste `UUID_SERVICO`/`UUID_DADOS` e, se preciso, as expressões de `extrair_tag`. Se o UUID for desconhecido, o programa já tenta todas as características que notificam.
4. Adicione exemplos reais em `testes/test_protocolo.py`.
