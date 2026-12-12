"""Inventário de Brincos: leitura de brincos RFID com bastão BLE, estoque em SQLite e interface Tkinter.

Organização do pacote:
    caminhos.py       onde ficam banco, configuração e log (pasta dados/)
    configuracao.py   preferências do usuário (config.json)
    registro.py       log de tudo que acontece (base do modo debug)
    estoque.py        regras de negócio do módulo Estoque: modos Entrada / Saída / Conferência
    rebanho.py        regras de negócio do módulo Rebanho: animais, fazendas, linha do tempo
    bastao/           comunicação com o bastão (protocolo e Bluetooth LE)
    armazenamento/    banco SQLite (esquema, consultas, backup) e planilhas CSV
    interface/        janela principal, abas e diálogos (Tkinter); interface/rebanho/ = telas do Rebanho
"""

VERSAO = "2.0.0"
