# Integração com o aplicativo do celular

O aplicativo Android ([app-bastao](https://github.com/TheKing1248/app-bastao)) é a extensão deste programa no campo: lê os chips, mostra de que animal são e faz a contagem do rebanho, com o mesmo bastão.

## Como usar

**Levar o rebanho:** abra o **•••** e toque em **Levar o rebanho para o celular…**. Mande o arquivo por WhatsApp, e-mail ou Drive. No celular, toque em **Contagem → Receber do computador**.

**Trazer do celular:** lá, toque em **Enviar ao computador** e mande por Bluetooth, WhatsApp, e-mail ou Drive. Aqui, abra o **•••** e toque em **Trazer do celular…**.

A planilha `.csv` da versão 0.3 do aplicativo continua aceita, também em **Importar de uma planilha…**.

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

Os dois são JSON, com `formato` e `versao`. Um arquivo de outra versão é recusado.

| Arquivo | `formato` | Conteúdo |
|---|---|---|
| Ida | `rebanho-para-o-celular` | `fazendas` e `animais`, de todas as situações |
| Volta | `celular-para-o-computador` | `leituras` e `contagens`, com os `itens` de cada uma |

O [documento técnico do app](https://github.com/TheKing1248/app-bastao/blob/main/docs/DOCUMENTO_TECNICO.md) tem um exemplo de cada um, campo por campo. Mudou um campo? Mude os dois programas e os dois documentos.

O código fica em `inventario/armazenamento/celular.py`, e os testes em `testes/test_celular.py`.
