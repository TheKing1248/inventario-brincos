"""Inventário de Brincos: leitura de brincos RFID com bastão BLE, estoque em SQLite e telas em HTML numa janela própria.

Organização do pacote:
    caminhos.py       onde ficam banco, configuração e log (pasta dados/)
    configuracao.py   preferências do usuário (config.json)
    registro.py       log de tudo que acontece (base do modo debug)
    estoque.py        regras de negócio do módulo Estoque: modos Entrada / Saída / Conferência
    rebanho.py        regras de negócio do módulo Rebanho: animais, fazendas, linha do tempo
    bastao/           comunicação com o bastão (protocolo e Bluetooth LE)
    armazenamento/    banco SQLite (esquema, consultas, backup) e planilhas CSV
    interface/        o que as telas mostram e pedem; a aparência fica em interface/web/
"""

VERSAO = "2.1.0"
