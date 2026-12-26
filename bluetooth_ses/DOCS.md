# Bluetooth Ses kılavuzu

## Günlük kullanım

**Eşleştirme.** Cihazı eşleştirme moduna alın, **Tara**'ya basın, **Eşleştir ve bağlan** deyin. Tarama 40 saniye sürer. Cihaz listede yoksa "Ses cihazı olmayanları da göster" kutusunu işaretleyip yeniden tarayın.

**Varsayılan çıkış.** Özel çıkışı olmayan bütün uygulamalar bunu kullanır. Seçtiğiniz hoparlör kapanıp açıldığında yeniden varsayılan yapılır. "Seçimi sisteme bırak" derseniz son bağlanan cihaz varsayılan olur.

**Uygulama çıkışı.** Üç tür seçim vardır:

| Seçim | Sonuç |
|---|---|
| Uygulamanın kendi seçimi | Bluetooth Ses bu uygulamaya karışmaz. Daha önce yönlendirildiyse sesi bir kez kendi çıkışına döndürülür. |
| Varsayılan çıkış | Uygulamanın sesi her zaman varsayılan çıkışta tutulur. |
| Bir hoparlör | Ses o hoparlöre yönlendirilir. Kapalıysa varsayılandan çalar, açılınca geri döner. |

Home Assistant'ın uygulama sayfasındaki "Ses çıkışı" ayarını **Varsayılan** bırakın. Orada sabitlenen çıkış kapalıysa veya sökülmüşse uygulama ses açamaz. Arayüz bunu uyarı olarak gösterir; **Varsayılana çevir** düğmesi ayarı düzeltir ve uygulamayı yeniden başlatır.

**Otomatik bağlan.** Koparsa seçtiğiniz aralıkla dener; ulaşılamayan cihazda aralık en çok 5 dakikaya uzar. "Bağlantıyı kes" dediğiniz cihaz, "Bağlan" deyene kadar rahat bırakılır.

## Home Assistant varlıkları (MQTT)

Mosquitto broker ve MQTT entegrasyonu kuruluysa varlıklar kendiliğinden oluşur:

| Varlık | Görevi |
|---|---|
| Bağlantı (switch) | Hoparlöre bağlanır / bağlantıyı keser |
| Ses düzeyi (number) | 0–100; hoparlör bağlıyken kullanılabilir |
| Pil (sensor) | Cihaz pil bilgisini gönderiyorsa |
| Varsayılan çıkış (select) | Sistemin varsayılan ses çıkışı |

Örnek otomasyon (varlık adlarını kendinizinkiyle değiştirin):

```yaml
alias: Sabah hoparlörü aç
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
```

İstemiyorsanız Geliştirici kartından MQTT'yi kapatın; varlıklar kaldırılır. Uygulamayı tamamen kaldıracaksanız önce MQTT'yi buradan kapatın; yoksa varlıklar Home Assistant'ta kalır.

## Sorun giderme

| Belirti | Çözüm |
|---|---|
| Cihaz taramada çıkmıyor | Eşleştirme modunda mı, telefona mı bağlı? Telefonun Bluetooth'unu kapatıp deneyin. |
| "Cihaza ulaşılamadı" | Hoparlör kapalı, uzak veya başka cihaza bağlı. |
| "Cihaz eski eşleşmeyi unutmuş" | **Unut** deyip yeniden eşleştirin. |
| Bağlandı ama ses çıkışı yok | Bağlantıyı kesip yeniden bağlayın. Olmazsa Geliştirici → **Ses hizmetini yeniden başlat**. |
| Ses kesik kesik | Adaptörü USB 3 bağlantı noktasından ve cihazın arkasından uzağa, kısa bir uzatma kablosuyla alın. BLE algılayıcılarınız çoksa dahili ve USB adaptörü ayrı işlere ayırın. |
| Uygulama listede yok | Yalnızca HA ses sistemini kullanan uygulamalar listelenir. |

Günlük için Geliştirici kartına bakın. Daha çok ayrıntı gerekiyorsa uygulama yapılandırmasında günlük seviyesini `debug` yapın.

## Güvenlik ve gizlilik

- Arayüz yalnızca Home Assistant üzerinden (ingress) açılır; ağa bağlantı noktası açmaz. Kenar çubuğunda yalnızca yöneticilere görünür.
- Ayrıcalıklı kip kullanmaz ve kendi AppArmor profiliyle çalışır. Uygulama listesini okumak, siz istediğinizde bir uygulamanın sabit ses çıkışını kaldırmak ve ses hizmetini yeniden başlatmak için Supervisor'da `manager` yetkisi ister.
- Eşleştirme isteğini yalnızca siz başlattıysanız onaylar; dışarıdan gelen istekleri kabul etmez.
- İnternete veri göndermez. Tanı dosyasında adreslerin son yarısı, cihaz adları ve komşu cihazlar gizlenir. Günlük metni maskelenmez; paylaşmadan önce okuyun.

## English quick guide

Put the speaker in pairing mode, press **Scan**, then **Pair and connect**. Use **Make default** for system-wide output or choose a speaker per app under **Which app plays where?**. Keep each app's own "Audio output" setting in Home Assistant on **Default**: an app pinned there to a Bluetooth speaker fails while the speaker is off. To play from automations, use an app that provides a `media_player`, such as VLC, and route it to your speaker. Change the language on the Developer card.
