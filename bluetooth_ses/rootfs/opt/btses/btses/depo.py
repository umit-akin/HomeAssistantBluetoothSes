"""Kalıcı ayarlar: /data/ayarlar.json (bölünmez yazma)."""
import json
import logging
import os

LOG = logging.getLogger("btses.depo")
VARSAYILAN = {
    "adaptor": "",  # boş: otomatik (USB önce)
    "tercih_cikis": "",  # boş: sistem seçsin
    "tekrar_sn": 30,
    "mqtt": True,
    "dil": "",  # boş: tarayıcı dili
    "cihazlar": {},  # mac -> {otomatik, kesildi}
    "birakilan": [],  # kuralı silinen, eski çıkışı PulseAudio'da kayıtlı kalmış olabilenler
    "kurallar": {},  # eklenti slug -> çıkış adı ("" = varsayılanı izle)
}


class Depo:
    def __init__(self, yol):
        self.yol = yol
        self.veri = json.loads(json.dumps(VARSAYILAN))
        try:
            with open(yol, encoding="utf-8") as dosya:
                okunan = json.load(dosya)
            for anahtar, ornek in VARSAYILAN.items():
                if type(okunan.get(anahtar)) is type(ornek):
                    self.veri[anahtar] = okunan[anahtar]
        except FileNotFoundError:
            pass
        except (OSError, ValueError, AttributeError) as hata:
            LOG.error("Ayar dosyası okunamadı, varsayılanlar kullanılıyor: %s", hata)
            try:
                os.replace(yol, yol + ".bozuk")
            except OSError:
                pass

    def __getitem__(self, anahtar):
        return self.veri[anahtar]

    def yaz(self, **degisen):
        self.veri.update(degisen)
        gecici = self.yol + ".yeni"
        with open(gecici, "w", encoding="utf-8") as dosya:
            json.dump(self.veri, dosya, ensure_ascii=False, indent=1)
            dosya.flush()
            os.fsync(dosya.fileno())
        os.replace(gecici, self.yol)

    def cihaz(self, mac):
        return {"otomatik": False, "kesildi": False, **self.veri["cihazlar"].get(mac, {})}

    def cihaz_yaz(self, mac, **degisen):
        self.veri["cihazlar"][mac] = {**self.cihaz(mac), **degisen}
        self.yaz()

    def cihaz_sil(self, mac):
        self.veri["cihazlar"].pop(mac, None)
        self.yaz()
