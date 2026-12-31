"""O sinal em degraus e o que as telas mostram do bastão e da balança."""

import asyncio
import types
import unittest

from inventario import sinal
from inventario.balanca import conexao_ble


class Degraus(unittest.TestCase):
    """Os mesmos números do SignalTest do aplicativo."""

    def test_limites(self):
        self.assertEqual([sinal.degrau(d) for d in (-40, -67, -68, -80, -81)], ["forte", "forte", "bom", "bom", "fraco"])

    def test_nao_fica_pulando_no_limite(self):
        for dbm, antes, depois in ((-70, "forte", "forte"), (-71, "forte", "bom"), (-65, "bom", "bom"), (-64, "bom", "forte"), (-83, "bom", "bom"),
                                   (-84, "bom", "fraco"), (-78, "fraco", "fraco"), (-77, "fraco", "bom"), (-95, "forte", "fraco")):
            self.assertEqual(sinal.degrau(dbm, antes), depois, (dbm, antes))


class Medicao(unittest.TestCase):
    def medir(self, valores):
        vistos, valores = [], iter(valores)

        async def get_rssi():
            v = next(valores, None)
            if v is None:
                raise RuntimeError("desconectou")
            return v
        antes, sinal.INTERVALO_S = sinal.INTERVALO_S, 0
        try:
            asyncio.run(sinal.acompanhar(types.SimpleNamespace(_backend=types.SimpleNamespace(get_rssi=get_rssi)), vistos.append))
        finally:
            sinal.INTERVALO_S = antes
        return vistos

    def test_so_avisa_quando_muda_e_a_falha_nao_escapa(self):
        self.assertEqual(self.medir([-50, -52, -90, -91]), ["forte", "fraco"])

    def test_sistema_que_nao_mede(self):
        asyncio.run(sinal.acompanhar(types.SimpleNamespace(_backend=object()), self.fail))


class BateriaDaBalanca(unittest.TestCase):
    def test_le_e_ignora_valor_impossivel(self):
        class Fila(list):
            put = list.append
        fila, valores = Fila(), iter([b"\x53", b"\x00", b"\xff", b""])

        class Cliente:
            async def read_gatt_char(self, _):
                v = next(valores, None)
                if v is None:
                    raise RuntimeError("fim")
                return v
        antes, conexao_ble.INTERVALO_BATERIA_S = conexao_ble.INTERVALO_BATERIA_S, 0
        try:
            asyncio.run(conexao_ble.BalancaBLE(fila)._acompanhar_bateria(Cliente(), None))
        finally:
            conexao_ble.INTERVALO_BATERIA_S = antes
        self.assertEqual(fila, [("sobre_balanca", {"bateria": 83}), ("registro_balanca", "bateria: fim")])


if __name__ == "__main__":
    unittest.main()
