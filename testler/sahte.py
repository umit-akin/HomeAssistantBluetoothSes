"""Donanımsız deneme: sahte BlueZ, sahte pactl ve sahte Supervisor.

Arayüzü tarayıcıda görmek için:  python testler/sahte.py  ->  http://127.0.0.1:8098
"""
import asyncio
import json
import logging
import pathlib
import socket
import sys
import tempfile

KOK = pathlib.Path(__file__).resolve().parents[1] / "bluetooth_ses/rootfs/opt/btses"
sys.path.insert(0, str(KOK))
if not hasattr(socket, "CMSG_LEN"):  # dbus-fast Windows'ta yalnız içe aktarılabilsin
    socket.CMSG_LEN = socket.CMSG_SPACE = lambda uzunluk: uzunluk
    socket.SCM_RIGHTS = 1

from btses.depo import Depo  # noqa: E402
from btses.ortak import HalkaGunluk, Hata  # noqa: E402
from btses.ses import Ses  # noqa: E402
from btses.yonetici import Yonetici  # noqa: E402

SALON, KULAKLIK, MUTFAK = "AA:BB:CC:00:00:01", "AA:BB:CC:00:00:02", "AA:BB:CC:00:00:03"


def sink_adi(mac, profil="a2dp_sink"):
    return f"bluez_sink.{mac.replace(':', '_')}.{profil}"


class SahteBluez:
    def __init__(self, ses, degisti=lambda: None):
        self.ses, self.degisti = ses, degisti
        self.secili, self.taraniyor, self.acik = "", 0, True
        self.baglan_hatasi, self.baglanma_sayisi = {}, 0
        self.liste = {
            SALON: self._c(SALON, "Salon Hoparlörü", eslesmis=True),
            KULAKLIK: self._c(KULAKLIK, "Gece Kulaklığı", tur="kulaklik", eslesmis=True, pil=80),
            MUTFAK: self._c(MUTFAK, "Mutfak Ses Sistemi", yeni=False),
        }

    @staticmethod
    def _c(mac, ad, tur="hoparlor", eslesmis=False, pil=None, yeni=True):
        return {
            "yol": "/x/" + mac, "mac": mac, "ad": ad, "adsiz": False, "tur": tur, "ses": True,
            "ses_cikisi": True, "eslesmis": eslesmis, "guvenilir": eslesmis, "bagli": False,
            "sinyal": -58, "pil": pil, "yeni": yeni,
        }

    def adaptorler(self):
        return [{"yol": "/x", "hci": "hci0", "mac": "00:11:22:33:44:55", "ad": "homeassistant",
                 "donanim": "TP-Link UB500 Adapter", "usb": True, "acik": self.acik,
                 "taraniyor": False, "gorunur": False, "eslesilebilir": False, "ses_hazir": True}]

    def adaptor(self):
        return self.adaptorler()[0]

    def cihazlar(self):
        return [dict(c) for c in self.liste.values()]

    def bul(self, mac):
        if mac not in self.liste:
            raise Hata("cihaz_bulunamadi")
        return dict(self.liste[mac])

    def kalan(self):
        return self.taraniyor

    async def tara(self, hepsi=False, sure=40):
        self.taraniyor = sure
        self.liste[MUTFAK]["yeni"] = True

    async def tarama_durdur(self):
        self.taraniyor = 0

    async def eslestir(self, mac):
        await asyncio.sleep(0)
        self.liste[mac]["eslesmis"] = True

    async def baglan(self, mac):
        self.baglanma_sayisi += 1
        if mac in self.baglan_hatasi:
            raise Hata(self.baglan_hatasi[mac])
        self.liste[mac]["bagli"] = True
        self.ses.sink_ekle(mac, self.liste[mac]["ad"])

    async def kes(self, mac):
        self.liste[mac]["bagli"] = False
        self.ses.sink_sil(mac)

    async def unut(self, mac):
        if self.liste[mac]["bagli"]:
            await self.kes(mac)
        del self.liste[mac]

    async def adlandir(self, mac, ad):
        self.liste[mac]["ad"] = ad

    async def guc(self, acik):
        self.acik = acik


class SahteSes(Ses):
    """Gerçek Ses sınıfı; yalnızca pactl süreci sahte."""

    def __init__(self):
        super().__init__()
        self.sinkler = [self._sink(0, "auto_null", "Dummy Output")]
        self.girisler, self.varsayilan, self.sayac, self.komutlar = [], "auto_null", 1, []

    @staticmethod
    def _ses(yuzde):
        return {k: {"value": 1, "value_percent": f"{yuzde}%", "db": "0 dB"}
                for k in ("front-left", "front-right")}

    def _sink(self, no, ad, aciklama, **ozellik):
        return {"index": no, "state": "IDLE", "name": ad, "description": aciklama, "mute": False,
                "volume": self._ses(60), "properties": ozellik}

    def sink_ekle(self, mac, ad, profil="a2dp_sink"):
        self.sink_sil(mac)
        self.sayac += 1
        yeni = self._sink(self.sayac, sink_adi(mac, profil), ad, **{"bluetooth.codec": "sbc"})
        self.sinkler.append(yeni)
        self.varsayilan = yeni["name"]  # module-switch-on-connect gibi

    def sink_sil(self, mac):
        silinen = [s for s in self.sinkler if mac.replace(":", "_") in s["name"]]
        self.sinkler = [s for s in self.sinkler if s not in silinen]
        for s in silinen:
            if self.varsayilan == s["name"]:
                self.varsayilan = self.sinkler[-1]["name"]
            for g in self.girisler:
                if g["sink"] == s["index"]:
                    g["sink"] = self._no(self.varsayilan)

    def _no(self, ad):
        return next(s["index"] for s in self.sinkler if s["name"] == ad)

    def akis_ekle(self, makine, ad, parca=""):
        self.sayac += 1
        self.girisler.append({
            "index": self.sayac, "sink": self._no(self.varsayilan), "corked": False, "mute": False,
            "volume": self._ses(100), "properties": {
                "application.name": ad, "application.process.host": makine, "media.name": parca},
        })
        return self.sayac

    async def _calistir(self, *arg, sure=8):
        if arg[0] == "paplay":
            self.komutlar.append(arg)
            return ""
        if arg[1:3] == ("-f", "json"):
            def pa(d):  # PulseAudio 17: ASCII dışı metin "(null)" olur
                if isinstance(d, dict):
                    return {k: pa(v) for k, v in d.items()}
                if isinstance(d, list):
                    return [pa(v) for v in d]
                return "(null)" if isinstance(d, str) and not d.isascii() else d

            kartlar = [{
                "name": "bluez_card." + s["name"].split(".")[1], "active_profile": "a2dp_sink",
                "properties": {"device.string": s["name"].split(".")[1].replace("_", ":"),
                               "bluetooth.codec": "sbc"},
                "profiles": {"off": {"description": "Off", "sinks": 0, "available": True},
                             "a2dp_sink": {"description": "A2DP", "sinks": 1, "available": True}},
            } for s in self.sinkler if s["name"].startswith("bluez")]
            return json.dumps(pa({
                "info": {"default_sink_name": self.varsayilan, "server_version": "17.0"},
                "sinks": self.sinkler, "sink-inputs": self.girisler, "cards": kartlar,
            }[arg[-1]]))
        self.komutlar.append(arg[1:])
        if arg[1] == "set-default-sink":
            self.varsayilan = arg[2]
        elif arg[1] == "move-sink-input":
            next(g for g in self.girisler if g["index"] == int(arg[2]))["sink"] = self._no(arg[3])
        elif arg[1] == "set-sink-volume":
            next(s for s in self.sinkler if s["name"] == arg[2])["volume"] = self._ses(int(arg[3][:-1]))
        elif arg[1] == "set-sink-mute":
            next(s for s in self.sinkler if s["name"] == arg[2])["mute"] = arg[3] == "1"
        elif arg[1] == "set-sink-input-volume":
            next(g for g in self.girisler if g["index"] == int(arg[2]))["volume"] = self._ses(
                int(arg[3][:-1]))
        return ""


class SahteSupervisor:
    def __init__(self):
        self.hata = None
        self.yenileme, self.sabit, self.yeniden = 0, "alsa_output.usb-eski-kart", []

    async def uygulamalar(self, taze=60):
        if self.hata:
            raise Hata(self.hata)
        return [
            {"slug": "core_vlc", "ad": "VLC", "makine": "core-vlc", "calisiyor": True, "sabit_cikis": ""},
            {"slug": "ma", "ad": "Music Assistant", "makine": "ma", "calisiyor": True, "sabit_cikis": ""},
            {"slug": "spotify", "ad": "Spotify Connect", "makine": "spotify", "calisiyor": True,
             "sabit_cikis": self.sabit},
        ]

    async def cikisi_serbest_birak(self, slug):
        self.sabit = ""

    async def uygulama_yeniden(self, slug):
        self.yeniden.append(slug)

    async def ses_yeniden(self):
        self.yenileme += 1


def kur(klasor):
    ses = SahteSes()
    y = Yonetici(Depo(str(pathlib.Path(klasor) / "ayarlar.json")), ses, SahteSupervisor(), "0.9.1")
    y.bluez = SahteBluez(ses, y.degisti)
    return y


async def _goster():
    from aiohttp import web
    from btses.web import uygulama

    halka = HalkaGunluk()
    halka.setFormatter(logging.Formatter("%(message)s"))
    logging.basicConfig(level="INFO")
    logging.getLogger().addHandler(halka)
    logging.getLogger("aiohttp.access").setLevel("WARNING")
    y = kur(tempfile.mkdtemp())
    for mac in (KULAKLIK, SALON):
        await y.is_baslat(mac, "baglan")
    y.depo.yaz(tercih_cikis=sink_adi(SALON), kurallar={"core_vlc": sink_adi(KULAKLIK)})
    y.ses.akis_ekle("core-vlc", "VLC media player", "Radyo")
    kosucu = web.AppRunner(uygulama(y, halka, str(KOK / "web"), yalniz_ingress=False))
    await kosucu.setup()
    await web.TCPSite(kosucu, "127.0.0.1", 8098).start()
    print("http://127.0.0.1:8098", flush=True)
    await y.dongu()


if __name__ == "__main__":
    asyncio.run(_goster())
