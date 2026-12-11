"""Diagnóstico do bastão BLE.

  python ferramentas/diagnostico_ble.py scan                 -> lista aparelhos BLE próximos
  python ferramentas/diagnostico_ble.py explorar ENDERECO 90 -> conecta, lista serviços e mostra
                                                    tudo que o bastão enviar por 90 s
Tudo é gravado também em dados/diagnostico.log. Rode pelo app Terminal (permissão de Bluetooth).
"""

import asyncio
import os
import sys
import time

from bleak import BleakClient, BleakScanner

LOG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dados", "diagnostico.log")


def log(*partes):
    texto = " ".join(str(p) for p in partes)
    print(texto, flush=True)
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(texto + "\n")


async def scan():
    log(f"=== SCAN {time.strftime('%H:%M:%S')} ===")
    achados = await BleakScanner.discover(timeout=15, return_adv=True)
    for end, (d, adv) in sorted(achados.items(), key=lambda x: -x[1][1].rssi):
        log(f"{end} | nome={d.name!r} | local={adv.local_name!r} | rssi={adv.rssi} | "
            f"servicos={adv.service_uuids} | fabricante={ {k: v.hex() for k, v in adv.manufacturer_data.items()} }")
    log("=== FIM DO SCAN ===")


async def explorar(endereco, segundos):
    log(f"=== EXPLORAR {endereco} {time.strftime('%H:%M:%S')} ===")
    async with BleakClient(endereco, timeout=20) as cli:
        log("conectado:", cli.is_connected)
        notificaveis = []
        for s in cli.services:
            log(f"SERVICO {s.uuid} ({s.description})")
            for c in s.characteristics:
                log(f"   CARACT {c.uuid} props={c.properties} ({c.description})")
                if "read" in c.properties:
                    try:
                        v = await cli.read_gatt_char(c)
                        log(f"      valor: hex={v.hex()} txt={v!r}")
                    except Exception as e:
                        log(f"      (leitura falhou: {e})")
                if "notify" in c.properties or "indicate" in c.properties:
                    notificaveis.append(c)

        def handler(c):
            def _h(_, dados: bytearray):
                log(f"DADOS {c.uuid} | hex={dados.hex()} | txt={bytes(dados)!r}")
            return _h

        for c in notificaveis:
            try:
                await cli.start_notify(c, handler(c))
                log("inscrito em", c.uuid)
            except Exception as e:
                log("falha ao inscrever", c.uuid, e)
        log(f">>> LEIA ALGUNS BRINCOS AGORA ({segundos} s) <<<")
        await asyncio.sleep(segundos)
    log("=== FIM ===")


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "explorar":
        asyncio.run(explorar(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 90))
    else:
        asyncio.run(scan())
