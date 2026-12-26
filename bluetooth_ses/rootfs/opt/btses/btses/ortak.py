"""Ortak yardımcılar: doğrulama, hata sınıfı ve bellek içi günlük."""
import collections
import logging
import re

MAC = re.compile(r"^([0-9A-F]{2}:){5}[0-9A-F]{2}$")
SES_CIKISI_UUID = "0000110b-0000-1000-8000-00805f9b34fb"
AHIZESIZ_UUID = "0000111e-0000-1000-8000-00805f9b34fb"
SES_UUIDLERI = {
    SES_CIKISI_UUID,  # A2DP alıcı (hoparlör / kulaklık)
    "00001108-0000-1000-8000-00805f9b34fb",  # HSP kulaklık
    AHIZESIZ_UUID,  # HFP; pil bilgisi de buradan gelir
}


class Hata(Exception):
    """Kullanıcıya kodla bildirilen, beklenen hata."""

    def __init__(self, kod, ayrinti=""):
        super().__init__(f"{kod}: {ayrinti}" if ayrinti else kod)
        self.kod = kod
        self.ayrinti = ayrinti


def mac_dogrula(deger):
    deger = str(deger or "").upper()
    if not MAC.match(deger):
        raise Hata("gecersiz_adres")
    return deger


def yuzde_dogrula(deger):
    try:
        deger = int(float(deger))
    except (TypeError, ValueError, OverflowError):
        raise Hata("gecersiz_deger") from None
    return max(0, min(100, deger))


def ses_cihazi_mi(ozellik):
    """BlueZ Device1 özelliklerinden ses cihazı olup olmadığını anlar."""
    if SES_UUIDLERI & {str(u).lower() for u in ozellik.get("UUIDs", [])}:
        return True
    if str(ozellik.get("Icon", "")).startswith("audio-"):
        return True
    # Bluetooth sınıfı: ana sınıf 4 = ses/görüntü
    return (int(ozellik.get("Class", 0)) >> 8) & 0x1F == 4


def tur(ozellik):
    simge = str(ozellik.get("Icon", ""))
    alt = (int(ozellik.get("Class", 0)) >> 2) & 0x3F
    if simge in ("audio-headset", "audio-headphones"):
        return "kulaklik"
    if ses_cihazi_mi(ozellik):
        return "kulaklik" if alt in (1, 2, 6) else "hoparlor"
    return "diger"


class HalkaGunluk(logging.Handler):
    """Geliştirici kartı için son günlük satırlarını saklar."""

    def __init__(self, sinir=400):
        super().__init__()
        self.satirlar = collections.deque(maxlen=sinir)

    def emit(self, record):
        try:
            self.satirlar.append(
                {"z": record.created, "s": record.levelname, "m": self.format(record)}
            )
        except Exception:  # noqa: BLE001 - günlük hiçbir zaman programı durdurmasın
            self.handleError(record)


def maskele(metin):
    """Tanı dosyasında Bluetooth adreslerinin son üç baytını gizler."""
    return re.sub(
        r"\b((?:[0-9A-Fa-f]{2}[:_\-]){3})[0-9A-Fa-f]{2}([:_\-])[0-9A-Fa-f]{2}\2[0-9A-Fa-f]{2}\b",
        r"\1XX\2XX\2XX",
        metin,
    )
