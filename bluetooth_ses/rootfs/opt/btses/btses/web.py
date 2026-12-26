"""Ingress arkasında çalışan küçük web sunucusu ve JSON API."""
import json
import logging
import os
import time

from aiohttp import web

from .ortak import Hata, mac_dogrula, maskele, yuzde_dogrula

LOG = logging.getLogger("btses.web")
INGRESS = "172.30.32.2"
GUVENLIK = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
    "Content-Security-Policy": (
        "default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data:; "
        "base-uri 'none'; form-action 'none'"
    ),
}


def uygulama(yonetici, gunluk, web_yolu, yalniz_ingress=True):
    y = yonetici

    @web.middleware
    async def koruma(istek, handler):
        if yalniz_ingress and istek.remote != INGRESS:
            return web.Response(status=403)
        # Başka sitelerden gelen form gönderimleri bu başlığı ekleyemez.
        if istek.method != "GET" and istek.headers.get("X-Btses") != "1":
            return web.Response(status=403)
        try:
            yanit = await handler(istek)
        except Hata as hata:
            yanit = web.json_response({"hata": hata.kod, "ayrinti": hata.ayrinti}, status=400)
        except web.HTTPException:
            raise
        except Exception:  # noqa: BLE001
            LOG.exception("İstek işlenemedi: %s", istek.path)
            yanit = web.json_response({"hata": "ic_hata"}, status=500)
        yanit.headers.update(GUVENLIK)
        return yanit

    async def govde(istek):
        try:
            veri = await istek.json()
        except (ValueError, UnicodeDecodeError):
            raise Hata("gecersiz_deger") from None
        if not isinstance(veri, dict):
            raise Hata("gecersiz_deger")
        return veri

    async def durum(_istek):
        return web.json_response(await y.durum())

    async def tarama(v):
        if v.get("acik"):
            await y.bluez.tara(hepsi=bool(v.get("hepsi")))
        else:
            await y.bluez.tarama_durdur()

    async def cihaz_islem(v):
        if v.get("islem") not in ("eslestir", "baglan", "kes", "unut"):
            raise Hata("gecersiz_deger")
        y.is_baslat(v.get("mac"), v["islem"])

    async def cihaz_ayar(v):
        mac = mac_dogrula(v.get("mac"))
        if not y.bluez.bul(mac)["eslesmis"]:
            raise Hata("cihaz_bulunamadi")
        if "ad" in v:
            ad = " ".join(str(v["ad"]).split())[:60]
            if not ad:
                raise Hata("gecersiz_deger")
            await y.bluez.adlandir(mac, ad)
        if "otomatik" in v:
            y.depo.cihaz_yaz(mac, otomatik=bool(v["otomatik"]), kesildi=False)

    async def cikis(v):
        ad = str(v.get("ad", ""))
        if "varsayilan" in v:
            await y.cikis_sec(ad if v["varsayilan"] else "")
        elif "yuzde" in v:
            await y.ses.cikis_ses(ad, yuzde_dogrula(v["yuzde"]))
        elif "sessiz" in v:
            await y.ses.cikis_sessiz(ad, bool(v["sessiz"]))
        elif "profil" in v:
            await y.ses.profil(str(v.get("kart", "")), str(v["profil"]))
        elif "dene" in v:
            await y.ses.dene(ad)
        else:
            raise Hata("gecersiz_deger")

    async def kural(v):
        if v.get("serbest"):
            await y.serbest_birak(str(v.get("slug", "")))
            return
        c = v.get("cikis")
        await y.kural_yaz(str(v.get("slug", "")), None if c is None else str(c))

    async def akis(v):
        if "yuzde" in v:
            await y.ses.akis_ses(v.get("id"), yuzde_dogrula(v["yuzde"]))
        else:
            await y.ses.akis_tasi(v.get("id"), str(v.get("cikis", "")))

    async def ayar(v):
        yeni = {}
        if "adaptor" in v:
            yeni["adaptor"] = mac_dogrula(v["adaptor"]) if v["adaptor"] else ""
            if yeni["adaptor"] and yeni["adaptor"] not in [a["mac"] for a in y.bluez.adaptorler()]:
                raise Hata("adaptor_yok")
        if "tekrar_sn" in v:
            if v["tekrar_sn"] not in (15, 30, 60, 120, 300):
                raise Hata("gecersiz_deger")
            yeni["tekrar_sn"] = v["tekrar_sn"]
        if "mqtt" in v:
            yeni["mqtt"] = bool(v["mqtt"])
        if "dil" in v:
            if v["dil"] not in ("", "tr", "en"):
                raise Hata("gecersiz_deger")
            yeni["dil"] = v["dil"]
        if "adaptor" in yeni:
            await y.bluez.tarama_durdur()
            y.bluez.secili = yeni["adaptor"]
        y.depo.yaz(**yeni)

    async def bakim(v):
        islem = v.get("islem")
        if islem == "ses_yeniden":
            if y.ses_yenileniyor:
                raise Hata("mesgul")
            y.arka_plan(ses_yeniden())
        elif islem in ("bluetooth_ac", "bluetooth_kapat"):
            await y.bluez.guc(islem == "bluetooth_ac")
        else:
            raise Hata("gecersiz_deger")

    async def ses_yeniden():
        try:
            await y.ses_yeniden()
        except Hata as hata:
            LOG.error("Ses hizmeti yeniden başlatılamadı: %s", hata)

    async def gunluk_oku(_istek):
        return web.json_response(list(gunluk.satirlar))

    async def tani(_istek):
        veri = await y.durum()
        veri.pop("bulunan")  # komşu cihazlar paylaşılacak dosyaya girmesin
        for a in filter(None, [veri["adaptor"], *veri["adaptorler"]]):
            a["ad"] = ""
        for c in veri["cihazlar"]:
            c["ad"] = f"cihaz-{c['tur']}"
        for s in veri["ses"]["cikislar"]:
            if s["mac"]:
                s["aciklama"] = "bluetooth"
        for a in veri["akislar"]:
            a["parca"] = ""
        veri["zaman"] = time.strftime("%Y-%m-%d %H:%M:%S")
        metin = maskele(json.dumps(veri, ensure_ascii=False, indent=2))
        return web.Response(
            text=metin, content_type="application/json",
            headers={"Content-Disposition": 'attachment; filename="bluetooth-ses-tani.json"'},
        )

    def post(isleyici):
        async def sar(istek):
            await isleyici(await govde(istek))
            y.degisti()
            return web.json_response({"tamam": True})
        return sar

    async def ana(_istek):
        return web.FileResponse(os.path.join(web_yolu, "index.html"))

    app = web.Application(middlewares=[koruma], client_max_size=16384)
    app.router.add_get("/", ana)
    app.router.add_get("/api/durum", durum)
    app.router.add_get("/api/gunluk", gunluk_oku)
    app.router.add_get("/api/tani", tani)
    for ad, isleyici in {
        "tarama": tarama, "cihaz": cihaz_islem, "cihaz-ayar": cihaz_ayar, "cikis": cikis,
        "kural": kural, "akis": akis, "ayar": ayar, "bakim": bakim,
    }.items():
        app.router.add_post(f"/api/{ad}", post(isleyici))
    app.router.add_static("/", web_yolu)
    return app
