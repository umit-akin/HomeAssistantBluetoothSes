"""İş kuralları: eşleştirme akışı, otomatik bağlanma, varsayılan çıkış ve yönlendirme."""
import asyncio
import logging
import time

from .ortak import Hata, mac_dogrula
from .ses import bt_mac

LOG = logging.getLogger("btses.yonetici")
EN_UZUN_BEKLEME = 300
CIKIS_BEKLEME = 10  # bağlanan hoparlörün ses çıkışı birkaç saniye sonra oluşur


class Yonetici:
    def __init__(self, depo, ses, supervisor, surum="gelistirme"):
        self.depo = depo
        self.ses = ses
        ses.bt_adlari = lambda: {c["mac"]: c["ad"] for c in self.bluez.cihazlar() if c["eslesmis"]}
        self.supervisor = supervisor
        self.surum = surum
        self.bluez = None  # main bağlar
        self.mqtt = None
        self.isler = {}  # mac -> {"islem": ..., "hata": ..., "ayrinti": ...}
        self._sessiz = {}  # mac -> bağlı ama ses çıkışsız görüldüğü ilk an
        self._bekleme = {}  # mac -> (sonraki deneme, bekleme)
        self._kilit = asyncio.Lock()
        self._uyandir = asyncio.Event()
        self._gorevler = set()
        self._son_cikislar = None
        self._tasima_hatasi = {}
        self.ses_yenileniyor = False
        self.serbest_kalan = set()  # sabit çıkışı kaldırılıp yeniden başlatılan uygulamalar

    # --- altyapı ------------------------------------------------------------
    def degisti(self):
        self._uyandir.set()

    def arka_plan(self, is_):
        gorev = asyncio.get_running_loop().create_task(is_)
        self._gorevler.add(gorev)
        gorev.add_done_callback(self._bitti)
        return gorev

    def _bitti(self, gorev):
        self._gorevler.discard(gorev)
        if not gorev.cancelled() and gorev.exception():
            LOG.error("Beklenmeyen hata", exc_info=gorev.exception())

    async def dongu(self):
        while True:
            try:
                await self.tur()
            except Hata as hata:
                LOG.warning("%s", hata)
            except Exception:  # noqa: BLE001 - döngü yaşamaya devam etmeli
                LOG.exception("Beklenmeyen hata")
            try:
                await asyncio.wait_for(self._uyandir.wait(), 5)
                await asyncio.sleep(0.3)  # art arda gelen olayları birleştir
            except TimeoutError:
                pass
            self._uyandir.clear()

    async def tur(self):
        await self.ses.tazele()
        # Biri başarısız olsa da (ör. Supervisor güncellenirken) diğerleri çalışsın.
        for adim in (self.varsayilani_koru, self.kurallari_uygula):
            try:
                await adim()
            except Hata as hata:
                LOG.warning("%s", hata)
        self.yeniden_baglan()
        if self.mqtt:
            await self.mqtt.yayinla()

    # --- ses kuralları ------------------------------------------------------
    async def varsayilani_koru(self):
        """Çıkış listesi değişince kullanıcının seçtiği varsayılanı geri getirir."""
        durum = self.ses.durum
        adlar = frozenset(c["ad"] for c in durum["cikislar"])
        if adlar == self._son_cikislar:
            return
        tercih = self.guncel_ad(self.depo["tercih_cikis"])
        if tercih and tercih in adlar and durum["varsayilan"] != tercih:
            LOG.info("Varsayılan çıkış ayarlandı: %s", tercih)
            await self.ses.varsayilan_yap(tercih)
            await self.ses.tazele()
        self._son_cikislar = adlar

    async def kurallari_uygula(self):
        """Kuralı olan uygulamaların akışlarını seçilen çıkışa taşır."""
        kurallar, birakilan = self.depo["kurallar"], self.depo["birakilan"]
        durum = self.ses.durum
        if not (kurallar or birakilan) or not durum["akislar"]:
            return
        uygulamalar = {u["makine"]: u for u in await self.supervisor.uygulamalar()}
        adlar = {c["ad"] for c in durum["cikislar"]}
        tasindi, donen = False, set()
        for akis in durum["akislar"]:
            uygulama = uygulamalar.get(akis["makine"], {})
            slug = uygulama.get("slug")
            if slug in kurallar:
                hedef = self.guncel_ad(kurallar[slug]) or durum["varsayilan"]
            elif slug in birakilan:  # bir kez kendi çıkışına döndürülür, sonra karışılmaz
                sabit = uygulama["sabit_cikis"]
                hedef = sabit if sabit in adlar else durum["varsayilan"]
            else:
                continue
            if hedef not in adlar or akis["cikis"] == hedef:
                continue  # hoparlör kapalıysa PulseAudio varsayılandan çalmayı sürdürür
            if time.monotonic() - self._tasima_hatasi.get(akis["id"], -60) < 30:
                continue
            try:
                await self.ses.akis_tasi(akis["id"], hedef)
                LOG.info("%s sesi %s çıkışına yönlendirildi", slug, hedef)
                tasindi = True
                if slug not in kurallar:
                    donen.add(slug)
            except Hata as hata:
                self._tasima_hatasi[akis["id"]] = time.monotonic()
                LOG.warning("%s sesi taşınamadı: %s", slug, hata)
        if donen:  # taşıma sürerken değişmiş olabilir, güncel liste süzülür
            self.depo.yaz(birakilan=[s for s in self.depo["birakilan"] if s not in donen])
        if tasindi:
            await self.ses.tazele()

    async def cikis_sec(self, ad):
        """Varsayılan çıkışı seçer ve hatırlar; boş ad sistemi serbest bırakır."""
        if ad:
            await self.ses.varsayilan_yap(ad)
        self.depo.yaz(tercih_cikis=ad)
        await self.ses.tazele()
        self.degisti()

    async def kural_yaz(self, slug, cikis):
        """cikis None: kuralı sil, "": varsayılanı izle, ad: o çıkışa yönlendir."""
        if slug not in [u["slug"] for u in await self.supervisor.uygulamalar()]:
            raise Hata("uygulama_yok")
        kurallar = dict(self.depo["kurallar"])
        birakilan = [s for s in self.depo["birakilan"] if s != slug]
        if cikis is None:
            if kurallar.pop(slug, ""):  # yalnız bir hoparlöre yönlendirilmişse geri döndürülür
                birakilan.append(slug)
        else:
            bilinen = {c["ad"] for c in self.ses.durum["cikislar"]} | {kurallar.get(slug)}
            bilinen |= {self.bt_cikisi(c["mac"]) for c in self.bluez.cihazlar() if c["eslesmis"]}
            if cikis and cikis not in bilinen:
                raise Hata("cikis_yok")
            kurallar[slug] = cikis
        self.depo.yaz(kurallar=kurallar, birakilan=birakilan)
        self.degisti()

    async def serbest_birak(self, slug):
        """Uygulamanın sabit çıkışını kaldırır; ayar ancak yeniden başlatınca geçerli olur."""
        uygulama = next(
            (u for u in await self.supervisor.uygulamalar(0) if u["slug"] == slug), None
        )
        if not uygulama:
            raise Hata("uygulama_yok")
        if slug in self.serbest_kalan:
            raise Hata("mesgul")
        await self.supervisor.cikisi_serbest_birak(slug)
        LOG.info("%s için sabit ses çıkışı kaldırıldı (eskisi: %s)", slug, uygulama["sabit_cikis"])
        if uygulama["calisiyor"]:
            self.serbest_kalan.add(slug)
            self.arka_plan(self._uygulama_yeniden(slug))

    async def _uygulama_yeniden(self, slug):
        try:
            await self.supervisor.uygulama_yeniden(slug)
        except Hata as hata:
            LOG.error("%s yeniden başlatılamadı: %s", slug, hata)
        finally:
            self.serbest_kalan.discard(slug)

    def guncel_ad(self, cikis):
        """Bluetooth çıkışının adı profile göre değişir; adresten güncel adı bulur."""
        mac = bt_mac(cikis)
        return self.bt_cikisi(mac) if mac else cikis

    def bt_cikisi(self, mac):
        """Bağlıysa gerçek çıkış adı, değilse PulseAudio'nun vereceği ad."""
        for cikis in self.ses.durum["cikislar"]:
            if cikis["mac"] == mac:
                return cikis["ad"]
        return f"bluez_sink.{mac.replace(':', '_')}.a2dp_sink"

    # --- Bluetooth işleri ---------------------------------------------------
    def is_baslat(self, mac, islem, kendiliginden=False):
        mac = mac_dogrula(mac)
        self.bluez.bul(mac)
        if self.isler.get(mac, {}).get("islem"):
            raise Hata("mesgul")
        self.isler[mac] = {"islem": islem, "hata": "", "ayrinti": ""}
        return self.arka_plan(self._yurut(mac, islem, kendiliginden))

    async def _yurut(self, mac, islem, kendiliginden):
        sonuc = {"islem": "", "hata": "", "ayrinti": ""}
        try:
            async with self._kilit:
                await getattr(self, f"_{islem}")(mac)
            self._bekleme.pop(mac, None)
        except Hata as hata:
            LOG.log(
                logging.DEBUG if kendiliginden else logging.WARNING,
                "%s: %s başarısız (%s)", mac, islem, hata,
            )
            if not kendiliginden:
                sonuc.update(hata=hata.kod, ayrinti=hata.ayrinti)
        finally:
            self.isler[mac] = sonuc
            self.degisti()

    async def _eslestir(self, mac):
        await self.bluez.eslestir(mac)
        LOG.info("%s eşleştirildi", mac)
        self.depo.cihaz_yaz(mac, otomatik=True, kesildi=False)
        await self._baglan(mac)

    async def _baglan(self, mac):
        await self.bluez.tarama_durdur()
        self.depo.cihaz_yaz(mac, kesildi=False)
        for deneme in range(2):
            try:
                await self.bluez.baglan(mac)
                break
            except Hata as hata:
                if hata.kod == "zaten_bagli":
                    break
                if deneme or hata.kod not in ("mesgul", "bluetooth_hatasi"):
                    raise
                await asyncio.sleep(2)
        if not self.bluez.bul(mac)["ses_cikisi"]:
            return
        for _ in range(24):
            await self.ses.tazele()
            if any(c["mac"] == mac for c in self.ses.durum["cikislar"]):
                return
            await asyncio.sleep(0.5)
        raise Hata("ses_cikisi_olusmadi")

    async def _kes(self, mac):
        self.depo.cihaz_yaz(mac, kesildi=True)
        await self.bluez.kes(mac)

    async def _unut(self, mac):
        await self.bluez.unut(mac)
        self.depo.cihaz_sil(mac)
        # Silinen hoparlöre giden seçimler varsayılana döner.
        self.depo.yaz(
            tercih_cikis=(
                "" if bt_mac(self.depo["tercih_cikis"]) == mac else self.depo["tercih_cikis"]
            ),
            kurallar={s: "" if bt_mac(c) == mac else c for s, c in self.depo["kurallar"].items()},
        )
        if self.mqtt:
            self.mqtt.cihaz_sil(mac)

    def yeniden_baglan(self):
        """Kendiliğinden kopan cihazlara artan aralıklarla yeniden bağlanır."""
        adaptor = self.bluez.adaptor()
        if not adaptor or not adaptor["acik"] or self.bluez.kalan() or self._kilit.locked():
            return
        simdi = time.monotonic()
        cikislar = {c["mac"] for c in self.ses.durum["cikislar"]}
        for cihaz in self.bluez.cihazlar():
            mac = cihaz["mac"]
            ayar = self.depo.cihaz(mac)
            # Yalnız BLE bağlantısı kuran hoparlör "bağlı" görünür ama ses çıkışı yoktur.
            sessiz = cihaz["ses_cikisi"] and self.ses.durum["hazir"] and mac not in cikislar
            if not (cihaz["bagli"] and sessiz):
                self._sessiz.pop(mac, None)
            elif simdi - self._sessiz.setdefault(mac, simdi) < CIKIS_BEKLEME:
                continue
            if cihaz["bagli"] and not sessiz:
                self._bekleme.pop(mac, None)
                continue
            if not (cihaz["eslesmis"] and ayar["otomatik"]) or ayar["kesildi"]:
                continue
            if self.isler.get(mac, {}).get("islem"):
                continue
            sonraki, bekleme = self._bekleme.get(mac, (0, self.depo["tekrar_sn"]))
            if simdi < sonraki:
                continue
            self._bekleme[mac] = (simdi + bekleme, min(bekleme * 2, EN_UZUN_BEKLEME))
            self.is_baslat(mac, "baglan", kendiliginden=True)
            return  # her turda en çok bir deneme

    async def ses_yeniden(self):
        if self.ses_yenileniyor:
            raise Hata("mesgul")
        self.ses_yenileniyor = True
        try:
            LOG.warning("HA ses hizmeti yeniden başlatılıyor")
            await self.supervisor.ses_yeniden()
            await asyncio.sleep(3)
        finally:
            self.ses_yenileniyor = False
            self._bekleme.clear()
            self.degisti()

    # --- arayüz için birleşik durum -----------------------------------------
    async def durum(self):
        durum = await self.ses.tazele()
        try:
            uygulamalar, uygulama_hatasi = await self.supervisor.uygulamalar(), ""
        except Hata as hata:
            uygulamalar, uygulama_hatasi = [], hata.kod
        makineler = {u["makine"]: u for u in uygulamalar}
        calan = {a["makine"] for a in durum["akislar"] if not a["duraklatildi"]}
        kartlar = {k["mac"]: k for k in durum["kartlar"] if k["mac"]}
        cihazlar, bulunan = [], []
        for c in self.bluez.cihazlar():
            is_ = self.isler.get(c["mac"], {})
            satir = {k: v for k, v in c.items() if k != "yol"} | {
                "islem": is_.get("islem", ""), "hata": is_.get("hata", ""),
                "ayrinti": is_.get("ayrinti", ""),
            }
            if c["eslesmis"]:
                kart = kartlar.get(c["mac"], {})
                ayar = self.depo.cihaz(c["mac"])
                satir |= {
                    "otomatik": ayar["otomatik"], "cikis": self.bt_cikisi(c["mac"]),
                    "kart": kart.get("ad", ""), "profil": kart.get("profil", ""),
                    "profiller": kart.get("profiller", []), "kodek": kart.get("kodek", ""),
                    "pil": c["pil"] if c["pil"] is not None else (kart.get("pil") or None),
                }
                cihazlar.append(satir)
            elif c["yeni"] or is_.get("islem") or is_.get("hata"):
                bulunan.append(satir)
        cihazlar.sort(key=lambda c: (not c["bagli"], c["ad"].lower()))
        bulunan.sort(key=lambda c: (not c["ses"], c["adsiz"], -(c["sinyal"] or -200)))
        kurallar = self.depo["kurallar"]
        return {
            "surum": self.surum,
            "adaptor": self.bluez.adaptor(), "adaptorler": self.bluez.adaptorler(),
            "tarama": self.bluez.kalan(), "cihazlar": cihazlar, "bulunan": bulunan,
            "ses": {
                "hazir": durum["hazir"], "surum": durum.get("surum", ""),
                "yenileniyor": self.ses_yenileniyor,
                "varsayilan": durum["varsayilan"], "tercih": self.guncel_ad(self.depo["tercih_cikis"]),
                "cikislar": durum["cikislar"],
            },
            "uygulamalar": [
                {k: u[k] for k in ("slug", "ad", "calisiyor", "sabit_cikis")}
                | {"kural": self.guncel_ad(kurallar[u["slug"]]) if u["slug"] in kurallar else None,
                   "caliyor": u["makine"] in calan, "yenileniyor": u["slug"] in self.serbest_kalan,
                   "sabit_kayip": bool(u["sabit_cikis"]) and durum["hazir"]
                   and u["sabit_cikis"] not in [c["ad"] for c in durum["cikislar"]]}
                for u in uygulamalar
            ],
            "uygulama_hatasi": uygulama_hatasi,
            "akislar": [
                a | {"uygulama": makineler.get(a["makine"], {}).get("ad", "")}
                for a in durum["akislar"]
            ],
            "mqtt": self.mqtt.durum() if self.mqtt else {"durum": "kapali"},
            "ayarlar": {k: self.depo[k] for k in ("adaptor", "tekrar_sn", "mqtt", "dil")},
        }
