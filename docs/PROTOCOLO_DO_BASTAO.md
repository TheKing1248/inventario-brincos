# Protocolo do bastão leitor

## O aparelho

| Item | Valor |
|---|---|
| Marca e modelo | PecFort CT, informado pelo dono; o fabricante parece ser a Cronos-Tech, modelo CT-002 (ver abaixo) |
| Aparência | bastão pequeno, branco com azul |
| Nome no Bluetooth | `RFID_UART` |
| Módulo Bluetooth | MUYU MY-BT102 (firmware 109a, software 2.0.7) |
| Conexão | Bluetooth Low Energy (BLE), sem pareamento |
| Serviço | `0000ffe0-0000-1000-8000-00805f9b34fb` (FFE0) |
| Característica de dados | `0000ffe1-0000-1000-8000-00805f9b34fb` (FFE1): notify, write, read |
| Padrão dos brincos | ISO 11784/11785, 134,2 kHz (FDX-B e HDX) |

O módulo funciona como uma "porta serial sem fio" (UART sobre BLE): o que o leitor mandaria por cabo serial chega como notificações na característica FFE1.

### Marca e modelo

Todos os testes com bastão de verdade foram feitos em um só aparelho, azul e branco. O dono o chama de **PecFort CT** (dito por voz em 22/12/2026; a grafia veio da pesquisa abaixo).

| O que se sabe | De onde vem |
|---|---|
| A PecFort tem bastões "CT" e "CT002" | [lista de leitores do Fertili](https://fertili.com.br/docs/leitor-de-brinco) |
| O CT Data Helper, usado com este bastão, é da Cronos-Tech e cita os leitores CT-002 e CT-003 | [Google Play](https://play.google.com/store/apps/details?id=com.junfeng.wandevice.wandevice) |
| O CT-002 é um bastão e aparece no Bluetooth como "RFID Uart"; este aparece como `RFID_UART` | [manual do CT-002](https://manuals.plus/cronos-tech/ct-002-low-frequency-microchips-stick-reader-manual) |

**Ainda não confirmado:** que o aparelho seja exatamente o CT-002. O manual fala em 19200 bps no cabo, e este bastão respondeu a 115200. Falta uma foto da etiqueta.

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
- O **código de verificação** depois do `*` é um CRC-16 (identificado em 22/12/2026): polinômio `0x1021`, valor inicial `0x1D0F`, sem inversão de bits e sem XOR final (variante CRC-16/AUG-CCITT). Ele cobre a linha do `U` até o `*`, inclusive. A fórmula acertou os três brincos diferentes disponíveis. O programa refaz a conta em cada leitura e recusa a linha se o código não bater, estiver incompleto ou faltar.

  ```python
  def crc_bastao(texto):  # crc_bastao("UFDXB    901 025000195597*") == 0xBBC5
      crc = 0x1D0F
      for byte in texto.encode("ascii"):
          crc ^= byte << 8
          for _ in range(8):
              crc = ((crc << 1) ^ 0x1021 if crc & 0x8000 else crc << 1) & 0xFFFF
      return crc
  ```
- O número salvo no banco é a junção país + animal, sem espaço: `901025000195597`. Na tela ele aparece como `901 025000195597`.

## Como o programa interpreta (`inventario/bastao/protocolo.py`)

- `problema_da_linha(texto)` confere o código de verificação. Uma linha com `*` só vale se o CRC bater. Uma linha que começa como as deste bastão (`UFDX…`, `UHDX…`) e chega sem `*` foi cortada, e também é recusada. Linhas de outros bastões, que não mandam código, passam sem conferência.
- `extrair_tag(texto)`:
  - corta tudo a partir do `*`;
  - procura `3 dígitos + separador opcional + 12 dígitos`, sem dígitos colados antes ou depois;
  - aceita também o formato de 16 dígitos com o país em 4 dígitos (`0982 000123456789`), usado por outros leitores.
- `extrair_tipo(texto)` reconhece `FDX-B`, `FDX-A`, `HDX` e `EM4xxx`.
- `parece_bastao(nome)` reconhece pelo nome os bastões mais comuns na busca: rfid, uart, eid, fdx, hdx, reader, stick, allflex, tru-test, xrs, gallagher, agrident, datamars.

## Conexão por cabo USB

**O bastão também envia as leituras pelo cabo**, testado em 22/12/2026 com o aparelho real. O programa lê pelo cabo e por Bluetooth, ao mesmo tempo (`inventario/bastao/conexao_usb.py`).

A tela do bastão mostra algo como "LF RFID Reader", versão 4.55 (texto lido em voz alta, ainda não conferido por foto).

| Item | Valor |
|---|---|
| Tipo de conexão | porta serial USB (não aparece como disco nem como teclado) |
| Velocidade | 115200 baud; a porta foi aberta em 8N1, sem controle de fluxo |
| VID/PID | `0x1a86` / `0x7523` (conversor CH340, da WCH) |
| Produto informado pelo USB | `USB Serial` (sem fabricante nem número de série) |
| Porta no macOS | `/dev/cu.usbserial-120` no teste (o número pode mudar) |
| Driver | `AppleUSBCHCOM`, do próprio macOS |
| Porta nos outros sistemas | `COM3`, `COM4`… no Windows (driver CH340); `/dev/ttyUSB0`… no Linux. Ainda não testado com o bastão real |

Cada leitura chega no mesmo formato do Bluetooth, seguida de uma linha `ERROR`:

```
UFDXB    901 025000195597*BBC5\r\r\nERROR\r\n
```

- As leituras chegaram legíveis apesar do `ERROR`. Hipótese, não confirmada: é a resposta do módulo Bluetooth interno, ligado à mesma linha serial.
- Para ler pelo cabo: use o texto até o primeiro `\r` e ignore linhas vazias e a linha `ERROR`.

**Como foi testado:** a porta foi aberta uma vez, só para leitura, por 6 minutos, sem enviar nenhum byte. Chegaram três linhas legíveis, de dois brincos, a 115200. Antes delas vieram 3 bytes ilegíveis a 9600, provavelmente uma leitura captada na velocidade errada.

**Ainda não se sabe** se o bastão guarda leituras antigas nem como descarregá-las. Nenhuma apareceu sozinha durante a escuta.

## Suportando outro bastão

1. Rode `ferramentas/diagnostico_ble.py scan` e depois `explorar ENDERECO 60` pelo Terminal, lendo alguns brincos.
2. Veja em `dados/diagnostico.log` qual característica notifica e o formato do texto.
3. Se o bastão usar `*` com outro tipo de código, ajuste `problema_da_linha`; do jeito que está, essas leituras seriam recusadas.
4. Ajuste `UUID_SERVICO`/`UUID_DADOS` e, se preciso, as expressões de `extrair_tag`. Se o UUID for desconhecido, o programa já tenta todas as características que notificam.
5. Adicione exemplos reais em `testes/test_protocolo.py`.
