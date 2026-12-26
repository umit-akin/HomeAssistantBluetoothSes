"""Supervisor API istemcisi (yalnızca gereken uçlar)."""
import asyncio
import logging
import time

import aiohttp

from .ortak import Hata

LOG = logging.getLogger("btses.supervisor")


class Supervisor:
    def __init__(self, jeton, adres="http://supervisor"):
        self.jeton = jeton
        self.adres = adres
        self.oturum = None
        self._uygulamalar = []
        self._okuma = -1e9
        self._kilit = asyncio.Lock()

    async def _iste(self, metot, yol, govde=None, sure=15):
        if self.oturum is None:
            self.oturum = aiohttp.ClientSession(
                headers={"Authorization": f"Bearer {self.jeton}"}
            )
        try:
            async with self.oturum.request(
                metot, self.adres + yol, json=govde, timeout=aiohttp.ClientTimeout(total=sure)
            ) as yanit:
                veri = await yanit.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as hata:
            raise Hata("supervisor_yok", str(hata)[:200]) from None
        if not isinstance(veri, dict) or veri.get("result") != "ok":
            mesaj = veri.get("message", "") if isinstance(veri, dict) else ""
            raise Hata("supervisor_hatasi", str(mesaj)[:200])
        return veri.get("data") or {}

    async def surum(self):
        return (await self._iste("GET", "/addons/self/info")).get("version", "?")

    async def bilgi(self):
        return await self._iste("GET", "/info")

    async def mqtt(self):
        return await self._iste("GET", "/services/mqtt")

    async def ses_yeniden(self):
        await self._iste("POST", "/audio/restart", sure=120)

    async def cikisi_serbest_birak(self, slug):
        """Uygulamanın HA'daki sabit ses çıkışını "Varsayılan"a döndürür."""
        await self._iste("POST", f"/addons/{slug}/options", {"audio_output": None})
        self._okuma = -1e9

    async def uygulama_yeniden(self, slug):
        await self._iste("POST", f"/addons/{slug}/restart", sure=180)
        self._okuma = -1e9

    async def uygulamalar(self, taze=60):
        """Ses sistemini kullanan kurulu uygulamalar (kısa süre önbellekte)."""
        async with self._kilit:
            if time.monotonic() - self._okuma < taze:
                return self._uygulamalar
            liste, ben = await asyncio.gather(
                self._iste("GET", "/addons"), self._iste("GET", "/addons/self/info")
            )
            sinir = asyncio.Semaphore(4)

            async def oku(slug):
                async with sinir:
                    try:
                        return await self._iste("GET", f"/addons/{slug}/info")
                    except Hata as hata:
                        LOG.debug("%s okunamadı: %s", slug, hata)
                        return {}

            bilgiler = await asyncio.gather(
                *(oku(e["slug"]) for e in liste.get("addons", []) if e["slug"] != ben.get("slug"))
            )
            self._uygulamalar = sorted(
                (
                    {
                        "slug": b["slug"], "ad": b.get("name", b["slug"]),
                        "makine": b.get("hostname", ""),
                        "calisiyor": b.get("state") == "started",
                        "sabit_cikis": b.get("audio_output") or "",
                    }
                    for b in bilgiler if b.get("audio")
                ),
                key=lambda u: u["ad"].lower(),
            )
            self._okuma = time.monotonic()
            return self._uygulamalar

    async def kapat(self):
        if self.oturum:
            await self.oturum.close()
