"""BlueZ ile D-Bus üzerinden konuşur. Ham HCI erişimi kullanmaz."""
import asyncio
import logging
import os
import time

from dbus_fast import BusType, DBusError, Message, MessageType, Variant
from dbus_fast.aio import MessageBus
from dbus_fast.service import ServiceInterface, method

from .ortak import AHIZESIZ_UUID, Hata, SES_CIKISI_UUID, ses_cihazi_mi, tur

LOG = logging.getLogger("btses.bluez")
BLUEZ = "org.bluez"
CIHAZ = "org.bluez.Device1"
ADAPTOR = "org.bluez.Adapter1"
PIL = "org.bluez.Battery1"
ESLESME_YOLU = "/btses/eslesme"
GORULME_SN = 180
# HA'nın sürekli BLE taraması saniyede onlarca RSSI bildirimi üretir; döngüyü yalnız bunlar uyandırır.
ONEMLI = {"Connected", "Paired", "Alias", "Powered", "Percentage", "ServicesResolved"}


def _coz(deger):
    """Variant sarmalını iç içe açar."""
    if isinstance(deger, Variant):
        return _coz(deger.value)
    if isinstance(deger, dict):
        return {k: _coz(v) for k, v in deger.items()}
    if isinstance(deger, list):
        return [_coz(v) for v in deger]
    if isinstance(deger, (bytes, bytearray)):
        return deger.hex()
    return deger


class EslesmeAraci(ServiceInterface):
    """Yalnızca kullanıcının başlattığı eşleştirmeye onay veren aracı.

    Başka aracı yoksa BlueZ bunu varsayılan yapar; beklenmeyen istekler reddedilir.
    """

    def __init__(self):
        super().__init__("org.bluez.Agent1")
        self.beklenen = None

    def _denetle(self, yol):
        if not self.beklenen or yol != self.beklenen:
            LOG.warning("Beklenmeyen eşleştirme isteği reddedildi: %s", yol)
            raise DBusError("org.bluez.Error.Rejected", "beklenmeyen istek")

    @method()
    def Release(self):
        pass

    @method()
    def Cancel(self):
        pass

    @method()
    def RequestPinCode(self, device: "o") -> "s":
        self._denetle(device)
        return "0000"

    @method()
    def RequestPasskey(self, device: "o") -> "u":
        self._denetle(device)
        return 0

    @method()
    def DisplayPinCode(self, device: "o", pincode: "s"):
        self._denetle(device)

    @method()
    def DisplayPasskey(self, device: "o", passkey: "u", entered: "q"):
        self._denetle(device)

    @method()
    def RequestConfirmation(self, device: "o", passkey: "u"):
        self._denetle(device)

    @method()
    def RequestAuthorization(self, device: "o"):
        self._denetle(device)

    @method()
    def AuthorizeService(self, device: "o", uuid: "s"):
        self._denetle(device)


HATA_KODLARI = (
    ("page-timeout", "ulasilamiyor"),
    ("host is down", "ulasilamiyor"),
    ("profile-unavailable", "ses_profili_yok"),
    ("profileunavailable", "ses_profili_yok"),
    ("protocol not available", "ses_profili_yok"),
    ("not available", "ulasilamiyor"),
    ("adapter-not-powered", "adaptor_kapali"),
    ("br-connection-timeout", "ulasilamiyor"),
    ("-refused", "ulasilamiyor"),
    ("-canceled", "mesgul"),
    ("notconnected", "bagli_degil"),
    ("authentication", "eslesme_reddedildi"),
    ("rejected", "eslesme_reddedildi"),
    ("key-missing", "anahtar_eksik"),
    ("already-connected", "zaten_bagli"),
    ("busy", "mesgul"),
    ("inprogress", "mesgul"),
    ("in progress", "mesgul"),
    ("connection-unknown", "ulasilamiyor"),
    ("connectionattemptfailed", "ulasilamiyor"),
    ("notready", "adaptor_kapali"),
)


def hata_cevir(ad, metin):
    birlesik = f"{ad} {metin}".lower()
    for parca, kod in HATA_KODLARI:
        if parca in birlesik:
            return Hata(kod, metin or ad)
    return Hata("bluetooth_hatasi", metin or ad)


class Bluez:
    def __init__(self, degisti, sysfs="/sys/class/bluetooth"):
        self.degisti = degisti
        self.sysfs = sysfs
        self.bus = None
        self.agac = {}
        self.gorulme = {}
        self.araci = EslesmeAraci()
        self.tarama_bitis = 0
        self._tarama_yolu = None
        self._tarama_gorevi = None
        self.secili = ""

    # --- bağlantı -----------------------------------------------------------
    async def basla(self):
        self.bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
        self.bus.add_message_handler(self._sinyal)
        for kural in (
            f"type='signal',sender='{BLUEZ}',interface='org.freedesktop.DBus.Properties'",
            f"type='signal',sender='{BLUEZ}',interface='org.freedesktop.DBus.ObjectManager'",
            "type='signal',sender='org.freedesktop.DBus',member='NameOwnerChanged',"
            f"arg0='{BLUEZ}'",
        ):
            await self._cagir(
                "/org/freedesktop/DBus", "org.freedesktop.DBus", "AddMatch", "s", [kural],
                hedef="org.freedesktop.DBus",
            )
        self.bus.export(ESLESME_YOLU, self.araci)
        await self.esitle()

    async def kopana_dek(self):
        await self.bus.wait_for_disconnect()

    async def esitle(self):
        """Bütün nesneleri baştan okur (açılışta ve bluetoothd yenilenince)."""
        try:
            nesneler = await self._cagir(
                "/", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects"
            )
        except Hata as hata:
            LOG.error("BlueZ'e ulaşılamadı: %s", hata)
            self.agac = {}
            return
        self.agac = {y: _coz(a) for y, a in nesneler.items()}
        try:
            await self._cagir(
                "/org/bluez", "org.bluez.AgentManager1", "RegisterAgent", "os",
                [ESLESME_YOLU, "NoInputNoOutput"],
            )
        except Hata as hata:
            if "AlreadyExists" not in str(hata) and "Already Exists" not in str(hata):
                LOG.error("Eşleştirme aracısı kaydedilemedi: %s", hata)
        self.degisti()

    async def _cagir(self, yol, arayuz, uye, imza="", govde=None, hedef=BLUEZ, sure=30):
        mesaj = Message(
            destination=hedef, path=yol, interface=arayuz, member=uye,
            signature=imza, body=govde or [],
        )
        try:
            yanit = await asyncio.wait_for(self.bus.call(mesaj), sure)
        except TimeoutError:
            raise Hata("zaman_asimi", uye) from None
        if yanit.message_type is MessageType.ERROR:
            metin = str(yanit.body[0]) if yanit.body else ""
            raise hata_cevir(yanit.error_name or "", metin)
        return yanit.body[0] if yanit.body else None

    def _sinyal(self, m):
        if m.message_type is not MessageType.SIGNAL:
            return None
        if m.member == "NameOwnerChanged" and m.body and m.body[0] == BLUEZ:
            self.agac = {}
            self._tarama_yolu = None
            if m.body[2]:
                LOG.warning("bluetoothd yeniden başladı, durum tazeleniyor")
                self._gorev = asyncio.get_running_loop().create_task(self.esitle())
            self.degisti()
        elif m.member == "InterfacesAdded":
            yol, arayuzler = m.body
            self.agac.setdefault(yol, {}).update(_coz(arayuzler))
            if CIHAZ in arayuzler:
                self.gorulme[yol] = time.monotonic()
        elif m.member == "InterfacesRemoved":
            yol, adlar = m.body
            for ad in adlar:
                self.agac.get(yol, {}).pop(ad, None)
            if not self.agac.get(yol):
                self.agac.pop(yol, None)
                self.gorulme.pop(yol, None)
        elif m.member == "PropertiesChanged" and m.path.startswith("/org/bluez"):
            arayuz, degisen, silinen = m.body
            ozellik = self.agac.setdefault(m.path, {}).setdefault(arayuz, {})
            ozellik.update(_coz(degisen))
            for ad in silinen:
                ozellik.pop(ad, None)
            if arayuz == CIHAZ:
                if "RSSI" in degisen:
                    self.gorulme[m.path] = time.monotonic()
                if "Connected" in degisen:
                    LOG.info(
                        "%s: %s", ozellik.get("Alias", m.path),
                        "bağlandı" if ozellik["Connected"] else "bağlantı kesildi",
                    )
            if ONEMLI & set(degisen):
                self.degisti()
        return None

    # --- okuma --------------------------------------------------------------
    def _donanim(self, hci):
        """USB adaptörün ürün adını sysfs'ten okur."""
        kok = os.path.realpath(os.path.join(self.sysfs, hci)).replace(os.sep, "/")
        usb = "/usb" in kok
        ad = ""
        if usb:
            try:
                with open(os.path.join(kok, "..", "..", "..", "product"), encoding="utf-8") as d:
                    ad = d.read().strip()
            except (OSError, UnicodeDecodeError):
                pass
        return usb, ad

    def adaptorler(self):
        liste = []
        for yol, arayuz in self.agac.items():
            if ADAPTOR not in arayuz:
                continue
            o = arayuz[ADAPTOR]
            hci = yol.rsplit("/", 1)[-1]
            usb, donanim = self._donanim(hci)
            liste.append({
                "yol": yol, "hci": hci, "mac": o.get("Address", ""), "ad": o.get("Alias", ""),
                "donanim": donanim, "usb": usb, "acik": bool(o.get("Powered")),
                "taraniyor": bool(o.get("Discovering")),
                "gorunur": bool(o.get("Discoverable")),
                "eslesilebilir": bool(o.get("Pairable")),
                "ses_hazir": "0000110a-0000-1000-8000-00805f9b34fb" in o.get("UUIDs", []),
            })
        return sorted(liste, key=lambda a: (not a["usb"], a["hci"]))

    def adaptor(self):
        liste = self.adaptorler()
        return next((a for a in liste if a["mac"] == self.secili), liste[0] if liste else None)

    def cihazlar(self):
        secili = self.adaptor()
        if not secili:
            return []
        simdi = time.monotonic()
        liste = []
        for yol, arayuz in self.agac.items():
            if CIHAZ not in arayuz or not yol.startswith(secili["yol"] + "/"):
                continue
            o = arayuz[CIHAZ]
            liste.append({
                "yol": yol, "mac": o.get("Address", ""), "ad": o.get("Alias", "")[:80],
                "adsiz": "Name" not in o,
                "tur": tur(o), "ses": ses_cihazi_mi(o),
                "ses_cikisi": SES_CIKISI_UUID in o.get("UUIDs", []),
                "eslesmis": bool(o.get("Paired")), "guvenilir": bool(o.get("Trusted")),
                "bagli": bool(o.get("Connected")), "sinyal": o.get("RSSI"),
                "pil": arayuz.get(PIL, {}).get("Percentage"),
                "yeni": simdi - self.gorulme.get(yol, -GORULME_SN) < GORULME_SN,
            })
        return liste

    def bul(self, mac):
        for cihaz in self.cihazlar():
            if cihaz["mac"] == mac:
                return cihaz
        raise Hata("cihaz_bulunamadi")

    # --- tarama -------------------------------------------------------------
    async def tara(self, hepsi=False, sure=40):
        adaptor = self.adaptor()
        if not adaptor:
            raise Hata("adaptor_yok")
        if not adaptor["acik"]:
            raise Hata("adaptor_kapali")
        await self.tarama_durdur()
        # Klasik Bluetooth (BR/EDR): HA'nın BLE taramasıyla en az çakışan yol.
        await self._cagir(
            adaptor["yol"], ADAPTOR, "SetDiscoveryFilter", "a{sv}",
            [{"Transport": Variant("s", "auto" if hepsi else "bredr")}],
        )
        await self._cagir(adaptor["yol"], ADAPTOR, "StartDiscovery")
        LOG.info("Tarama başladı (%s sn)", sure)
        self._tarama_yolu = adaptor["yol"]
        self.tarama_bitis = time.monotonic() + sure
        self._tarama_gorevi = asyncio.get_running_loop().create_task(self._sureli_durdur(sure))

    async def _sureli_durdur(self, sure):
        await asyncio.sleep(sure)
        self._tarama_gorevi = None
        await self.tarama_durdur()

    async def tarama_durdur(self):
        if self._tarama_gorevi:
            self._tarama_gorevi.cancel()
            self._tarama_gorevi = None
        yol, self._tarama_yolu = self._tarama_yolu, None
        self.tarama_bitis = 0
        if yol:
            try:
                await self._cagir(yol, ADAPTOR, "StopDiscovery")
            except Hata as hata:
                LOG.debug("Tarama durdurulamadı: %s", hata)
            self.degisti()

    def kalan(self):
        return max(0, round(self.tarama_bitis - time.monotonic())) if self._tarama_yolu else 0

    # --- işlemler -----------------------------------------------------------
    async def _yaz(self, yol, arayuz, ad, deger):
        await self._cagir(
            yol, "org.freedesktop.DBus.Properties", "Set", "ssv", [arayuz, ad, deger]
        )

    async def eslestir(self, mac):
        cihaz = self.bul(mac)
        await self.tarama_durdur()
        if not cihaz["eslesmis"]:
            if cihaz["ses"]:
                # Aynı adresle BLE de yayınlayan hoparlörler LE üzerinden eşleşip sessiz kalmasın.
                try:
                    await self._yaz(cihaz["yol"], CIHAZ, "PreferredBearer", Variant("s", "bredr"))
                except Hata as hata:  # eski BlueZ sürümlerinde yok
                    LOG.debug("PreferredBearer ayarlanamadı: %s", hata)
            self.araci.beklenen = cihaz["yol"]
            try:
                await self._cagir(cihaz["yol"], CIHAZ, "Pair", sure=60)
            except Hata as hata:
                if "AlreadyExists" not in str(hata) and "Already Exists" not in str(hata):
                    if hata.kod == "zaman_asimi":
                        try:
                            await self._cagir(cihaz["yol"], CIHAZ, "CancelPairing", sure=5)
                        except Hata:
                            pass
                    raise
            finally:
                self.araci.beklenen = None
        await self._yaz(cihaz["yol"], CIHAZ, "Trusted", Variant("b", True))
        for _ in range(20):  # hizmet listesi eşleşmeden hemen sonra gelir
            if not cihaz["ses"] or self.bul(mac)["ses_cikisi"]:
                break
            await asyncio.sleep(0.5)

    async def baglan(self, mac):
        cihaz = self.bul(mac)
        if cihaz["ses_cikisi"]:  # A2DP profili her zaman klasik Bluetooth'tan bağlanır
            await self._cagir(
                cihaz["yol"], CIHAZ, "ConnectProfile", "s", [SES_CIKISI_UUID], sure=45
            )
            if AHIZESIZ_UUID in self.agac.get(cihaz["yol"], {}).get(CIHAZ, {}).get("UUIDs", []):
                try:  # pil bilgisi bu profilden gelir; ses için gerekli değil
                    await self._cagir(
                        cihaz["yol"], CIHAZ, "ConnectProfile", "s", [AHIZESIZ_UUID], sure=15
                    )
                except Hata as hata:
                    LOG.debug("Ahizesiz profil bağlanamadı: %s", hata)
        else:
            await self._cagir(cihaz["yol"], CIHAZ, "Connect", sure=45)

    async def kes(self, mac):
        await self._cagir(self.bul(mac)["yol"], CIHAZ, "Disconnect")

    async def unut(self, mac):
        cihaz = self.bul(mac)
        await self._cagir(self.adaptor()["yol"], ADAPTOR, "RemoveDevice", "o", [cihaz["yol"]])

    async def adlandir(self, mac, ad):
        await self._yaz(self.bul(mac)["yol"], CIHAZ, "Alias", Variant("s", ad))

    async def guc(self, acik):
        adaptor = self.adaptor()
        if not adaptor:
            raise Hata("adaptor_yok")
        await self._yaz(adaptor["yol"], ADAPTOR, "Powered", Variant("b", bool(acik)))
