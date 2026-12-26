# Bluetooth Ses · Home Assistant

[![Depoyu Home Assistant'a ekle](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fumit-akin%2FHomeAssistantBluetoothSes)
![Sürüm](https://img.shields.io/badge/s%C3%BCr%C3%BCm-0.9.0%20deneme-0277bd) ![Mimari](https://img.shields.io/badge/mimari-aarch64%20%7C%20amd64-555) ![Lisans](https://img.shields.io/badge/lisans-MIT-2e7d32)

Home Assistant OS üzerinde Bluetooth **hoparlör, kulaklık ve ses sistemlerini** terminal kullanmadan, arayüzden ekleyin. Cihazı ses çıkışı yapın ve hangi uygulamanın hangi hoparlörden çalacağını seçin.

**[English summary below](#english)**

![Bluetooth Ses arayüzü](docs/arayuz.png)

*Görüntü, örnek cihazlarla çalışan deneme kipinden alınmıştır.*

> **Deneme sürümü.** Kurulum, tarama, MQTT bağlantısı ve (sanal ses çıkışlarıyla) uygulama yönlendirme Raspberry Pi 5 + TP-Link UB500 üzerinde denendi. Gerçek bir hoparlörle eşleştirme, ses çalma, otomatik bağlanma ve pil bilgisi henüz **denenmedi**. Sonucunuzu [Issues](https://github.com/umit-akin/HomeAssistantBluetoothSes/issues) bölümünde paylaşırsanız sevinirim.

## Özellikler

| Bölüm | Ne yapar? |
|---|---|
| **Cihazlarım** | Bağlan, bağlantıyı kes, yeniden adlandır, unut, ses dene. Destekleyen cihazlarda pil düzeyi ve kodek görünür. |
| **Yeni cihaz ekle** | Tarar, ses cihazlarını süzer, tek düğmeyle eşleştirip bağlar. |
| **Otomatik bağlan** | Hoparlör açılınca veya Home Assistant yeniden başlayınca kendiliğinden bağlanır. Elle kestiğiniz cihaza siz isteyene kadar dokunmaz. |
| **Ses çıkışları** | Varsayılan çıkışı seçer ve hatırlar, ses düzeyini ayarlar, sessize alır. |
| **Hangi uygulama nereden çalsın?** | VLC bir hoparlörden, Music Assistant başka bir hoparlörden çalabilir. Uygulama yeniden başlatılmaz. Hoparlör kapanırsa ses varsayılan çıkışa düşer. |
| **Home Assistant varlıkları** | MQTT kuruluysa her cihaz için bağlantı anahtarı, ses düzeyi ve (varsa) pil algılayıcısı; ayrıca varsayılan çıkış seçicisi. |
| **⚙ Geliştirici** | Adaptör seçimi, bağlanma aralığı, dil, canlı günlük, adresleri gizlenmiş tanı dosyası, ses hizmetini yeniden başlatma, Bluetooth'u kapatıp açma. |

Arayüz Türkçe ve İngilizcedir; açık ve koyu temaya, telefona ve bilgisayara uyar.

## Gerekenler

- Home Assistant **OS** (Supervisor, PulseAudio ve BlueZ ile gelir). Container/Core kurulumunda çalışmaz.
- 64 bit cihaz: Raspberry Pi 4/5 (`aarch64`) veya PC (`amd64`).
- Klasik Bluetooth destekli adaptör. TP-Link UB500 tanınıyor ve tarama yapıyor; Pi'nin dahili adaptörü de seçilebilir.
- İsteğe bağlı: Mosquitto broker ve MQTT entegrasyonu (varlıklar için).

## Kurulum

1. Önce **yedek alın:** Ayarlar → Sistem → Yedekler.
2. Yukarıdaki mavi düğmeye basın. Ya da Ayarlar → Uygulamalar (eski adıyla Eklentiler) → Mağaza → ⋮ → **Depolar** bölümüne şunu ekleyin:
   ```
   https://github.com/umit-akin/HomeAssistantBluetoothSes
   ```
3. Listeden **Bluetooth Ses**'i açıp **Yükle**'ye basın. Uygulama cihazınızda derlenir, birkaç dakika sürebilir.
4. **Başlat**'a basın; **Kenar çubuğunda göster** ve **Watchdog** seçeneklerini açın.

## İlk hoparlör

1. Hoparlörü eşleştirme moduna alın ve telefonunuzdan bağlantısını kesin.
2. **Tara** → cihazın yanındaki **Eşleştir ve bağlan**.
3. **Ses dene**: önce sol, sonra sağ, sonra iki kanaldan nota duyulur.
4. **Varsayılan yap** deyin ya da alttan uygulama başına hoparlör seçin.

**Otomasyondan ses çalmak için** `media_player` varlığı sağlayan bir uygulama gerekir. En kolayı resmi **VLC** uygulamasıdır: kurun, bu arayüzde VLC için hoparlörü seçin, sonra TTS veya müziği VLC'nin `media_player` varlığına gönderin. Music Assistant kullanıyorsanız onun Local Audio uygulaması da aynı şekilde yönlendirilebilir.

## Nasıl çalışır?

```mermaid
flowchart LR
  A[Arayüz] --> B[Bluetooth Ses]
  M[MQTT varlıkları] <--> B
  B -- D-Bus --> Z[BlueZ] --> H((Hoparlör))
  B -- yönlendirme --> P[HA ses sistemi<br>PulseAudio]
  V[VLC, Music Assistant...] --> P --> Z
```

Home Assistant'ın kendi BlueZ ve PulseAudio hizmetlerini kullanır; sisteme sürücü kurmaz. Diğer uygulamaların ayarını yalnızca siz **Varsayılana çevir** derseniz değiştirir.

## Bilinen sınırlar

- Yalnızca ses **gönderir**. Telefondan HA'ya müzik aktarma ve kulaklık mikrofonu desteklenmez.
- Kodek, HA ses sistemi ne sunuyorsa odur (genellikle SBC). LE Audio yoktur.
- Aynı müziği birden çok hoparlörde eşzamanlı çalmaz.
- Tarama ve bağlanma denemeleri, aynı adaptörü kullanan BLE algılayıcılarını kısa süre geciktirebilir.
- PIN girişi isteyen cihazlardan yalnızca PIN'i `0000` olanlar eşleşir.

Sorun giderme, güvenlik ve varlık ayrıntıları: **[Ayrıntılı kılavuz](bluetooth_ses/DOCS.md)**

## Geliştirme

```
pip install -r bluetooth_ses/requirements.txt pytest
python -m pytest testler      # donanım gerekmez
python testler/sahte.py       # örnek cihazlarla arayüz: http://127.0.0.1:8098
```

Hata bildirirken Geliştirici kartındaki **tanı dosyasını** ekleyin.

## English

> **Beta.** Installation, scanning, the MQTT connection and app routing (with virtual outputs) were tested on a Raspberry Pi 5 with a TP-Link UB500. Pairing with a real speaker, playback, auto-reconnect and battery level have **not been tested yet**. Feedback is welcome in Issues.

**Bluetooth Ses** ("Bluetooth Audio") is a Home Assistant OS app (add-on) for managing Bluetooth speakers and headphones from the sidebar.

- Scan, pair, connect, rename and forget devices; optional automatic reconnection
- Pick and remember the default output, set volume, play a left/right test sound
- Route each app (VLC, Music Assistant, …) to its own speaker live, without restarting it; falls back to the default output when the speaker is off
- Optional MQTT entities: connection switch, volume, battery, default output
- Developer card: adapter choice, live log, masked diagnostics, audio service restart
- Turkish and English interface

**Install:** Settings → Apps → Store → ⋮ → Repositories → add `https://github.com/umit-akin/HomeAssistantBluetoothSes`, then install **Bluetooth Ses**. It is built on your device, so the first install takes a few minutes. Take a backup first.

**Limits:** playback only (no microphone, no phone-to-HA streaming), no LE Audio, no multi-speaker sync.

## Lisans

[MIT](LICENSE) · Geliştiren: Ümit AKIN
