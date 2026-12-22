# Data e hora do bastão

**Situação em 22/12/2026: em investigação. O comando que acerta a data e a hora ainda não é conhecido.** Nenhum comando foi enviado ao bastão.

## O que se sabe

- O dono do bastão acerta a hora por um aplicativo Android do fabricante, cujo nome começa com "CT".
- O candidato mais provável, ainda não confirmado, é o [CT Data Helper](https://play.google.com/store/apps/details?id=com.junfeng.wandevice.wandevice) (`com.junfeng.wandevice.wandevice`), da Cronos-Tech, feito para os leitores CT-002 e CT-003.
- O [manual do CT-003](https://manuals.plus/cronos-tech/ct-003-low-frequency-microchips-handheld-reader-manual) cita o nome Bluetooth "RFID Uart", parecido com o `RFID_UART` deste bastão, e registros gravados com data e hora. Ele não explica como acertar o relógio.
- A característica FFE1, por onde chegam as leituras, também aceita escrita (veja [Protocolo do bastão](PROTOCOLO_DO_BASTAO.md)). A hipótese é que o comando vá por ela.

## Próximos passos

1. Obter o APK. A [loja da Tencent](https://sj.qq.com/appdetail/com.junfeng.wandevice.wandevice) informa, para a versão 1.2.9, 17.350.825 bytes e MD5 `8A7CA352C4B788708ED06868B1890034`, o que permite conferir o arquivo.
2. Localizar no aplicativo a parte que monta e envia a data e a hora.
3. Se o código estiver protegido, gravar o Bluetooth do celular (registro HCI do Android) enquanto o aplicativo acerta a hora.
4. Testar no bastão real só com a autorização do dono, pois ele pode guardar leituras únicas.
