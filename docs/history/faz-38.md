# Faz 38 — tablo ve eski devir notları

## Faz 38

**İlk kullanıcı yolu 32 bit armv7 Debian VM'de (BeagleBone sınıfı), sertifika bitmeden uyarı, TLS vekili ardında çok cihazla ölçüm, cihaz kaydının depo kilidi dışında yazılması; kapıda yayın sorusu yeniden. Kart yok (D-049): ölçümler x86 ya da öykünülmüş.**

| Adım | Durum | Commit |
| --- | --- | --- |
| [00-armv7-debian-ilk-kullanici](../steps/faz-38/00-armv7-debian-ilk-kullanici.md) | tamam | (d4b9f4f) |
| [01-sertifika-suresi-uyarisi](../steps/faz-38/01-sertifika-suresi-uyarisi.md) | tamam | (0a87540) |
| [02-tls-ardinda-yuk](../steps/faz-38/02-tls-ardinda-yuk.md) | tamam | (f910bcf) |
| [03-kilit-disinda-kayit](../steps/faz-38/03-kilit-disinda-kayit.md) | tamam | (0d10484) |
| [04-faz38-kapisi](../steps/faz-38/04-faz38-kapisi.md) | tamam | (bu commit) |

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
