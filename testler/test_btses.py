"""python -m pytest testler"""
import asyncio
import json
import pathlib
import re
import wave

import pytest
from sahte import KOK, KULAKLIK, MUTFAK, SALON, kur, sink_adi

from btses.bluez import ADAPTOR, CIHAZ, Bluez, EslesmeAraci, hata_cevir
from btses.depo import Depo
from btses.mqtt import Mqtt
from btses.ortak import HalkaGunluk, Hata, mac_dogrula, maskele, ses_cihazi_mi, tur, yuzde_dogrula
from btses.ses import bt_mac, deneme_sesi
from btses.web import uygulama


def calistir(islev):
    """Eşzamansız testi eklentisiz çalıştırır."""
    def sar(tmp_path):
        asyncio.run(islev(tmp_path))
    sar.__name__ = islev.__name__
    return sar


# --- yardımcılar --------------------------------------------------------------
def test_dogrulama():
    assert mac_dogrula("aa:bb:cc:dd:ee:ff") == "AA:BB:CC:DD:EE:FF"
    for kotu in ("", None, "AA:BB", "AA:BB:CC:DD:EE:FF; reboot", "AA:BB:CC:DD:EE:FF\n/x"):
        with pytest.raises(Hata):
            mac_dogrula(kotu)
    assert (yuzde_dogrula("250"), yuzde_dogrula(-3), yuzde_dogrula("41.7")) == (100, 0, 41)
    for kotu in ("abc", None, "nan", "inf"):
        with pytest.raises(Hata):
            yuzde_dogrula(kotu)


def test_cihaz_turu():
    assert tur({"Class": 0x240418}) == "kulaklik"
    assert tur({"Class": 0x240414}) == "hoparlor"
    assert ses_cihazi_mi({"UUIDs": ["0000110b-0000-1000-8000-00805f9b34fb"]})
    assert not ses_cihazi_mi({"Icon": "phone", "Class": 0x5A020C})


def test_maskeleme():
    assert maskele("AA:BB:CC:DD:EE:FF") == "AA:BB:CC:XX:XX:XX"
    assert "DD_EE_FF" not in maskele('"bluez_sink.AA_BB_CC_DD_EE_FF.a2dp_sink"')


def test_deneme_sesi(tmp_path):
    yol = str(tmp_path / "s.wav")
    deneme_sesi(yol)
    with wave.open(yol) as d:
        assert d.getnchannels() == 2 and 1 < d.getnframes() / d.getframerate() < 2


def test_bozuk_ayar_dosyasi(tmp_path):
    yol = tmp_path / "a.json"
    yol.write_text("{bozuk")
    assert Depo(str(yol))["tekrar_sn"] == 30
    assert (tmp_path / "a.json.bozuk").exists()
    yol.write_text('{"tekrar_sn": "x", "mqtt": false}')
    depo = Depo(str(yol))
    assert depo["tekrar_sn"] == 30 and depo["mqtt"] is False


def test_metinler_iki_dilde_ayni():
    kaynak = (KOK / "web/metin.js").read_text(encoding="utf-8")
    tr, en = kaynak.split("\nen:{")
    bul = lambda m: set(re.findall(r"[{,\n](\w+):'", m))
    assert bul(tr) == bul("{" + en)
    kullanilan = set(re.findall(r'data-m="(\w+)"', (KOK / "web/index.html").read_text("utf-8")))
    kullanilan |= set(re.findall(r"\bm\('(\w+)'[,)]", (KOK / "web/uygulama.js").read_text("utf-8")))
    assert kullanilan <= bul(tr)
    kodlar = set()
    for dosya in (KOK / "btses").glob("*.py"):
        kodlar |= set(re.findall(r'Hata\("(\w+)"', dosya.read_text("utf-8")))
    assert {f"h_{k}" for k in kodlar} - {"h_gecersiz_adres"} <= bul(tr)


# --- BlueZ --------------------------------------------------------------------
def test_araci_yalniz_beklenen_cihazi_onaylar():
    araci = EslesmeAraci()
    with pytest.raises(Exception, match="beklenmeyen"):
        araci._denetle("/org/bluez/hci0/dev_X")
    araci.beklenen = "/org/bluez/hci0/dev_X"
    araci._denetle("/org/bluez/hci0/dev_X")
    with pytest.raises(Exception, match="beklenmeyen"):
        araci._denetle("/org/bluez/hci0/dev_Y")


def test_bluez_agaci(tmp_path):
    usb = tmp_path / "devices/usb3/3-1"
    (usb / "3-1-1.0/bluetooth/hci1").mkdir(parents=True)
    (usb / "product").write_text("TP-Link UB500 Adapter\n")
    b = Bluez(lambda: None, sysfs=str(usb / "3-1-1.0/bluetooth"))
    assert b._donanim("hci1") == (True, "TP-Link UB500 Adapter")
    b._donanim = lambda hci: (hci == "hci1", "UB500" if hci == "hci1" else "")
    b.agac = {
        "/org/bluez/hci0": {ADAPTOR: {"Address": SALON, "Powered": True}},
        "/org/bluez/hci1": {ADAPTOR: {"Address": MUTFAK, "Powered": True}},
        "/org/bluez/hci1/dev_A": {CIHAZ: {"Address": KULAKLIK, "Alias": "x", "Paired": True}},
    }
    assert b.adaptor()["donanim"] == "UB500"  # USB önce seçilir
    assert [c["mac"] for c in b.cihazlar()] == [KULAKLIK]
    b.secili = SALON
    assert b.adaptor()["hci"] == "hci0" and b.cihazlar() == []


def test_bluez_hatalari():
    assert hata_cevir("org.bluez.Error.Failed", "br-connection-page-timeout").kod == "ulasilamiyor"
    assert hata_cevir("org.bluez.Error.AuthenticationFailed", "x").kod == "eslesme_reddedildi"
    assert hata_cevir("org.bluez.Error.InProgress", "").kod == "mesgul"
    assert hata_cevir("org.bluez.Error.Failed", "Protocol not available").kod == "ses_profili_yok"
    assert hata_cevir("org.bluez.Error.Failed", "br-connection-refused").kod == "ulasilamiyor"
    assert hata_cevir("org.bluez.Error.BREDR.ProfileUnavailable", "x").kod == "ses_profili_yok"
    assert hata_cevir("org.bluez.Error.Tuhaf", "").kod == "bluetooth_hatasi"


@pytest.mark.parametrize("a2dp", [True, False])
def test_klasik_bluetooth_kullanilir(a2dp):
    async def dene():
        b, cagrilar = Bluez(lambda: None), []
        yol = "/org/bluez/hci0/dev_A"
        cihaz = {"Address": SALON, "Class": 0x240414, "UUIDs": []}
        b.agac = {"/org/bluez/hci0": {ADAPTOR: {"Powered": True}}, yol: {CIHAZ: cihaz}}

        async def cagir(_yol, _arayuz, uye, _imza="", govde=None, **_):
            cagrilar.append((uye, govde[1] if uye == "Set" else None))
            if uye == "ConnectProfile" and govde[0].startswith("0000111e"):
                raise Hata("bluetooth_hatasi")  # ahizesiz profil bağlanmasa da ses çalışır
            if uye == "Pair" and a2dp:
                cihaz["UUIDs"] = [f"0000{u}-0000-1000-8000-00805f9b34fb" for u in ("110b", "111e")]

        async def bekleme(_):
            pass

        b._cagir, asil = cagir, asyncio.sleep
        asyncio.sleep = bekleme
        try:
            await b.eslestir(SALON)
            await b.baglan(SALON)
        finally:
            asyncio.sleep = asil
        assert cagrilar[:2] == [("Set", "PreferredBearer"), ("Pair", None)]
        assert [c[0] for c in cagrilar[3:]] == (["ConnectProfile"] * 2 if a2dp else ["Connect"])
        assert b.araci.beklenen is None

    asyncio.run(dene())


# --- iş kuralları ---------------------------------------------------------------
@calistir
async def test_eslestir_baglan_unut(tmp_path):
    y = kur(tmp_path)
    await y.is_baslat(MUTFAK, "eslestir")
    d = await y.durum()
    c = next(c for c in d["cihazlar"] if c["mac"] == MUTFAK)
    assert c["bagli"] and c["otomatik"] and not c["hata"] and c["cikis"] == sink_adi(MUTFAK)
    await y.cikis_sec(sink_adi(MUTFAK))
    await y.kural_yaz("ma", sink_adi(MUTFAK))
    await y.is_baslat(MUTFAK, "unut")
    assert y.depo["tercih_cikis"] == "" and y.depo["kurallar"] == {"ma": ""}
    assert MUTFAK not in y.depo["cihazlar"]


@calistir
async def test_tercih_edilen_cikis_korunur(tmp_path):
    y = kur(tmp_path)
    await y.is_baslat(SALON, "baglan")
    await y.cikis_sec(sink_adi(SALON))
    await y.tur()
    await y.is_baslat(KULAKLIK, "baglan")  # PulseAudio varsayılanı yeni cihaza kaydırır
    assert y.ses.varsayilan == sink_adi(KULAKLIK)
    await y.tur()
    assert y.ses.varsayilan == sink_adi(SALON)
    # kullanıcı başka yerden değiştirirse her turda geri alınmaz
    y.ses.varsayilan = sink_adi(KULAKLIK)
    await y.tur()
    assert y.ses.varsayilan == sink_adi(KULAKLIK)


@calistir
async def test_yonlendirme(tmp_path):
    y = kur(tmp_path)
    await y.is_baslat(KULAKLIK, "baglan")
    await y.is_baslat(SALON, "baglan")
    await y.cikis_sec(sink_adi(SALON))
    await y.kural_yaz("core_vlc", sink_adi(KULAKLIK))
    vlc, vlc2 = (y.ses.akis_ekle("core-vlc", "VLC") for _ in range(2))
    ma = y.ses.akis_ekle("ma", "MA")

    async def nerede():
        await y.tur()
        return {a["id"]: a["cikis"] for a in (await y.durum())["akislar"]}

    assert await nerede() == {
        vlc: sink_adi(KULAKLIK), vlc2: sink_adi(KULAKLIK), ma: sink_adi(SALON)}
    await y.is_baslat(KULAKLIK, "kes")  # hoparlör kapanınca ses kesilmez, varsayılana düşer
    assert (await nerede())[vlc] == sink_adi(SALON)
    y.ses.sink_ekle(KULAKLIK, "k", "handsfree_head_unit")  # profil değişse de kural geçerli
    y.bluez.liste[KULAKLIK]["bagli"] = True
    assert (await nerede())[vlc] == sink_adi(KULAKLIK, "handsfree_head_unit")
    y.ses.varsayilan = sink_adi(SALON)
    await y.kural_yaz("core_vlc", None)  # kural silinince bir kez varsayılana döner
    assert (await nerede()) == {vlc: sink_adi(SALON), vlc2: sink_adi(SALON), ma: sink_adi(SALON)}
    assert y.depo["birakilan"] == []
    await y.kural_yaz("core_vlc", "")
    await y.kural_yaz("core_vlc", None)
    assert y.depo["birakilan"] == []  # zaten varsayılandaydı
    await y.ses.akis_tasi(vlc, y.ses.durum["cikislar"][0]["ad"])  # sonra karışılmaz
    assert (await nerede())[vlc] != sink_adi(SALON)
    # Bir akış taşınırken başka uygulamanın kuralı silinirse o kayıt kaybolmaz.
    for slug in ("core_vlc", "ma"):
        await y.kural_yaz(slug, sink_adi(KULAKLIK, "handsfree_head_unit"))
    await y.durum()
    await y.kurallari_uygula()
    asil = y.ses.akis_tasi

    async def tasirken_sil(*arg):
        y.ses.akis_tasi = asil
        await y.kural_yaz("ma", None)
        await asil(*arg)

    await y.kural_yaz("core_vlc", None)
    y.ses.akis_tasi = tasirken_sil
    await y.durum()
    await y.kurallari_uygula()
    assert y.depo["birakilan"] == ["ma"]
    await y.kurallari_uygula()
    assert y.depo["birakilan"] == [] and (await nerede())[ma] == y.ses.durum["varsayilan"]
    # Kuralla taşınırken kuralı silinen uygulama da sonradan geri döner.
    await y.kural_yaz("ma", sink_adi(KULAKLIK, "handsfree_head_unit"))
    y.ses.akis_tasi = tasirken_sil
    await y.kurallari_uygula()
    assert y.depo["birakilan"] == ["ma"]
    for slug, cikis in (("yok", ""), ("ma", "uydurma")):
        with pytest.raises(Hata):
            await y.kural_yaz(slug, cikis)


@calistir
async def test_turkce_ad_ve_supervisor_hatasi(tmp_path):
    y = kur(tmp_path)
    await y.is_baslat(SALON, "baglan")
    y.ses.akis_ekle("core-vlc", "VLC", "Şarkı")
    d = await y.durum()
    assert "Salon Hoparlörü" in [c["aciklama"] for c in d["ses"]["cikislar"]]
    assert "(null)" not in json.dumps(d)
    await y.kural_yaz("core_vlc", "")
    y.supervisor.hata = "supervisor_yok"
    y.depo.cihaz_yaz(KULAKLIK, otomatik=True)
    await y.tur()
    await asyncio.gather(*y._gorevler)
    assert y.bluez.bul(KULAKLIK)["bagli"]  # Supervisor yokken de yeniden bağlanır


@calistir
async def test_yalniz_ble_bagli_hoparlor(tmp_path):
    y = kur(tmp_path)
    y.depo.cihaz_yaz(SALON, otomatik=True)
    y.bluez.liste[SALON]["bagli"] = True  # bağlı ama ses çıkışı yok
    await y.tur()
    assert not y._gorevler  # çıkışın oluşması için önce beklenir
    y._sessiz[SALON] -= 11
    await y.tur()
    await asyncio.gather(*y._gorevler)
    assert y.bluez.baglanma_sayisi == 1 and sink_adi(SALON) in [c["ad"] for c in y.ses.durum["cikislar"]]


@calistir
async def test_sabit_cikis_kaldirma(tmp_path):
    y = kur(tmp_path)
    bul = lambda d: next(u for u in d["uygulamalar"] if u["slug"] == "spotify")
    assert bul(await y.durum())["sabit_kayip"]
    await y.serbest_birak("spotify")
    await asyncio.gather(*y._gorevler)
    assert y.supervisor.yeniden == ["spotify"]
    son = bul(await y.durum())
    assert not son["sabit_kayip"] and not son["yenileniyor"]
    with pytest.raises(Hata):
        await y.serbest_birak("yok")


@calistir
async def test_otomatik_baglanma_ve_elle_kesme(tmp_path):
    y = kur(tmp_path)
    y.bluez.baglan_hatasi[SALON] = "ulasilamiyor"
    y.depo.cihaz_yaz(SALON, otomatik=True)
    for _ in range(3):
        await y.tur()
        await asyncio.gather(*y._gorevler)
    assert y.bluez.baglanma_sayisi == 1  # bekleme süresi dolmadan yeniden denemez
    assert y._bekleme[SALON][1] == 60
    assert not y.isler[SALON]["hata"]  # kendiliğinden deneme kullanıcıya hata göstermez
    y.bluez.baglan_hatasi.clear()
    y._bekleme.clear()
    await y.tur()
    await asyncio.gather(*y._gorevler)
    assert y.bluez.bul(SALON)["bagli"]
    await y.is_baslat(SALON, "kes")
    y._bekleme.clear()
    await y.tur()
    assert not y._gorevler and not y.bluez.bul(SALON)["bagli"]


# --- MQTT -----------------------------------------------------------------------
class SahteIstemci:
    def __init__(self):
        self.giden = {}

    def publish(self, konu, metin, retain=False):
        self.giden[konu] = metin


@calistir
async def test_mqtt(tmp_path):
    y = kur(tmp_path)
    y.mqtt = q = Mqtt(y)
    q.istemci, q.bagli, q.dil = SahteIstemci(), True, "tr"
    await y.is_baslat(KULAKLIK, "baglan")
    await y.tur()
    g, kimlik = q.istemci.giden, KULAKLIK.replace(":", "").lower()
    kesif = json.loads(g[f"homeassistant/device/btses_{kimlik}/config"])
    assert set(kesif["cmps"]) == {"baglanti", "ses", "pil"}
    assert all({"p", "unique_id"} <= set(p) for p in kesif["cmps"].values())
    assert g[f"btses/{kimlik}/baglanti"] == "ON" and g[f"btses/{kimlik}/pil"] == "80"
    await q.komut(f"btses/{kimlik}/ses/set", "35")
    await y.tur()
    assert g[f"btses/{kimlik}/ses"] == "35"
    await q.komut("btses/merkez/cikis/set", "Gece Kulaklığı")
    assert y.depo["tercih_cikis"] == sink_adi(KULAKLIK)
    for konu, metin in (("btses/x/y/set", "ON"), (f"btses/{kimlik}/ses/set", "abc"), ("a/b", "")):
        await q.komut(konu, metin)  # hatalı komut programı düşürmez
    await q.komut(f"btses/{kimlik}/baglanti/set", "OFF")
    await asyncio.gather(*y._gorevler)
    await y.tur()
    assert g[f"btses/{kimlik}/ses_hazir"] == "offline"
    await y.is_baslat(KULAKLIK, "unut")
    assert g[f"homeassistant/device/btses_{kimlik}/config"] == ""


# --- web ------------------------------------------------------------------------
@calistir
async def test_web(tmp_path):
    from aiohttp.test_utils import TestClient, TestServer

    y = kur(tmp_path)
    web_yolu = str(KOK / "web")
    async with TestClient(TestServer(uygulama(y, HalkaGunluk(), web_yolu))) as i:
        assert (await i.get("/")).status == 403  # ingress dışından erişilemez
    async with TestClient(TestServer(uygulama(y, HalkaGunluk(), web_yolu, False))) as i:
        for yol in ("/", "/stil.css", "/metin.js", "/uygulama.js", "/api/durum", "/api/gunluk"):
            assert (await i.get(yol)).status == 200, yol
        assert (await i.get("/../btses/web.py")).status in (403, 404)
        assert (await i.post("/api/tarama", json={"acik": True})).status == 403
        b = {"X-Btses": "1"}

        async def yolla(yol, veri):
            return (await i.post(f"/api/{yol}", json=veri, headers=b)).status

        assert await yolla("tarama", {"acik": True}) == 200
        assert await yolla("cihaz", {"mac": MUTFAK, "islem": "eslestir"}) == 200
        await asyncio.gather(*y._gorevler)
        ad = sink_adi(MUTFAK)
        assert await yolla("cikis", {"ad": ad, "yuzde": 40}) == 200
        assert await yolla("cikis", {"ad": ad, "dene": True}) == 200
        assert await yolla("cikis", {"ad": ad, "varsayilan": True}) == 200
        assert await yolla("cihaz-ayar", {"mac": MUTFAK, "ad": "  <b>Yeni</b>  ad "}) == 200
        assert y.bluez.bul(MUTFAK)["ad"] == "<b>Yeni</b> ad"
        assert await yolla("ayar", {"tekrar_sn": 60, "dil": "en", "mqtt": False}) == 200
        for yol, veri in (
            ("cihaz", {"mac": MUTFAK, "islem": "__init__"}), ("cihaz", {"mac": "x", "islem": "kes"}),
            ("cikis", {"ad": "--help", "yuzde": 5}), ("cikis", {}), ("akis", {"id": "1", "yuzde": 5}),
            ("ayar", {"tekrar_sn": 1}), ("ayar", {"dil": "xx"}), ("bakim", {"islem": "sil"}),
            ("kural", {"slug": "yok", "cikis": None}), ("cihaz", []),
        ):
            assert await yolla(yol, veri) == 400, (yol, veri)
        tani = await (await i.get("/api/tani")).text()
        assert MUTFAK not in tani and "Yeni" not in tani and "XX:XX:XX" in tani


def test_surumler_ayni():
    kok = pathlib.Path(__file__).parents[1] / "bluetooth_ses"
    surum = re.search(r'version: "(.+)"', (kok / "config.yaml").read_text("utf-8"))[1]
    assert f"## {surum}" in (kok / "CHANGELOG.md").read_text("utf-8")
    assert bt_mac(sink_adi(SALON)) == SALON and bt_mac("alsa_output.x") == ""
