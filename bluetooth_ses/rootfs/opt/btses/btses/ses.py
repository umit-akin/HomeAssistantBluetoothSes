"""PulseAudio (hassio_audio) ile pactl üzerinden konuşur."""
import asyncio
import json
import logging
import math
import os
import struct
import tempfile
import wave

from .ortak import Hata, yuzde_dogrula

LOG = logging.getLogger("btses.ses")


def _yuzde(ses):
    degerler = [int(k["value_percent"].strip(" %")) for k in (ses or {}).values()]
    return round(sum(degerler) / len(degerler)) if degerler else 0


def _metin(deger):
    """PulseAudio 17 JSON'da ASCII dışı metni "(null)" yazar; onu boş sayar."""
    return "" if deger in (None, "(null)") else str(deger)


def bt_mac(ad):
    """bluez_sink.AA_BB_.. -> AA:BB:.. ; Bluetooth değilse boş."""
    if not ad.startswith("bluez_sink."):
        return ""
    return ad.split(".")[1].replace("_", ":").upper()


def deneme_sesi(yol, hiz=44100):
    """Önce sol, sonra sağ, sonra iki kanaldan kısa ve orta seviyede nota yazar."""
    notalar = ((523.25, 1, 0), (659.25, 0, 1), (783.99, 1, 1))
    kareler = bytearray()
    for frekans, sol, sag in notalar:
        adet = int(hiz * 0.55)
        for i in range(adet):
            zarf = min(1, i / (hiz * 0.01)) * (1 - i / adet) ** 1.5
            d = int(32767 * 0.35 * zarf * math.sin(2 * math.pi * frekans * i / hiz))
            kareler += struct.pack("<hh", d * sol, d * sag)
    with wave.open(yol, "wb") as dosya:
        dosya.setnchannels(2)
        dosya.setsampwidth(2)
        dosya.setframerate(hiz)
        dosya.writeframes(bytes(kareler))


class Ses:
    def __init__(self):
        self.deneme_yolu = os.path.join(tempfile.gettempdir(), "btses-deneme.wav")
        self.durum = {"cikislar": [], "akislar": [], "kartlar": [], "varsayilan": "", "hazir": False}
        self._deneme = None
        self.bt_adlari = dict  # mac -> ad veren işlev; yönetici BlueZ adlarını bağlar

    async def _calistir(self, *arg, sure=8):
        surec = await asyncio.create_subprocess_exec(
            *arg, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            env={**os.environ, "LC_ALL": "C"},
        )
        try:
            cikti, hata = await asyncio.wait_for(surec.communicate(), sure)
        except TimeoutError:
            surec.kill()
            await surec.wait()
            raise Hata("ses_sunucusu_yok", "zaman aşımı") from None
        if surec.returncode:
            raise Hata("ses_hatasi", hata.decode(errors="replace").strip()[:200])
        return cikti.decode(errors="replace")

    async def _json(self, *arg):
        try:
            return json.loads(await self._calistir("pactl", "-f", "json", *arg) or "[]")
        except ValueError:
            raise Hata("ses_hatasi", "pactl çıktısı okunamadı") from None

    async def tazele(self):
        try:
            sinkler, girisler, kartlar = await asyncio.gather(
                self._json("list", "sinks"), self._json("list", "sink-inputs"),
                self._json("list", "cards"),
            )
            # Varsayılan en son okunur: yeni çıkış görünüp eski varsayılan okunmasın.
            bilgi = await self._json("info")
        except (Hata, OSError) as hata:
            if self.durum["hazir"]:
                LOG.warning("Ses sunucusuna ulaşılamıyor: %s", hata)
            self.durum = {
                "cikislar": [], "akislar": [], "kartlar": [], "varsayilan": "", "hazir": False,
            }
            return self.durum
        adlar = {s["index"]: s["name"] for s in sinkler}
        bt_adlari = self.bt_adlari()
        kart_listesi = []
        for k in kartlar:
            o = k.get("properties", {})
            profiller = k.get("profiles", {})
            kart_listesi.append({
                "ad": k["name"], "mac": str(o.get("device.string", "")).upper(),
                "aciklama": o.get("device.description", ""), "profil": k.get("active_profile", ""),
                "kodek": o.get("bluetooth.codec", ""), "pil": o.get("bluetooth.battery", ""),
                "profiller": [
                    {"ad": p, "aciklama": v.get("description", p)}
                    for p, v in profiller.items() if v.get("available", True) and v.get("sinks", 1)
                ],
            })
        varsayilan = bilgi.get("default_sink_name", "")
        self.durum = {
            "hazir": True, "surum": bilgi.get("server_version", ""), "varsayilan": varsayilan,
            "kartlar": kart_listesi,
            "cikislar": [{
                "ad": s["name"], "durum": s.get("state", ""),
                "aciklama": bt_adlari.get(bt_mac(s["name"])) or _metin(s.get("description")) or s["name"],
                "yuzde": _yuzde(s.get("volume")), "sessiz": bool(s.get("mute")),
                "varsayilan": s["name"] == varsayilan, "mac": bt_mac(s["name"]),
                "bos": s["name"] == "auto_null",
                "kodek": s.get("properties", {}).get("bluetooth.codec", ""),
            } for s in sinkler],
            "akislar": [{
                "id": g["index"], "cikis": adlar.get(g.get("sink"), ""),
                "yuzde": _yuzde(g.get("volume")), "sessiz": bool(g.get("mute")),
                "duraklatildi": bool(g.get("corked")),
                "ad": _metin(g.get("properties", {}).get("application.name")),
                "parca": _metin(g.get("properties", {}).get("media.name")),
                "makine": g.get("properties", {}).get("application.process.host", ""),
            } for g in girisler],
        }
        return self.durum

    def _cikis(self, ad):
        if ad not in [c["ad"] for c in self.durum["cikislar"]]:
            raise Hata("cikis_yok", str(ad)[:80])
        return ad

    def _akis(self, kimlik):
        if kimlik not in [a["id"] for a in self.durum["akislar"]]:
            raise Hata("akis_yok")
        return str(kimlik)

    async def varsayilan_yap(self, ad):
        await self._calistir("pactl", "set-default-sink", self._cikis(ad))

    async def cikis_ses(self, ad, yuzde):
        await self._calistir("pactl", "set-sink-volume", self._cikis(ad), f"{yuzde_dogrula(yuzde)}%")

    async def cikis_sessiz(self, ad, sessiz):
        await self._calistir("pactl", "set-sink-mute", self._cikis(ad), "1" if sessiz else "0")

    async def akis_ses(self, kimlik, yuzde):
        await self._calistir(
            "pactl", "set-sink-input-volume", self._akis(kimlik), f"{yuzde_dogrula(yuzde)}%"
        )

    async def akis_tasi(self, kimlik, cikis):
        await self._calistir("pactl", "move-sink-input", self._akis(kimlik), self._cikis(cikis))

    async def profil(self, kart, profil):
        for k in self.durum["kartlar"]:
            if k["ad"] == kart and profil in [p["ad"] for p in k["profiller"]]:
                await self._calistir("pactl", "set-card-profile", kart, profil)
                return
        raise Hata("gecersiz_deger")

    async def dene(self, ad):
        self._cikis(ad)
        if self._deneme and not self._deneme.done():
            raise Hata("mesgul")
        if not os.path.exists(self.deneme_yolu):
            await asyncio.to_thread(deneme_sesi, self.deneme_yolu)
        self._deneme = asyncio.create_task(
            self._calistir(
                "paplay", f"--device={ad}", "--client-name=Bluetooth Ses denemesi",
                self.deneme_yolu, sure=15,
            )
        )
        await self._deneme

    async def izle(self, olay):
        """pactl subscribe ile yeni akış/çıkış olaylarını bildirir; koparsa yeniden bağlanır."""
        while True:
            surec = None
            try:
                surec = await asyncio.create_subprocess_exec(
                    "pactl", "subscribe", stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.DEVNULL, env={**os.environ, "LC_ALL": "C"},
                )
                olay()
                async for satir in surec.stdout:
                    metin = satir.decode(errors="replace")
                    if "on client" not in metin:
                        olay()
            except OSError as hata:
                LOG.error("pactl çalıştırılamadı: %s", hata)
            finally:
                if surec and surec.returncode is None:
                    try:
                        surec.kill()
                    except ProcessLookupError:
                        pass
            olay()
            await asyncio.sleep(5)
