"""A força do sinal Bluetooth de um aparelho conectado, em três degraus. Os limites são os mesmos do aplicativo do celular.

Quem mede é o computador: nada é enviado ao aparelho. Só o macOS deixa medir com a conexão aberta; nos outros
sistemas o sinal não aparece.
"""

import asyncio

FORTE, BOM, FRACO = "forte", "bom", "fraco"
FORTE_DBM, BOM_DBM = -67, -80
FOLGA = 3           # o sinal oscila sozinho: só muda de degrau quando passa do limite por esta folga
INTERVALO_S = 5


def degrau(dbm, antes=None):
    def limite(valor, acima):
        return valor if antes is None else valor - FOLGA if acima else valor + FOLGA
    if dbm >= limite(FORTE_DBM, antes == FORTE):
        return FORTE
    return BOM if dbm >= limite(BOM_DBM, antes != FRACO) else FRACO


async def acompanhar(cliente, avisar):
    """Chama avisar(degrau) a cada mudança, até ser cancelada. Uma falha só encerra a medição, não a conexão."""
    medir = getattr(getattr(cliente, "_backend", None), "get_rssi", None)
    if medir is None:
        return
    antes = None
    try:
        while True:
            agora = degrau(await asyncio.wait_for(medir(), 5), antes)
            if agora != antes:
                avisar(agora)
                antes = agora
            await asyncio.sleep(INTERVALO_S)
    except Exception:           # asyncio.CancelledError não é Exception: o cancelamento passa
        return
