"""Preferências do usuário, guardadas em config.json.

Chaves usadas:
    endereco, nome          bastão escolhido
    som, pedir_cadastro     opções da barra superior
    debug                   modo debug ligado
    modo                    entrada | saida | conferencia
    entrada_lote, entrada_local, motivo_saida
    pasta_backup, backup_auto, ultimo_backup
    relatorio_sessao_auto, relatorio_geral_auto, abrir_relatorio, pasta_relatorios
    mostrar_inicio, conectar_auto           tela inicial
    rapido_tipo, rapido_cor, rapido_lote, rapido_local      última escolha no cadastro rápido
    modulo                  estoque | rebanho: o módulo que estava na tela
    rebanho_fazenda, rebanho_pasto, rebanho_lote, rebanho_sexo, rebanho_raca, rebanho_categoria,
    rebanho_origem, rebanho_nascimento, rebanho_cor, rebanho_pedir_marca    tela de identificar animais
"""

import json
import logging
import os

from inventario.arquivos import gravar_json_atomico

log = logging.getLogger("inventario.app")


class Configuracao(dict):
    def __init__(self, caminho):
        super().__init__()
        self.caminho = caminho
        if not os.path.exists(caminho):
            return
        try:
            with open(caminho, encoding="utf-8") as f:
                dados = json.load(f)
            if not isinstance(dados, dict):
                raise ValueError("o conteúdo não é um objeto JSON")
            self.update(dados)
        except (OSError, ValueError) as e:
            # guarda o arquivo ruim para análise e segue com as opções padrão
            copia = caminho + ".ilegivel"
            log.error("Configuração ilegível (%s); usando padrões. Cópia do arquivo em %s", e, copia)
            try:
                os.replace(caminho, copia)
            except OSError:
                pass

    def salvar(self):
        gravar_json_atomico(self.caminho, dict(self))
        log.debug("Configuração salva: %s", dict(self))
