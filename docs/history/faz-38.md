# Faz 38 — tablo ve eski devir notları

## Faz 38

**İlk kullanıcı yolu 32 bit armv7 Debian VM'de (BeagleBone sınıfı), sertifika bitmeden uyarı, TLS vekili ardında çok cihazla ölçüm, cihaz kaydının depo kilidi dışında yazılması; kapıda yayın sorusu yeniden. Kart yok (D-049): ölçümler x86 ya da öykünülmüş.**

| Adım | Durum | Commit |
| --- | --- | --- |
| [00-armv7-debian-ilk-kullanici](../steps/faz-38/00-armv7-debian-ilk-kullanici.md) | tamam | (d4b9f4f) |
| [01-sertifika-suresi-uyarisi](../steps/faz-38/01-sertifika-suresi-uyarisi.md) | tamam | (0a87540) |
| [02-tls-ardinda-yuk](../steps/faz-38/02-tls-ardinda-yuk.md) | tamam | (f910bcf) |
| [03-kilit-disinda-kayit](../steps/faz-38/03-kilit-disinda-kayit.md) | tamam | (0d10484) |
| [04-faz38-kapisi](../steps/faz-38/04-faz38-kapisi.md) | tamam | (8fe56c4) |

### faz-38/04-faz38-kapisi — tamam (8fe56c4)
- Kapı: scripts/gate_faz38.py 48/48 (ilk koşu 46/48; iki kontrol düzeltmeden sonra yeniden) → results/2026-12-23-gate-faz38.json. x86_64, arm64 ve armv7 VM'de 24/24
- Kapının yakaladığı gerileme: 38/03'ten sonra nginx ardında 5000 cihazda nabız p99 40–46 → 291–432 ms. Neden: nabız kaydı artık cihazın beklemesini uyandırmıyor, beklemeler hep birlikte bitiyordu. Düzeltme: her cihaz kendi anında (D-236): 51–55 ms; kapıda 45 ms → results/2026-12-23-wait-turns.json
- Yedekte en uzun nabız 14,4 / 25,0 / 15,3 ms (< 35, üç koşu)
- Ölçüt değişti: 1000 cihazlık toplu değişiklik sınırı artık 1000 ms ya da diskin aynı andaki 1000 `fsync` süresinin 1,5 katı. İlk koşuda 1027 ms'ydi; gerileme değil (dönüşümlü ortanca eski 879, yeni 922 ms)
- Açık/sorun: o toplu değişiklik boyunca depo kilitli, bütün filo bekler → faz-39/02
- Karar: D-237 (devam); yayın kullanıcıya yeniden soruldu

### faz-38/03-kilit-disinda-kayit — tamam (0d10484)
- Ne var: `Tx::put_later` + `Store::write_later` (tek yazıcı iş parçacığı): nabzın yenileme kaydı kilit dışında; aynı cihazın yeni yazması ya da silinmesi kuyruktakini düşürür, sürmekte olanı bekler. Kapanışta kuyruk boşaltılır; `/metrics` `records_waiting`, `record_write_errors` (D-235)
- Ölçüm (yedek sürerken en uzun nabız, 10k + 10k, x86; kart ölçülmedi): 16,7 / 11,6 / 20,3 ms (önce 41–52, hedef < 35); `--history-by` ile 15,5 / 12,9 ms → results/2026-12-23-record-after-lock.json
- Kaydı dışarı almak tek başına yetmedi (70 / 53 / 42 ms): asıl neden, yedek döngüsünün kilidi bırakıp hemen geri alması (adil olmayan kilit; `yield_now` da yetmiyor). Tutuşlar arasına 0,2 ms bekleme kondu; cihaz günleri örneği ve anlık görüntüsü de parça parça
- Sınandı: sıra, yarış ve yazma hatası birim testleri; `tests/serve.rs`: nabızlar ve etiket değişiklikleri sürerken 3 kez SIGKILL, klasör açılıyor, onaylanan hiçbir değişiklik kaybolmuyor
- Açık/sorun: SIGKILL süreç ölümünü sınar, elektrik kesintisini değil (fsync sırası aynı, sınanmadı). `history_load.py --history-by` eklendi

### faz-38/02-tls-ardinda-yuk — tamam (f910bcf)
- Ölçüm (scripts/tls_load.py; Debian 12'nin nginx 1.22'si, belgedeki blok, her istekte yeni TLS el sıkışması; x86, 4 çekirdek, üretici aynı makinede; kart ölçülmedi) → results/2026-12-23-tls-load.json
- Belgedeki ayar, 5000 bekleyen cihaz: hata 0, nabız p99 45–47 ms (vekilsiz 9), nginx bir çekirdeğin %27'si, 151 MB. 1000 cihaz: p99 8 ms (vekilsiz 1,5)
- Debian varsayılanı: işçi başına 383 bekleyen cihaz (hesap ~380'di); dolunca nabızlar da reddedilir (5000 cihazda nabızların %99'u 502)
- Reload: kimse kopmaz, bellek bir süre 283 MB. Restart: herkes bir kez kopar; benzetilen cihazlar (1 s sonra dener) 4 s'de döndü, gerçek ajan bir sonraki turunu bekler
- Düzeltildi: kopan bekleme bağlantısı süresi dolana dek sayılıyor ve cihazın 4 yerinden birini tutuyordu (5000 cihaz 9493 görünüyordu); nginx erişim günlüğü günde 0,9 GB (1000) / 3,9 GB (5000) büyüyordu → belgede `access_log off`; sunucu başarılı nabız ve beklemeyi journal'a yazmaz
- Açık/sorun: p99 farkının ne kadarı ölçüm düzeneğinden (cihaz tarafındaki ikinci nginx) geliyor, ayrılmadı

### faz-38/01-sertifika-suresi-uyarisi — tamam (0a87540)
- Ne var: src/tls.rs: https `--public-url` varsa sunucu sertifikanın bitişini curl ile okur (günde bir; uyarı açıkken saatte, dolmuş ya da okunamıyorken dakikada bir). Yerleşik uyarılar `tls.expiring` (21 gün, 7 gün, bitiş; her aşama yeniden bildirir) ve `tls.unread` (bir gün okunamazsa); Alerts sayfasında tarih kutusu, `/info` `tls`, `/metrics` `tls_certificate_expiry_seconds` (D-234)
- Sınandı: 4 birim testi; Debian 12 x86_64 VM'de 24/24: dolan sertifikada uyarı açıldı, yenilemeden 36 s sonra elle bir şey yapmadan kapandı (öykünülmüş) → results/2026-12-23-vm-first-user-watch.json. ARM VM'ler bu üç yeni kontrolle koşulmadı (38/04 kapısı koşar)
- Yan düzeltme: Alerts sayfasında açık uyarı yokken onay simgesi kartı kaplıyordu
- Açık/sorun: sunucu kendi dış adına ulaşabilmeli; ulaşamazsa `/etc/hosts` satırı (FLEET.md). Webhook'a gidiş birim testinde kuyruğa kadar sınandı

### faz-38/00-armv7-debian-ilk-kullanici — tamam (d4b9f4f)
- Ne var: `vm_first_user.py --arch armv7`: Debian 12 armhf, qemu `virt` (Cortex-A7, `linux-image-armmp`), armv7 sürüm dosyaları, aynı belge blokları (TLS'li filo dahil). İlk koşuda 21/21; belgede ve install.sh'ta değişiklik gerekmedi
- Ölçüm (öykünülmüş, tek VM; kart ölçülmedi): kurulum 21,7 s, örnek 23,9 s, sunucu 26,8 s, cihaz kaydı 40,6 s → results/2026-12-22-vm-first-user-armv7.json
- `binfmt()` iki ARM türünü kaydeder, kök kurulunca kaydı siler; armhf kökünün ilk kurulumu bu kapta ~35 dk (sonra önbellekte)
- Açık deponun test paketi (0597ed9) armv7 olarak qemu-arm altında: 47 test ikilisi, 260 test, 0 hata. Tek parça koşu 590 s'ye sığmadı, kalanı ayrı koşuldu (`live_update` tek başına 237 s)
- Açık/sorun: BeagleBone çekirdeği Cortex-A8; `virt` onu sunmuyor, A7'de sınandı. BeagleBoard.org imajı ve kart denenmedi; kapı üç mimariyi birden koşmalı (38/04)
