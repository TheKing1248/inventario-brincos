# Venda de gado e balança

![Animal pesado e gravado na venda](imagens/venda.png)

## 1. Como vender

1. Em **Manejo com gado → Vender**, clique em **Começar venda**. Diga o comprador, a fazenda e o preço. O preço pode ficar para depois.
2. Clique em **Balança**, no alto, depois em **Conectar**, e escolha a S3, ou ligue-a no cabo USB. O peso dela aparece no mesmo lugar.
3. Com o animal na balança, passe o bastão. A tela fica **verde** com o peso, e o animal já está na venda.
4. Se a balança ainda não firmou, a tela fica **azul** ("Falta o peso") e o peso entra sozinho quando firmar. Também dá para digitá-lo.
5. No fim, **Finalizar**. Todos saem do rebanho como vendidos, de uma vez, e o **romaneio** fica pronto para imprimir.

Clicar num animal da fita permite **pesar de novo** ou **tirar da venda**. Clicar na faixa com os totais muda comprador, preço, data e documento. Em **•••** estão as vendas feitas, que podem ser vistas, exportadas para planilha ou **reabertas** para corrigir.

## Só pesar, sem brinco nem número

![Só pesar](imagens/pesar.png)

1. Em **Manejo com gado → Só pesar**, clique em **Começar pesagem**. O nome é opcional.
2. Suba o animal. O peso firme vira o **animal 1**; depois que a balança esvaziar, o próximo vira o 2. Sem balança, digite o peso e tecle Enter.
3. **Finalizar** guarda a pesagem. **Pesagens feitas** mostra todas, inclusive as que vieram do celular.

Nenhum animal é criado no cadastro, e um brinco lido nessa tela não é gravado. Para pesar com brinco, use o **Manejo**.

O botão **Balança**, no alto de todas as telas, conecta a S3 e mostra a situação, o peso, a bateria (se ela informar), o sinal e o registro. Ligada por ele, a balança continua ligada ao mudar de tela.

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

O botão da balança fica embaixo, em **Vender** e no **Manejo** com pesagem. O bastão e a balança ficam ligados ao mesmo tempo. Com os dois caminhos ligados, vale o cabo.

**O primeiro peso** de uma balança nova não é gravado sozinho: o botão fica amarelo com o peso, e você clica nele se for o do visor. Isso pega uma balança em libras.

**Pelo Bluetooth**, o programa só escuta, e nunca manda um comando. O formato do peso não é público, então ele aprende:

1. Trabalhe normalmente, digitando o peso do visor.
2. Depois de três animais com pesos a 5 kg ou mais um do outro, se uma regra explicar o que você digitou, ele mostra os pesos que bateram e pergunta se o peso pode entrar sozinho.
3. Com o seu sim, a regra fica guardada para aquela balança. **Voltar a digitar o peso**, no menu do botão, a esquece.

Uma regra diz o canal, o jeito de escrever, a posição e o divisor. Se mais de uma serve, todas ficam, e onde elas discordam não há peso. Como a regra não diz se o peso está firme, firme é não mudar mais que 1 kg por 2 segundos. Se ele não aprender, **••• → Registro da balança → Salvar cópia…** guarda tudo o que ela mandou.

**Pelo cabo USB**, ela aparece como uma porta serial (9600 bps, 8N1). O programa pergunta `{RW}` e ela responde:

| Resposta | Significado |
|---|---|
| `[402.5]` | peso firme |
| `[U402.5]` | ainda balançando |

A resposta não diz a unidade: **a balança tem de estar em kg**. A porta do bastão é reconhecida e nunca recebe nada.

### O que está confirmado e o que falta

- **De código aberto, testado por outros numa S3:** o comando e as respostas acima (componente ACBrBAL, do Projeto ACBr, no Windows).
- **Dos fabricantes e de outros programas:** a S3 tem Bluetooth de baixa energia sempre ligado e manda só o peso, sem o número do brinco.
- **Não confirmado:** se o Mac reconhece a balança sem instalar nada; o formato do peso no Bluetooth, que não achamos em fonte pública. Pode ser que a S3 só mande o peso depois de travado, ou peça pareamento.
- **Nada aqui foi testado com a balança de verdade.** Os testes usam uma simulada.

## 4. No código

| Arquivo | O que faz |
|---|---|
| `inventario/venda.py` | regras da venda |
| `inventario/preco.py` | a conta do preço |
| `inventario/balanca/protocolo.py` | o que a balança manda e quando um peso vale |
| `inventario/balanca/aprendiz.py` | descobre o formato pelos pesos digitados (igual a `ScaleLearner.kt`, no app) |
| `inventario/balanca/conexao_usb.py`, `portas.py` | a conversa pelo cabo |
| `inventario/balanca/conexao_ble.py` | a escuta pelo Bluetooth |
| `inventario/interface/balanca.py` | junta os dois caminhos e decide se o peso pode entrar sozinho |
| `inventario/interface/paginas/venda.py` | a página |

Tabelas `vendas` e `venda_animais` (esquema 6). A venda feita no celular chega pela sincronização: ver [INTEGRACAO_COM_O_CELULAR.md](INTEGRACAO_COM_O_CELULAR.md).
