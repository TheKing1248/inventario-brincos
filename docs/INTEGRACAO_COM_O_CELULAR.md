# Integração com o aplicativo do celular

O aplicativo Android ([app-bastao](https://github.com/TheKing1248/app-bastao)) é a extensão deste programa no campo: lê os chips, mostra de que animal são e faz a contagem do rebanho, com o mesmo bastão.

## Como usar

**Levar o rebanho:** clique no **ícone do celular**, no alto à direita, e em **Levar o rebanho**. **Mostrar o arquivo** abre a pasta dele. Mande o arquivo por WhatsApp, e-mail ou Drive. No celular, toque em **Contagem → Receber do computador**.

**Trazer do celular:** lá, toque em **Enviar ao computador** e mande por Bluetooth, WhatsApp, e-mail ou Drive. Aqui, clique no **ícone do celular** e em **Trazer do celular**.

**A cor da tela é a resposta:** verde, o arquivo foi conferido e entrou; amarelo, entrou, mas alguma linha tinha erro e ficou de fora; vermelho, o arquivo foi recusado e nada mudou.

![Tela Celular](imagens/celular.png)

A planilha `.csv` que o aplicativo gera é só para o Excel. Este programa a recusa, porque ela não tem verificação.

## O que a importação faz

- **Brinco novo** entra no estoque, com número visual, descrição, lote, local e observação.
- **Brinco já cadastrado** é completado. A situação dele (vendido, morto, aplicado…) não muda.
- **Campo vazio no celular nunca apaga** o que está aqui.
- **Valores diferentes dos dois lados:** vale o mais recente.
- **Brinco lido em mais de um lote:** fica com os dados da leitura mais recente.
- **Leituras:** cada lote do celular vira uma sessão de Entrada já finalizada, "Celular: nome do lote", com as datas em que o celular leu. Ela aparece em **Sessões anteriores**.
- **Importar de novo não duplica nada.** A leitura é reconhecida pelo chip, pela data e pela linha original do bastão.
- **O código de verificação é conferido outra vez.** Linha que não confere é ignorada e contada no aviso.
- **É tudo ou nada:** se der erro no meio, nada é gravado.

### Contagens

- A contagem finalizada aparece em **Contagens anteriores**, com o resultado e a lista de quem faltou do dia em que foi feita. Cada animal que passou ganha a contagem no histórico.
- O animal é achado pelo brinco ou pela marca de fogo. O número interno só desempata uma marca repetida.
- Se a fazenda da contagem não existe aqui, nada é importado, e o aviso diz qual é.
- A mesma contagem não entra duas vezes: é reconhecida por nome, fazenda, lote e início.

## Formato dos arquivos

Os dois são JSON, com o mesmo envelope. O conteúdo vai dentro dele como texto:

```json
{"formato": "rebanho-para-o-celular", "versao": 2, "sha256": "0eda766d…", "conteudo": "{\"fazendas\": …}"}
```

| Arquivo | `formato` | Conteúdo |
|---|---|---|
| Ida | `rebanho-para-o-celular` | `fazendas` e `animais`, de todas as situações |
| Volta | `celular-para-o-computador` | `leituras` e `contagens`, com os `itens` de cada uma |

### Verificação

`sha256` é o SHA-256 de `formato`, `versao` e `conteudo`, separados por quebra de linha, em UTF-8. Ele funciona como o dígito verificador do arquivo inteiro: se uma letra mudar no caminho, a conta não bate.

- Quem recebe confere o formato, a versão e a conta, nesta ordem, antes de ler o conteúdo. Se algo não bater, **nada é gravado**, e o aviso pede para enviar de novo.
- Cada leitura leva também a linha original do bastão, com o código dele (CRC-16), que é conferido outra vez aqui.
- O conteúdo vai como texto para a conta não depender de espaços ou da ordem dos campos.
- Arquivos das versões 0.3 a 0.6 do aplicativo não têm essa conta e são recusados, com o aviso de atualizar o aplicativo. Os dados continuam no celular.
- A conta detecta erro, e não falsificação: quem alterar o arquivo de propósito pode refazê-la.

Os testes dos dois programas usam o mesmo exemplo: formato `teste`, versão 2 e conteúdo `{"nome":"São João"}` dão `0eda766d4c5dc8d2ce0b37d520dc82d2820b419c65c1559107637ba0842a7fff`.

O [documento técnico do app](https://github.com/TheKing1248/app-bastao/blob/main/docs/DOCUMENTO_TECNICO.md) tem um exemplo de cada um, campo por campo. Mudou um campo? Aumente a `versao` e mude juntos os dois programas e os dois documentos.

O código fica em `inventario/armazenamento/celular.py`, e os testes em `testes/test_celular.py`.
