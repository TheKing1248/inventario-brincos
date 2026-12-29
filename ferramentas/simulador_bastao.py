"""Bastão simulado: o Mac se apresenta por Bluetooth como o bastão e registra o que recebe.

Serve para ver, sem risco para o bastão de verdade, o que o CT Data Helper envia ao acertar a data
e a hora, pedir a bateria, contar as leituras guardadas e assim por diante.

Os comandos foram lidos no código do CT Data Helper 1.3.2. As respostas seguem uma gravação do
Bluetooth entre o aplicativo e o bastão real (22/12/2026), exceto as dos comandos 0x23, 0x42 e 0x90,
que não aparecem nela.

Uso (no Mac, com o bastão de verdade desligado e o programa Inventário fechado):
    .venv/bin/python ferramentas/simulador_bastao.py [arquivo_de_registro]
Depois, conecte o aplicativo do celular ao RFID_UART. Ctrl+C encerra.
"""

import sys
from datetime import datetime

NOME = "RFID_UART"
SERVICO = "FFE0"
CARACTERISTICA = "FFE1"
BRINCO_FICTICIO = "UFDXB    999 000000000001*"

NOMES = {
    0x20: "acertar data e hora",
    0x22: "ler versão",
    0x23: "gravar configuração (leitura automática e bipe)",
    0x24: "ler configuração",
    0x25: "ler bateria",
    0x29: "ler identificação",
    0x40: "contar leituras guardadas",
    0x42: "APAGAR a memória",
    0x90: "ler um brinco agora",
}


def conferencia(dados):
    """Último byte do quadro: complemento de dois da soma dos anteriores."""
    return -sum(dados) & 0xFF


def quadro(comando, dados=b""):
    """Mensagem do aplicativo para o bastão."""
    corpo = bytes([0x0A, 0xFF, len(dados) + 2, comando]) + bytes(dados)
    return corpo + bytes([conferencia(corpo)])


def resposta_quadro(dados):
    """Mensagem do bastão para o aplicativo; ela não repete o código do comando."""
    corpo = bytes([0x0B, 0x00, len(dados) + 1]) + bytes(dados)
    return corpo + bytes([conferencia(corpo)])


def crc16(texto):
    """CRC-16 das linhas de leitura (polinômio 0x1021, início 0x1D0F)."""
    crc = 0x1D0F
    for byte in texto.encode("ascii"):
        crc ^= byte << 8
        for _ in range(8):
            crc = (crc << 1 ^ 0x1021 if crc & 0x8000 else crc << 1) & 0xFFFF
    return crc


def interpretar(pacote):
    """Devolve (comando, dados), ou levanta ValueError se o quadro não estiver íntegro."""
    if len(pacote) < 5 or pacote[:2] != b"\x0a\xff":
        raise ValueError("não começa com 0A FF")
    if pacote[2] != len(pacote) - 3:
        raise ValueError("tamanho não confere")
    if pacote[-1] != conferencia(pacote[:-1]):
        raise ValueError("byte de conferência errado")
    return pacote[3], pacote[4:-1]


class BastaoSimulado:
    """Estado e respostas do bastão, sem depender de Bluetooth."""

    # Segundo formato, mais curto, que o aplicativo também usa ao conectar.
    CURTAS = {
        b"\xfe\x00\xfe\x01": ("consulta curta: pronto?", b"\x80"),
        b"\xfe\x00\x0e\xfe\x01": ("consulta curta: bateria", b"\x8e\x02\x50"),
    }

    def __init__(self):
        self.hora = None
        self.configuracao = bytes.fromhex("00000401140000")
        self.guardadas = 3

    def receber(self, pacote):
        """Devolve (descrição do que chegou, resposta em bytes ou None)."""
        if pacote in self.CURTAS:
            return self.CURTAS[pacote]
        try:
            comando, dados = interpretar(pacote)
        except ValueError as erro:
            return f"desconhecido: {erro}", None
        nome = NOMES.get(comando, f"comando novo 0x{comando:02X}")
        if comando == 0x20:
            try:
                ano, *resto = dados
                self.hora = datetime(2000 + ano, *resto)
            except (TypeError, ValueError):
                return f"{nome}: data inválida", None
            return f"{nome}: {self.hora:%d/%m/%Y %H:%M:%S}", resposta_quadro(b"\x00")
        if comando == 0x23:
            self.configuracao = dados + self.configuracao[len(dados):]
            return f"{nome}: {dados.hex(' ')}", resposta_quadro(b"\x00")
        if comando == 0x42:
            self.guardadas = 0
            return nome, resposta_quadro(b"\x00")
        if comando == 0x90:
            linha = f"{BRINCO_FICTICIO}{crc16(BRINCO_FICTICIO):04X}\r"
            return nome, linha.encode("ascii")
        respostas = {
            0x22: b"\x00\x04\x37",
            0x24: self.configuracao,
            0x25: b"\x00\x50",                                    # 80%
            0x29: b"\x00\x00\x00\x00\x01",
            0x40: b"\x00" + self.guardadas.to_bytes(4, "big"),
        }
        if comando in respostas:
            return nome, resposta_quadro(respostas[comando])
        return nome, None


def executar(caminho=None):
    """Anuncia o bastão pelo Bluetooth do Mac até Ctrl+C."""
    import objc
    from CoreBluetooth import (
        CBUUID, CBAdvertisementDataLocalNameKey, CBAdvertisementDataServiceUUIDsKey,
        CBMutableCharacteristic, CBMutableService, CBPeripheralManager)
    from Foundation import NSData, NSObject
    from PyObjCTools import AppHelper

    LER, ESCREVER_SEM_RESPOSTA, ESCREVER, AVISAR = 0x02, 0x04, 0x08, 0x10
    PODE_LER, PODE_ESCREVER = 0x01, 0x02
    LIGADO, SUCESSO = 5, 0
    bastao = BastaoSimulado()

    def registrar(texto):
        linha = f"{datetime.now():%H:%M:%S.%f}"[:-3] + f"  {texto}"
        print(linha, flush=True)
        if caminho:
            with open(caminho, "a", encoding="utf-8") as arquivo:
                arquivo.write(linha + "\n")

    class Delegado(NSObject, protocols=[objc.protocolNamed("CBPeripheralManagerDelegate")]):
        def peripheralManagerDidUpdateState_(self, gerente):
            if gerente.state() != LIGADO:
                registrar(f"Bluetooth indisponível (estado {gerente.state()}); "
                          "confira se está ligado e se o Terminal tem permissão")
                return
            self.fila = []
            self.canal = CBMutableCharacteristic.alloc().initWithType_properties_value_permissions_(
                CBUUID.UUIDWithString_(CARACTERISTICA),
                LER | ESCREVER_SEM_RESPOSTA | ESCREVER | AVISAR, None, PODE_LER | PODE_ESCREVER)
            servico = CBMutableService.alloc().initWithType_primary_(
                CBUUID.UUIDWithString_(SERVICO), True)
            servico.setCharacteristics_([self.canal])
            gerente.addService_(servico)

        def peripheralManager_didAddService_error_(self, gerente, servico, erro):
            if erro:
                registrar(f"serviço recusado: {erro}")
                return
            gerente.startAdvertising_({
                CBAdvertisementDataLocalNameKey: NOME,
                CBAdvertisementDataServiceUUIDsKey: [CBUUID.UUIDWithString_(SERVICO)]})

        def peripheralManagerDidStartAdvertising_error_(self, gerente, erro):
            registrar(f"anúncio recusado: {erro}" if erro else f"visível como {NOME}")

        def peripheralManager_central_didSubscribeToCharacteristic_(self, gerente, central, canal):
            registrar("aplicativo conectado")

        def peripheralManager_central_didUnsubscribeFromCharacteristic_(self, gerente, central, canal):
            registrar("aplicativo desconectado")

        def peripheralManager_didReceiveReadRequest_(self, gerente, pedido):
            pedido.setValue_(NSData.data())
            gerente.respondToRequest_withResult_(pedido, SUCESSO)

        def peripheralManager_didReceiveWriteRequests_(self, gerente, pedidos):
            gerente.respondToRequest_withResult_(pedidos[0], SUCESSO)
            for pedido in pedidos:
                pacote = bytes(pedido.value())
                descricao, resposta = bastao.receber(pacote)
                registrar(f"RECEBEU {pacote.hex(' ').upper()}  ({descricao})")
                if resposta:
                    self.fila.extend(resposta[i:i + 20] for i in range(0, len(resposta), 20))
            self.enviarFila_(gerente)

        def peripheralManagerIsReadyToUpdateSubscribers_(self, gerente):
            self.enviarFila_(gerente)

        def enviarFila_(self, gerente):
            while self.fila:
                parte = self.fila[0]
                if not gerente.updateValue_forCharacteristic_onSubscribedCentrals_(
                        NSData.dataWithBytes_length_(parte, len(parte)), self.canal, None):
                    return                      # o macOS avisa quando houver espaço
                registrar(f"RESPONDEU {self.fila.pop(0).hex(' ').upper()}")

    delegado = Delegado.alloc().init()
    gerente = CBPeripheralManager.alloc().initWithDelegate_queue_(delegado, None)
    try:
        AppHelper.runConsoleEventLoop(installInterrupt=True)
    finally:
        gerente.stopAdvertising()


if __name__ == "__main__":
    executar(sys.argv[1] if len(sys.argv) > 1 else None)
