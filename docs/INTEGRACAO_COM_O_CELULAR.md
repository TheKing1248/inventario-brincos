# Integração com o aplicativo do celular

O aplicativo Android ([app-bastao](https://github.com/TheKing1248/app-bastao)) é a extensão deste programa no campo: tem as mesmas tarefas (Entrada, Saída, Conferência, Brincos e Contagem) e usa o mesmo bastão.

## Como usar

**Sincronizar por Bluetooth:** no celular, toque em **••• → Sincronizar por Bluetooth**. Aqui, clique no **ícone do celular**, no alto à direita, e em **Sincronizar**. Confira se os 4 números são iguais nas duas telas, clique em **É este** e toque em **Permitir** no celular. Vem o que foi feito no campo e vai o rebanho já atualizado. O bastão pode continuar conectado.

**Levar por arquivo:** clique no **ícone do celular**, no alto à direita, e em **Levar arquivo**. **Mostrar o arquivo** abre a pasta dele. Mande o arquivo por WhatsApp, e-mail ou Drive. No celular, toque em **••• → Receber arquivo do computador**. Vão as fazendas, os animais e o estoque de brincos.

**Trazer por arquivo:** lá, toque em **••• → Enviar arquivo ao computador** e mande por Bluetooth, WhatsApp, e-mail ou Drive. Aqui, clique no **ícone do celular** e em **Trazer arquivo**.

**A cor da tela é a resposta:** verde, o arquivo foi conferido e entrou; amarelo, entrou, mas alguma leitura não mudou o que está aqui ou tinha erro; vermelho, o arquivo foi recusado e nada mudou.

![Tela Celular](imagens/celular.png)

A planilha `.csv` que o aplicativo gera é só para o Excel. Este programa a recusa, porque ela não tem verificação.

## O que a importação faz

**Este banco é o principal.** O celular manda o que foi feito no campo, e este programa aplica as regras dele e decide o que muda.

- **Entrada, Saída e Conferência:** cada leitura passa pelas regras de `estoque.py`, na ordem em que foi feita no campo.
- **A situação do brinco mudou aqui depois da leitura no campo?** Vale o que está aqui. Corrigir só a ficha (lote, descrição) não conta como mudança de situação. A tela fica amarela e diz quantas leituras não mudaram nada.
- **Cada sessão do celular** aparece em **Sessões anteriores**, como "Celular: …", com as datas do campo. A sessão aberta aqui não é afetada.
- **Informações extras:** campo vazio no celular nunca apaga o que está aqui. Com valores diferentes, vale o mais recente.
- **Relógio do celular adiantado:** uma data no futuro conta como a hora da importação.
- **Importar de novo não duplica nada.** A sessão é reconhecida pelo modo e pelo início.
- **O código de verificação é conferido outra vez.** Linha que não confere é ignorada e contada no aviso.
- **Cópia antes:** o banco é copiado para a pasta `antes_do_celular`, ao lado dele. Ficam as 10 últimas cópias.
- **É tudo ou nada:** se der erro no meio, nada é gravado.

### Contagens

- A contagem finalizada aparece em **Contagens anteriores**, com o resultado e a lista de quem faltou do dia em que foi feita. Cada animal que passou ganha a contagem no histórico.
- O animal é achado pelo brinco ou pela marca de fogo. O número interno só desempata uma marca repetida.
- **Contagem começada do zero no campo:** a fazenda e os animais que o celular cadastrou são cadastrados aqui. Se um deles não puder entrar, por exemplo porque o brinco consta como vendido, só ele fica de fora.
- Um arquivo com mais de 20 MB é recusado antes de ser lido: não é do aplicativo.
- Se a fazenda da contagem não existe aqui e não foi criada no campo, nada é importado, e o aviso diz qual é.
- A mesma contagem não entra duas vezes: é reconhecida por nome e início.

## Formato dos arquivos

Os dois são JSON, com o mesmo envelope. O conteúdo vai dentro dele como texto:

```json
{"formato": "rebanho-para-o-celular", "versao": 3, "sha256": "…", "conteudo": "{\"fazendas\": …}"}
```

| Arquivo | `formato` | Conteúdo |
|---|---|---|
| Ida | `rebanho-para-o-celular` | `fazendas`, `animais` e `brincos`, de todas as situações; `sessoes_recebidas` e `contagens_recebidas`, para o celular saber o que já chegou |
| Volta | `celular-para-o-computador` | `sessoes`, com as `leituras` de cada uma; `cadastros`, com as informações extras; `contagens`, com os `itens` |

### Verificação

`sha256` é o SHA-256 de `formato`, `versao` e `conteudo`, separados por quebra de linha, em UTF-8. Ele funciona como o dígito verificador do arquivo inteiro: se uma letra mudar no caminho, a conta não bate.

- Quem recebe confere o formato, a versão e a conta, nesta ordem, antes de ler o conteúdo. Se algo não bater, **nada é gravado**, e o aviso pede para enviar de novo.
- Cada leitura leva também a linha original do bastão, com o código dele (CRC-16), que é conferido outra vez aqui.
- O conteúdo vai como texto para a conta não depender de espaços ou da ordem dos campos.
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

1. Computador: `{"op":"ola","protocolo":1,"versao":3,"codigo":"4821"}`. Celular, depois do toque: `{"op":"permitido"}`.
2. Computador: `{"op":"trazer"}`. Celular: `{"op":"inicio","bytes":N}` e os dados.
3. O computador grava e só então responde `{"op":"recebido","sha256":"…"}`, com o SHA-256 do envelope.
4. Computador: `{"op":"inicio","bytes":N}` e os dados do rebanho. O celular grava e responde `recebido`, com o SHA-256 dele.

A qualquer momento, `{"op":"recusado","motivo":"…"}` encerra a troca; o motivo já vem pronto para a tela.

- Pedaço fora de ordem, sobra, queda ou 20 segundos sem dados: a troca para, e o que estava chegando não é gravado. A espera por Permitir é de 2 minutos, e a da gravação no celular, de 1 minuto.
- Se cair depois do passo 3, o que veio do campo já entrou. Sincronizar de novo não duplica.
- Os 4 números evitam ligar no celular errado. **Não são senha**: vão abertos no anúncio. O programa também não cifra o conteúdo.

O [documento técnico do app](https://github.com/TheKing1248/app-bastao/blob/main/docs/DOCUMENTO_TECNICO.md) tem um exemplo de cada um, campo por campo. Mudou um campo? Aumente a `versao` e mude juntos os dois programas e os dois documentos.

O código fica em `inventario/armazenamento/celular.py`, e os testes em `testes/test_celular.py`.
