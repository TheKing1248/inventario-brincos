# Integração com o aplicativo do celular

O aplicativo Android ([app-bastao](https://github.com/TheKing1248/app-bastao)) lê os chips no curral, com o mesmo bastão, e gera um arquivo para este programa.

## Como usar

1. No celular, toque em **Enviar ao computador** e mande o arquivo por Bluetooth, WhatsApp, e-mail ou Drive.
2. Aqui, vá em **Brincos → ••• → Importar de uma planilha…** e escolha o arquivo `bastao-….csv`.

O programa reconhece o arquivo do celular sozinho, pelas colunas.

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

## Formato do arquivo

CSV em UTF-8 com BOM, separado por `;`, com uma linha por leitura:

```
chip;numero_visual;descricao;lote;local;observacao;lido_em;alterado_em;tipo_chip;codigo;linha_do_bastao
901025000195597;0123;Mimosa;Curral;Pasto 2;;2026-12-22 08:00:00;2026-12-22 08:03:10;FDXB;BBC5;UFDXB    901 025000195597*BBC5
```

As colunas `chip`, `lido_em`, `alterado_em` e `linha_do_bastao` identificam o arquivo. `numero_visual`, `descricao`, `local` e `observacao` só aparecem quando algum brinco as usa. `linha_do_bastao` vem vazia quando o número foi digitado.

O código fica em `inventario/armazenamento/celular.py`, e os testes em `testes/test_celular.py`. A descrição completa do lado do celular está no documento técnico do app.
