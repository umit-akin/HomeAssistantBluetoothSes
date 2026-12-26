"""Başlangıç noktası."""
import asyncio
import logging
import os
import signal
import sys

from aiohttp import web

from .bluez import Bluez
from .depo import Depo
from .mqtt import Mqtt
from .ortak import HalkaGunluk, Hata
from .ses import Ses
from .supervisor import Supervisor
from .web import uygulama
from .yonetici import Yonetici

LOG = logging.getLogger("btses")
WEB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")


async def calistir():
    halka = HalkaGunluk()
    halka.setFormatter(logging.Formatter("%(message)s"))
    logging.basicConfig(
        level=os.environ.get("BTSES_GUNLUK", "info").upper(),
        format="%(asctime)s %(levelname)s %(message)s",
    )
    logging.getLogger().addHandler(halka)
    logging.getLogger("aiohttp.access").setLevel(logging.WARNING)

    depo = Depo("/data/ayarlar.json")
    supervisor = Supervisor(os.environ.get("SUPERVISOR_TOKEN", ""))
    y = Yonetici(depo, Ses(), supervisor, "?")
    y.bluez = Bluez(y.degisti)
    y.bluez.secili = depo["adaptor"]
    await y.bluez.basla()
    y.mqtt = Mqtt(y)
    try:
        y.surum = await supervisor.surum()
        if (await supervisor.bilgi()).get("timezone") == "Europe/Istanbul":
            y.mqtt.dil = "tr"
    except Hata as hata:
        LOG.warning("Supervisor bilgisi okunamadı: %s", hata)

    kosucu = web.AppRunner(uygulama(y, halka, WEB))
    await kosucu.setup()
    await web.TCPSite(kosucu, "0.0.0.0", 8099).start()  # noqa: S104 - yalnız ingress kabul edilir
    adaptor = y.bluez.adaptor()
    LOG.info(
        "Bluetooth Ses %s hazır, adaptör: %s", y.surum,
        (adaptor["donanim"] or adaptor["ad"]) if adaptor else "yok",
    )

    dur = asyncio.Event()
    for isaret in (signal.SIGTERM, signal.SIGINT):
        asyncio.get_running_loop().add_signal_handler(isaret, dur.set)
    y.arka_plan(y.dongu())
    y.arka_plan(y.ses.izle(y.degisti))
    kopma = asyncio.create_task(y.bluez.kopana_dek())
    bekleyen = asyncio.create_task(dur.wait())
    await asyncio.wait({kopma, bekleyen}, return_when=asyncio.FIRST_COMPLETED)
    kod = 0 if dur.is_set() else 1
    if kod:
        LOG.error("D-Bus bağlantısı koptu, yeniden başlatılıyor")
    else:
        await y.bluez.tarama_durdur()
    await y.mqtt.kapat()
    await kosucu.cleanup()
    await supervisor.kapat()
    return kod


if __name__ == "__main__":
    sys.exit(asyncio.run(calistir()))
