# Bluetooth Ses · Home Assistant

[![Depoyu Home Assistant'a ekle](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fumit-akin%2FHomeAssistantBluetoothSes)
![Sürüm](https://img.shields.io/badge/s%C3%BCr%C3%BCm-0.9.0%20deneme-0277bd) ![Mimari](https://img.shields.io/badge/mimari-aarch64%20%7C%20amd64-555) ![Lisans](https://img.shields.io/badge/lisans-MIT-2e7d32)

<img src="bluetooth_ses/icon.png" align="right" width="96" alt="Bluetooth Ses simgesi">

Home Assistant OS üzerinde Bluetooth **hoparlör, kulaklık ve ses sistemlerini** terminal kullanmadan, arayüzden ekleyin. Cihazı ses çıkışı yapın ve hangi uygulamanın hangi hoparlörden çalacağını seçin: VLC salondan, Music Assistant mutfaktan çalsın.

**[English summary below](#english)**

<p align="center"><img src="docs/tanitim.gif" width="400" alt="Beş adımda kullanım: eşleştirme modu, tarama, bağlanma, uygulamaya hoparlör seçme, sonuç"></p>

> **Deneme sürümü.** Kurulum, tarama, MQTT bağlantısı ve (sanal ses çıkışlarıyla) uygulama yönlendirme Raspberry Pi 5 + TP-Link UB500 üzerinde denendi. Gerçek bir hoparlörle eşleştirme, ses çalma, otomatik bağlanma ve pil bilgisi ile ses hizmetini yeniden başlatma ve Bluetooth'u kapatıp açma düğmeleri henüz **denenmedi**. Sonucunuzu [Issues](https://github.com/umit-akin/HomeAssistantBluetoothSes/issues) bölümünde paylaşırsanız sevinirim.

*Bu sayfadaki görüntüler, örnek cihazlarla çalışan deneme kipinden alınmıştır.*

**İçindekiler:** [Arayüz](#arayüz) · [Gerekenler](#gerekenler) · [Kurulum](#kurulum) · [Kullanım](#kullanım) · [Otomasyonlar](#otomasyonlar) · [Nasıl çalışır?](#nasıl-çalışır) · [Sorun giderme](#sorun-giderme) · [Bilinen sınırlar](#bilinen-sınırlar) · [Geliştirme](#geliştirme) · [English](#english)

## Arayüz

![Bluetooth Ses arayüzünün tamamı](docs/arayuz.png)

| Bölüm | Ne yapar? |
|---|---|
| **Cihazlarım** | Bağlan, bağlantıyı kes, yeniden adlandır, unut, ses dene. Destekleyen cihazlarda pil düzeyi ve kodek görünür. |
| **Yeni cihaz ekle** | Tarar, ses cihazlarını süzer, tek düğmeyle eşleştirip bağlar. |
| **Ses çıkışları** | Varsayılan çıkışı seçer ve hatırlar, ses düzeyini ayarlar, sessize alır. |
| **Hangi uygulama nereden çalsın?** | Her uygulamaya ayrı hoparlör seçer. Uygulama yeniden başlatılmaz. |
| **⚙ Geliştirici** | Adaptör seçimi, bağlanma aralığı, dil, MQTT, canlı günlük, tanı dosyası ve onarım düğmeleri. |

Arayüz Türkçe ve İngilizcedir. Bilgisayara, telefona, açık ve koyu temaya uyar:

| Koyu tema | Telefon |
|:---:|:---:|
| <img src="docs/arayuz-koyu.png" width="560" alt="Koyu temada arayüz"> | <img src="docs/telefon.png" width="250" alt="Telefonda arayüz"> |

## Gerekenler

- Home Assistant **OS** (Supervisor, PulseAudio ve BlueZ ile gelir). Container/Core kurulumunda çalışmaz.
- 64 bit cihaz: Raspberry Pi 4/5 (`aarch64`) veya PC (`amd64`).
- Klasik Bluetooth destekli adaptör. TP-Link UB500 tanınıyor ve tarama yapıyor; Pi'nin dahili adaptörü de seçilebilir.
- İsteğe bağlı: Mosquitto broker ve MQTT entegrasyonu (varlıklar ve otomasyonlar için).

## Kurulum

**1. Yedek alın.** Ayarlar → Sistem → Yedekler.

**2. Depoyu ekleyin.** En kolayı bu düğme:

[![Depoyu Home Assistant'a ekle](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fumit-akin%2FHomeAssistantBluetoothSes)

Elle eklemek için Ayarlar → **Uygulamalar** (eski adıyla Eklentiler) → Uygulama mağazası → sağ üstteki ⋮ → **Depolar** yolunu izleyin ve şu adresi yapıştırın:

```
https://github.com/umit-akin/HomeAssistantBluetoothSes
```

**3. Yükleyin.** Mağazada **Bluetooth Ses**'i açıp **Yükle**'ye basın. Uygulama cihazınızda derlenir; ilk kurulum birkaç dakika sürebilir.

**4. Ayarlayıp başlatın.** Uygulama sayfasında şu seçenekleri açın, sonra **Başlat**'a basın:

| Seçenek | Neden? |
|---|---|
| **Önyüklemede başlat** | Home Assistant açılınca hoparlörler kendiliğinden bağlansın. |
| **Gözetim** (Watchdog) | Uygulama çökerse yeniden başlasın. |
| **Kenar çubuğunda göster** | Arayüze tek tıkla ulaşın. |

**5. Arayüzü açın.** Kenar çubuğunda **Bluetooth Ses**'e veya uygulama sayfasında **Web arayüzünü aç**'a basın. Arayüzü yalnızca yönetici hesapları görür.

*Kaldırmak isterseniz* önce Geliştirici kartından MQTT'yi kapatın; yoksa oluşturduğu varlıklar Home Assistant'ta kalır.

## Kullanım

### 1. Hoparlörü ekleyin

<img src="docs/02-tarama.png" width="600" alt="Tarama sırasında bulunan hoparlör ve Eşleştir ve bağlan düğmesi">

1. Hoparlörü **eşleştirme moduna** alın. Genellikle Bluetooth düğmesi, ışık yanıp sönene kadar basılı tutulur.
2. Daha önce bağlandığı telefonun Bluetooth'unu kapatın; yoksa hoparlör telefona dönebilir.
3. **Tara**'ya basın. Tarama 40 saniye sürer, düğmede geri sayım görünür. Çubuklar sinyal gücünü gösterir.
4. Cihazın yanındaki **Eşleştir ve bağlan**'a basın.

Hoparlör listede yoksa **Ses cihazı olmayanları da göster** kutusunu işaretleyip yeniden tarayın.

### 2. Sesi deneyin, cihazı yönetin

<img src="docs/03-cihazlarim.png" width="600" alt="Cihazlarım kartı: iki bağlı hoparlör ve bağlı olmayan bir kulaklık">

| Düğme | Görevi |
|---|---|
| **Ses dene** | Önce sol, sonra sağ, sonra iki kanaldan nota çalar. |
| **Varsayılan yap** | Özel çıkışı olmayan bütün uygulamalar bu cihazdan çalar. |
| **Yeniden adlandır** | "JBL Go 3" yerine "Mutfak" yazın; ses çıkışları listesinde de bu ad görünür. |
| **Unut** | Eşleştirmeyi siler. |
| **Otomatik bağlan** | Cihaz açılınca veya Home Assistant yeniden başlayınca bağlanmayı dener. Ulaşılamayan cihazda deneme aralığı en çok 5 dakikaya uzar. |

**Bağlantıyı kes** dediğiniz cihaza, siz **Bağlan** deyene veya **Otomatik bağlan**'ı yeniden açana kadar dokunulmaz.

### 3. Varsayılan çıkışı ve ses düzeyini seçin

<img src="docs/04-ses-cikislari.png" width="600" alt="Ses çıkışları kartı: her hoparlör için ses düzeyi ve varsayılan seçimi">

USB ses kartı ve HDMI gibi diğer çıkışlar da burada görünür. Seçtiğiniz varsayılan hatırlanır: hoparlör kapanıp açılınca yeniden varsayılan olur. **Seçimi sisteme bırak** derseniz son bağlanan cihaz varsayılan olur.

### 4. Her uygulamaya hoparlör seçin

<img src="docs/05-uygulamalar.png" width="600" alt="VLC kulaklığa, Music Assistant mutfağa yönlendirilmiş">

> Önce uygulamanın Home Assistant'taki **ses çıkışı** ayarını **Varsayılan** bırakın. Orada başka bir çıkış sabitlenmişse hoparlör kapalıyken ses o çıkıştan gelir.

Seçim anında uygulanır, uygulama yeniden başlatılmaz. Hangi satırı seçeceğinizden emin değilseniz müziği başlatın: sesi açan uygulamanın altında **Ses çalıyor** yazar. Üç tür seçim vardır:

| Seçim | Sonuç |
|---|---|
| **Uygulamanın kendi seçimi** | Bluetooth Ses bu uygulamaya karışmaz. |
| **Varsayılan çıkış** | Ses her zaman varsayılan çıkıştan gelir. |
| **Bir hoparlör** | Ses o hoparlörden gelir. |

**Hoparlör kapanırsa ne olur?** Ses varsayılan çıkışa geçer, hoparlör yeniden bağlanınca geri döner. Aşağıda Gece Kulaklığı kapalı ve VLC geçici olarak Salon Hoparlörü'nden çalıyor:

<img src="docs/06-hoparlor-kapali.png" width="600" alt="Kulaklık bağlı değilken VLC'nin sesi Salon Hoparlörü'nden geliyor">

**Kırmızı uyarı ne demek?** O uygulamanın Home Assistant'taki ses çıkışı ayarı, şu anda bulunmayan bir çıkışa sabitlenmiştir. **Varsayılana çevir** ayarı düzeltir ve çalışıyorsa uygulamayı yeniden başlatır. Onaylamadan hiçbir uygulamanın ayarı değişmez.

### 5. Geliştirici kartı

<img src="docs/07-gelistirici.png" width="800" alt="Geliştirici kartı: ayarlar, donanım bilgisi, onarım düğmeleri ve canlı günlük">

- **Bluetooth adaptörü:** USB ve dahili adaptör arasında seçim yapar.
- **Otomatik bağlanma aralığı, dil ve MQTT** ayarları burada durur.
- **Ses hizmetini yeniden başlat:** hoparlör bağlandığı hâlde ses çıkışı oluşmuyorsa kullanın. Çalan sesler kesilir.
- **Bluetooth'u kapat:** takılan adaptörü toparlamak için kapatıp açın. Aynı adaptörü kullanan Bluetooth algılayıcıları da durur.
- **Tanı dosyasını indir:** cihaz adları çıkarılmış, adresleri kısmen gizlenmiş durum bilgisi. Hata bildirirken ekleyin.
- **Günlüğü kopyala:** aşağıda canlı akan günlüğü panoya alır. Metin gizlenmez, paylaşmadan önce okuyun.

## Otomasyonlar

MQTT kuruluysa her cihaz için varlıklar kendiliğinden oluşur:

| Varlık | Görevi |
|---|---|
| Bağlantı (`switch`) | Hoparlöre bağlanır, bağlantıyı keser |
| Ses düzeyi (`number`) | 0–100; hoparlör bağlıyken kullanılabilir |
| Pil (`sensor`) | Cihaz pil bilgisini gönderiyorsa |
| Varsayılan çıkış (`select`) | Sistemin varsayılan ses çıkışı |

**Konuşma veya müzik çalmak için** ayrıca `media_player` varlığı sağlayan bir uygulama gerekir. En kolayı resmi **VLC** uygulamasıdır:

1. VLC uygulamasını kurup başlatın.
2. Ayarlar → Cihazlar ve hizmetler sayfasında bulunan **VLC media player via Telnet** entegrasyonunu onaylayın; `media_player` varlığı böyle oluşur.
3. Bluetooth Ses'te VLC için hoparlörü seçin.
4. Sesi VLC'nin varlığına gönderin. Konuşma için ayrıca bir TTS entegrasyonu (ör. Google Translate) gerekir.

Music Assistant'ta sesi Local Audio uygulaması çalıyorsa listeden **Local Audio** satırını seçin.

Örnek: sabah hoparlörü bağla, sesi ayarla ve konuş. Varlık adlarını kendinizinkiyle değiştirin.

```yaml
alias: Sabah duyurusu
triggers:
  - trigger: time
    at: "07:30:00"
actions:
  - action: switch.turn_on
    target:
      entity_id: switch.salon_hoparloru_baglanti
  - delay: "00:00:15"
  - action: number.set_value
    target:
      entity_id: number.salon_hoparloru_ses_duzeyi
    data:
      value: 35
  - action: tts.speak
    target:
      entity_id: tts.google_translate_tr_com_tr
    data:
      media_player_entity_id: media_player.vlc_telnet
      message: Günaydın, kahve hazır.
```

## Nasıl çalışır?

```mermaid
flowchart LR
  A[Arayüz] --> B[Bluetooth Ses]
  M[MQTT varlıkları] <--> B
  B -- D-Bus --> Z[BlueZ] --> H((Hoparlör))
  B -- yönlendirme --> P[HA ses sistemi<br>PulseAudio]
  V[VLC, Music Assistant...] --> P --> Z
```

Bir uygulamanın sesi nereden çıkacağını şöyle bulur:

```mermaid
flowchart TD
  S[Uygulama ses açtı] --> K{Hoparlör<br>seçilmiş mi?}
  K -- Hayır --> D[Kendi ayarındaki çıkış<br>veya varsayılan]
  K -- Evet --> B{Hoparlör<br>bağlı mı?}
  B -- Evet --> H[Seçilen hoparlör]
  B -- Hayır --> V[Varsayılan çıkış]
  V -. hoparlör bağlanınca .-> H
```

Home Assistant'ın kendi BlueZ ve PulseAudio hizmetlerini kullanır; sisteme sürücü kurmaz. Arayüz yalnızca Home Assistant üzerinden açılır, ağa bağlantı noktası açmaz ve internete veri göndermez.

## Sorun giderme

| Belirti | Çözüm |
|---|---|
| Cihaz taramada çıkmıyor | Eşleştirme modunda olduğundan emin olun, telefonun Bluetooth'unu kapatın. |
| "Cihaza ulaşılamadı" | Hoparlör kapalı, uzak veya başka cihaza bağlı. |
| "Cihaz eski eşleşmeyi unutmuş" | **Unut** deyip yeniden eşleştirin. |
| Bağlandı ama ses çıkışı yok | Bağlantıyı kesip yeniden bağlayın. Olmazsa Geliştirici → **Ses hizmetini yeniden başlat**. |
| Ses kesik kesik | USB adaptörü kısa bir uzatma kablosuyla USB 3 bağlantı noktasından ve cihazın arkasından uzaklaştırın. |
| Uygulama listede yok | Yalnızca Home Assistant ses sistemini kullanan uygulamalar listelenir. |

Güvenlik, gizlilik ve diğer ayrıntılar: **[Ayrıntılı kılavuz](bluetooth_ses/DOCS.md)**

## Bilinen sınırlar

- Yalnızca ses **gönderir**. Telefondan HA'ya müzik aktarma ve kulaklık mikrofonu desteklenmez.
- Kodek, HA ses sistemi ne sunuyorsa odur (genellikle SBC). LE Audio yoktur.
- Aynı müziği birden çok hoparlörde eşzamanlı çalmaz.
- Tarama ve bağlanma denemeleri, aynı adaptörü kullanan BLE algılayıcılarını kısa süre geciktirebilir.
- PIN girişi isteyen cihazlardan yalnızca PIN'i `0000` olanlar eşleşir.

## Geliştirme

```
pip install -r bluetooth_ses/requirements.txt pytest
python -m pytest testler      # donanım gerekmez
python testler/sahte.py       # örnek cihazlarla arayüz: http://127.0.0.1:8098
```

Hata bildirirken Geliştirici kartındaki **tanı dosyasını** ekleyin.

## English

![Bluetooth Ses interface in English](docs/arayuz-en.png)

*Screenshot taken in demo mode with sample devices.*

> **Beta.** Installation, scanning, the MQTT connection and app routing (with virtual outputs) were tested on a Raspberry Pi 5 with a TP-Link UB500. Pairing with a real speaker, playback, auto-reconnect, battery level, and the audio service restart and Bluetooth on/off buttons have **not been tested yet**. Feedback is welcome in Issues.

**Bluetooth Ses** ("Bluetooth Audio") is a Home Assistant OS app (add-on) for managing Bluetooth speakers and headphones from the sidebar.

- Scan, pair, connect, rename and forget devices; optional automatic reconnection
- Pick and remember the default output, set volume, play a left/right test sound
- Route each app (VLC, Music Assistant, …) to its own speaker live, without restarting it; falls back to the default output when the speaker is off
- Optional MQTT entities: connection switch, volume, battery, default output
- Developer card: adapter choice, live log, masked diagnostics, audio service restart
- Turkish and English interface

**Install:** Settings → Apps → Store → ⋮ → Repositories → add `https://github.com/umit-akin/HomeAssistantBluetoothSes`, then install **Bluetooth Ses**. It is built on your device, so the first install takes a few minutes. Turn on **Start on boot**, **Watchdog** and **Show in sidebar**, then press **Start**. Take a backup first.

**Requirements:** Home Assistant OS on a 64-bit device (`aarch64` or `amd64`) and a Bluetooth Classic adapter. Keep each app's own audio output setting in Home Assistant on **Default**.

**Limits:** playback only (no microphone, no phone-to-HA streaming), no LE Audio, no multi-speaker sync.

## Lisans

[MIT](LICENSE) · Geliştiren: Ümit AKIN
