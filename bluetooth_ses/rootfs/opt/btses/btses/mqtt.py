"""Cihazları MQTT keşfiyle Home Assistant'a varlık olarak ekler."""
import asyncio
import json
import logging

import paho.mqtt.client as paho

from .ortak import Hata, yuzde_dogrula

LOG = logging.getLogger("btses.mqtt")
KOK = "btses"
SITE = "https://github.com/umit-akin/HomeAssistantBluetoothSes"
METIN = {
    "tr": {"baglanti": "Bağlantı", "ses": "Ses düzeyi", "pil": "Pil", "cikis": "Varsayılan çıkış",
           "model": "Bluetooth ses cihazı"},
    "en": {"baglanti": "Connection", "ses": "Volume", "pil": "Battery", "cikis": "Default output",
           "model": "Bluetooth audio device"},
}


class Mqtt:
    def __init__(self, yonetici):
        self.y = yonetici
        self.istemci = None
        self.bagli = False
        self.hata = ""
        self.son = {}  # konu -> son yayınlanan metin
        self.dil = "en"
        self._sonraki = 0
        self._dongu = None

    def durum(self):
        if not self.y.depo["mqtt"]:
            return {"durum": "kapali"}
        return {"durum": "bagli" if self.bagli else "bekliyor", "hata": self.hata}

    async def _baglan(self):
        self._dongu = asyncio.get_running_loop()
        try:
            servis = await self.y.supervisor.mqtt()
        except Hata as hata:
            self.hata = "mqtt_yok" if hata.kod == "supervisor_hatasi" else hata.kod
            return
        self.hata = ""
        istemci = paho.Client(paho.CallbackAPIVersion.VERSION2, client_id="bluetooth_ses")
        if servis.get("username"):
            istemci.username_pw_set(servis["username"], servis.get("password"))
        if servis.get("ssl"):
            istemci.tls_set()
        istemci.will_set(f"{KOK}/durum", "offline", retain=True)
        istemci.on_connect = self._baglandi
        istemci.on_disconnect = self._koptu
        istemci.on_message = self._mesaj
        istemci.reconnect_delay_set(2, 60)
        istemci.connect_async(servis["host"], int(servis["port"]))
        istemci.loop_start()
        self.istemci = istemci

    # paho iş parçacığından çağrılır; asıl iş olay döngüsüne aktarılır
    def _baglandi(self, istemci, _veri, _bayrak, neden, _ozellik):
        self._dongu.call_soon_threadsafe(self._baglandi_dongu, istemci, neden)

    def _baglandi_dongu(self, istemci, neden):
        if istemci is not self.istemci:
            return
        if neden.is_failure:
            self.hata = "mqtt_reddetti"
            LOG.warning("MQTT bağlantısı reddedildi: %s", neden)
            self.y.arka_plan(self._birak())  # parola değişmiş olabilir; bilgiyi yeniden oku
            return
        self.bagli, self.hata = True, ""
        self.son.clear()
        istemci.subscribe([(f"{KOK}/+/+/set", 0), ("homeassistant/status", 0)])
        istemci.publish(f"{KOK}/durum", "online", retain=True)
        LOG.info("MQTT bağlandı")
        self.y.degisti()

    async def _birak(self):
        await self.kapat()
        self._sonraki = asyncio.get_running_loop().time() + 60

    def _koptu(self, istemci, *_):
        self._dongu.call_soon_threadsafe(self._koptu_dongu, istemci)

    def _koptu_dongu(self, istemci):
        if istemci is self.istemci:
            self.bagli = False

    def _mesaj(self, _istemci, _veri, mesaj):
        metin = mesaj.payload.decode(errors="replace")
        self._dongu.call_soon_threadsafe(self._komut_dongu, mesaj.topic, metin, mesaj.retain)

    def _komut_dongu(self, konu, metin, eski):
        if konu == "homeassistant/status":
            if metin == "online":
                self.son.clear()
                self.y.degisti()
            return
        if not eski:  # saklanmış komutlar yeniden bağlanınca tekrar çalışmasın
            self.y.arka_plan(self.komut(konu, metin))

    async def komut(self, konu, metin):
        try:
            _, kimlik, alan, _ = konu.split("/")
            if kimlik == "merkez" and alan == "cikis":
                for ad, etiket in self._etiketler():
                    if etiket == metin:
                        await self.y.cikis_sec(ad)
                        return
                raise Hata("cikis_yok")
            mac = ":".join(kimlik[i:i + 2] for i in range(0, 12, 2)).upper()
            if not self.y.bluez.bul(mac)["eslesmis"]:
                raise Hata("cihaz_bulunamadi")
            if alan == "baglanti" and metin in ("ON", "OFF"):
                self.y.is_baslat(mac, "baglan" if metin == "ON" else "kes")
            elif alan == "ses":
                await self.y.ses.cikis_ses(self.y.bt_cikisi(mac), yuzde_dogrula(metin))
            else:
                raise Hata("gecersiz_deger")
        except (Hata, ValueError) as hata:
            LOG.warning("MQTT komutu uygulanamadı (%s): %s", konu, hata)
        self.y.degisti()

    def _etiketler(self):
        """(çıkış adı, benzersiz etiket) çiftleri."""
        gorulen, liste = set(), []
        for c in self.y.ses.durum["cikislar"]:
            etiket = c["aciklama"]
            if etiket in gorulen:
                etiket = f"{etiket} ({c['mac'] or c['ad']})"
            gorulen.add(etiket)
            liste.append((c["ad"], etiket))
        return liste

    def _yayin(self, konu, veri):
        metin = veri if isinstance(veri, str) else json.dumps(veri, ensure_ascii=False)
        if self.son.get(konu) != metin:
            self.istemci.publish(konu, metin, retain=True)
            self.son[konu] = metin

    async def yayinla(self):
        if not self.y.depo["mqtt"]:
            if self.istemci:
                await self.kapat(sil=True)
            return
        if not self.istemci:
            simdi = asyncio.get_running_loop().time()
            if simdi >= self._sonraki:
                self._sonraki = simdi + 60
                await self._baglan()
            return
        if not self.bagli:
            return
        m = METIN[self.y.depo["dil"] or self.dil]
        kaynak = {"name": "Bluetooth Ses", "sw": self.y.surum, "url": SITE}
        hazir = [{"topic": f"{KOK}/durum"}]
        etiketler = self._etiketler()
        self._yayin(f"homeassistant/device/{KOK}_merkez/config", {
            "dev": {"ids": [f"{KOK}_merkez"], "name": "Bluetooth Ses", "mf": "Ümit AKIN",
                    "mdl": "Bluetooth Ses", "sw": self.y.surum},
            "o": kaynak,
            "cmps": {"cikis": {
                "p": "select", "unique_id": f"{KOK}_merkez_cikis", "name": m["cikis"],
                "icon": "mdi:speaker", "options": [e for _, e in etiketler],
                "state_topic": f"{KOK}/merkez/cikis", "command_topic": f"{KOK}/merkez/cikis/set",
                "availability": hazir,
            }},
        })
        for ad, etiket in etiketler:
            if ad == self.y.ses.durum["varsayilan"]:
                self._yayin(f"{KOK}/merkez/cikis", etiket)
        cikislar = {c["mac"]: c for c in self.y.ses.durum["cikislar"] if c["mac"]}
        kartlar = {k["mac"]: k for k in self.y.ses.durum["kartlar"]}
        for c in self.y.bluez.cihazlar():
            if not c["eslesmis"] or not c["ses"]:
                continue
            kimlik = c["mac"].replace(":", "").lower()
            kok = f"{KOK}/{kimlik}"
            cikis = cikislar.get(c["mac"])
            pil = c["pil"] if c["pil"] is not None else kartlar.get(c["mac"], {}).get("pil")
            pil = str(pil).strip(" %") if pil not in (None, "") else ""
            parcalar = {
                "baglanti": {
                    "p": "switch", "unique_id": f"{KOK}_{kimlik}_baglanti", "name": m["baglanti"],
                    "icon": "mdi:bluetooth-connect", "state_topic": f"{kok}/baglanti",
                    "command_topic": f"{kok}/baglanti/set", "availability": hazir,
                },
                "ses": {
                    "p": "number", "unique_id": f"{KOK}_{kimlik}_ses", "name": m["ses"],
                    "icon": "mdi:volume-high", "min": 0, "max": 100, "step": 1, "mode": "slider",
                    "unit_of_measurement": "%", "state_topic": f"{kok}/ses",
                    "command_topic": f"{kok}/ses/set", "availability_mode": "all",
                    "availability": [*hazir, {"topic": f"{kok}/ses_hazir"}],
                },
            }
            if pil or f"{kok}/pil" in self.son:
                parcalar["pil"] = {
                    "p": "sensor", "unique_id": f"{KOK}_{kimlik}_pil", "name": m["pil"],
                    "device_class": "battery", "unit_of_measurement": "%",
                    "state_topic": f"{kok}/pil", "availability": hazir,
                }
            self._yayin(f"homeassistant/device/{KOK}_{kimlik}/config", {
                "dev": {"ids": [f"{KOK}_{kimlik}"], "name": c["ad"], "mdl": m["model"],
                        "via_device": f"{KOK}_merkez"},
                "o": kaynak, "cmps": parcalar,
            })
            self._yayin(f"{kok}/baglanti", "ON" if c["bagli"] else "OFF")
            self._yayin(f"{kok}/ses_hazir", "online" if cikis else "offline")
            if cikis:
                self._yayin(f"{kok}/ses", str(cikis["yuzde"]))
            if pil:
                self._yayin(f"{kok}/pil", pil)

    def cihaz_sil(self, mac):
        """Unutulan cihazın varlıklarını Home Assistant'tan kaldırır."""
        if not (self.istemci and self.bagli):
            return
        kimlik = mac.replace(":", "").lower()
        for konu in [f"homeassistant/device/{KOK}_{kimlik}/config"] + [
            f"{KOK}/{kimlik}/{alan}" for alan in ("baglanti", "ses", "ses_hazir", "pil")
        ]:
            self.istemci.publish(konu, "", retain=True)
            self.son.pop(konu, None)

    async def kapat(self, sil=False):
        istemci, self.istemci = self.istemci, None
        if not istemci:
            return
        if self.bagli:
            if sil:
                for konu in [k for k in self.son if k.endswith("/config")]:
                    istemci.publish(konu, "", retain=True)
            istemci.publish(f"{KOK}/durum", "offline", retain=True)
            await asyncio.sleep(0.5)
        self.bagli = False
        self.son.clear()
        self._sonraki = 0
        istemci.disconnect()
        await asyncio.to_thread(istemci.loop_stop)
