# Venda de gado e balança

![Animal pesado e gravado na venda](imagens/venda.png)

## 1. Como vender

1. Em **Manejo com gado → Vender**, clique em **Começar venda**. Diga o comprador, a fazenda e o preço. O preço pode ficar para depois.
2. Ligue a balança no cabo USB. O peso dela aparece embaixo, na tela.
3. Com o animal na balança, passe o bastão. A tela fica **verde** com o peso, e o animal já está na venda.
4. Se a balança ainda não firmou, a tela fica **azul** ("Falta o peso") e o peso entra sozinho quando firmar. Também dá para digitá-lo.
5. No fim, **Finalizar**. Todos saem do rebanho como vendidos, de uma vez, e o **romaneio** fica pronto para imprimir.

Clicar num animal da fita permite **pesar de novo** ou **tirar da venda**. Clicar na faixa com os totais muda comprador, preço, data e documento. Em **•••** estão as vendas feitas, que podem ser vistas, exportadas para planilha ou **reabertas** para corrigir.

## 2. Regras

- O animal entra na venda na leitura do brinco, mesmo sem peso. Ninguém se perde porque a balança falhou.
- **Um peso serve para um animal só.** Depois de gravado, o próximo peso só vale quando a balança cair abaixo de 20 kg.
- Para gravar, são precisas duas leituras firmes seguidas com até 2 kg de diferença.
- Ninguém sai do rebanho antes de **Finalizar**. Cancelar a venda não muda nenhum animal.
- Só há uma venda aberta por vez, e ela continua se o programa fechar.
- Animal que já foi vendido ou consta como morto não entra.
- Chip sem animal cria o perfil na hora. Se for tirado da venda, o perfil sai junto, desde que não tenha outro histórico.

### A conta

| Preço | Valor de cada animal |
|---|---|
| por arroba | peso vivo × rendimento ÷ 15 × preço |
| por kg vivo | peso vivo × preço |
| por cabeça | o preço |

O rendimento de carcaça começa em 50% e pode ir de 40 a 70%. O valor de cada animal é arredondado ao centavo e o total é a soma deles, para a lista sempre fechar.

## 3. A balança Datamars / Tru-Test S3

**Pelo cabo USB**, ela aparece como uma porta serial (9600 bps, 8N1). O programa pergunta `{RW}` e ela responde:

| Resposta | Significado |
|---|---|
| `[402.5]` | peso firme |
| `[U402.5]` | ainda balançando |

A resposta não diz a unidade: **a balança tem de estar em kg**. A porta do bastão é reconhecida e nunca recebe nada.

### O que está confirmado e o que falta

- **De código aberto, testado por outros numa S3:** o comando e as respostas acima (componente ACBrBAL, do Projeto ACBr, no Windows).
- **Dos fabricantes e de outros programas:** a S3 tem Bluetooth de baixa energia sempre ligado e manda só o peso, sem o número do brinco.
- **Não confirmado:** se o Mac reconhece a balança sem instalar nada; o formato do peso no Bluetooth, que está num manual a que não tivemos acesso.
- **Nada aqui foi testado com a balança de verdade.** Os testes usam uma simulada.

## 4. No código

| Arquivo | O que faz |
|---|---|
| `inventario/venda.py` | regras da venda |
| `inventario/preco.py` | a conta do preço |
| `inventario/balanca/protocolo.py` | o que a balança manda e quando um peso vale |
| `inventario/balanca/conexao_usb.py`, `portas.py` | a conversa pelo cabo |
| `inventario/interface/paginas/venda.py` | a página |

Tabelas `vendas` e `venda_animais` (esquema 6). A venda feita no celular chega pela sincronização: ver [INTEGRACAO_COM_O_CELULAR.md](INTEGRACAO_COM_O_CELULAR.md).
