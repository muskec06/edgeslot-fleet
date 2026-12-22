# Faz 36 — tablo ve eski devir notları

## Faz 36

**Sürüm 0.1.0 ve ilk kullanıcı: iki depoda 0.1.0 sürüm dosyaları (yayın yalnız kullanıcı "Release yap" derse), README'yi izleyen temiz makinede kurulum, yayın imza anahtarının devri. Kart yok (D-049): ölçümler x86 ya da öykünülmüş.**

| Adım | Durum | Commit |
| --- | --- | --- |
| [00-surum-0-1-0](steps/faz-36/00-surum-0-1-0.md) | tamam (yalnız hazırlık, D-227) | (f18a0c0) |
| [01-temiz-makinede-ilk-kurulum](steps/faz-36/01-temiz-makinede-ilk-kurulum.md) | tamam | (4f96507) |
| [02-imza-anahtari-devri](steps/faz-36/02-imza-anahtari-devri.md) | tamam | (debc4b1) |
| [03-faz36-kapisi](steps/faz-36/03-faz36-kapisi.md) | tamam | (371407d) |

### faz-36/00-surum-0-1-0 — tamam (f18a0c0)
- Ne var: iki depoda sürüm 0.1.0 (açık c41e1cf; CHANGELOG "prepared 2026-12-18, not yet released", README durumu), sabit commit c41e1cf, yayın notu taslağı docs/release-notes-0.1.0.md; etiket ve GitHub Release yok (kullanıcı: yalnız hazırla)
- Sonraki adımın kullanacağı: `bash edgeslot:scripts/release_ci.sh --tag v0.1.0` (sürüm klasörü), `bash scripts/release_fleet_ci.sh --tag v0.1.0`
- Ölçüm (x86): açık 4 mimari ×2 294 s, 0 fark, 4 slot; filo 3 mimari 804 s, 0 fark, 5 slot; dosyalar ve SHA-256'lar results/2026-12-18-release-0.1.0-prepared.json (geçici anahtar: slot özetleri gerçek anahtarla değişir)
- Karar: D-227
- Açık/sorun: sürüm klasöründe install.sh yok (README ayrı indirmeyi söylüyor) → 01'de temiz makinede sınanıp eklenecek

### faz-36/01-temiz-makinede-ilk-kurulum — tamam (4f96507)
- Ne var: scripts/vm_first_user.py: Debian 12 VM'de sudo'lu kullanıcı, belgelerdeki `<!-- vm-check NAME -->` bloklarını dosyadan alıp koşar (yalnız RELEASE/FLEET/REPO/TOKEN/SERVER_KEY satırları değişir): edgeslot:README.md install + example, FLEET.md fleet-server + fleet-device
- Bulunan açıklar düzeldi: sürüm klasöründe install.sh yoktu (açık 83ef784: release.sh artık koyar; sabit commit bu); FLEET.md sunucu kurulumunda `--repo` yoktu (cihaz kurulumu duruyordu); README'de sürüm URL'sinden kurulum ve okumaları görme yolu yoktu
- Ölçüm (öykünülmüş, TCG; kart ölçülmedi): 13/13; kurulum 12,7 s, örnek 3 okuma 16,1 s, sunucu 22,7 s, cihaz kaydı 18,5 s; VM toplam 116 s → results/2026-12-18-vm-first-user.json
- Karar: D-228
- Açık/sorun: VM'de internet yok (apt paketleri kökte hazır, sürüm ana makineden HTTP); panel arayüzü değil, arkasındaki API çağrısı sınandı

### faz-36/02-imza-anahtari-devri — tamam (debc4b1)
- Ne var (açık a1e4335): `Signer` birden çok anahtar taşır (paket/indeks/anahtar listesi her anahtar için bir satır; `--sign` tekrar); güven klasöründe `revoked` dosyası (geri çekilen anahtar hiçbir .pub ile dönmez); `edgeslot repo keys` imzalı birikimli anahtar listesi (`keys`/`keys.sig`, serial); ajan her turda indeksten önce uygular, raporda `trusted_keys`; release.sh iki `--key`, release_ci.sh `EDGESLOT_RELEASE_NEXT_KEY/PUB`
- Burada: dist.rs fleet.env ve /dist/keys geri çekilen anahtarı adlandırmaz/sunmaz; release_fleet.sh iki `--key`, release_fleet_ci.sh `--next-key` + aynı sırlar; SECURITY.md (iki depo) saklama ve devir adımları
- Ölçüm (x86): edgeslot:scripts/key_handover_check.py gerçek ikililerle 3 cihaz (biri 1. adımda yok) 6/6, açık check.sh'ta; filo sürümü iki anahtarla 160 s, 5 slot her anahtarla ayrı doğrulandı → results/2026-12-18-key-handover.json
- Karar: D-229
- Açık/sorun: OCI depolarında anahtar listesi yok; anahtar sızarsa devri yapmamış cihazlar açık kalır (belgede); HSM kapsam dışı

### faz-36/03-faz36-kapisi — tamam (371407d)
- Ne var: scripts/gate_faz36.py (sürüm durumu: iki depo 0.1.0, etiket yok; temiz makinede ilk kullanıcı VM'i; 3 cihazla anahtar devri ve iki anahtarlı filo sürümü; Faz 35 kapısının tüm kontrolleri); faz sonu raporu docs/reports/2026-12-18-faz-36-faz-sonu.md; Faz 37 adımları
- Ölçüm (x86, VM'ler öykünülmüş): kapı 45/45; ilk koşuda bulk_events (1000 cihaz 1017–1122 ms / <1000) ve config_waves (3. dalga çökme görülmeden başladı) yük altında düştü, yeniden koşuda geçti (results/2026-12-18-gate-faz36.json `rerun`); yedek nabzı 48,3 ms
- Karar: D-230 (devam; Faz 37; yayın kullanıcıya yeniden soruldu)
- Açık/sorun: zamanlama kontrolleri sınırda (toplu değişiklik 998 ms, yedek nabzı 48 ms); test soak'ı çökme algılamasından kısa kalabiliyor

### faz-36/04-inceleme-duzeltmeleri — tamam (42134d4)
- Neden: 2026-12-22 proje incelemesi; kullanıcı "Önce hataları düzelt" dedi (Faz 37'den önce)
- Dağıtım: güncellemeden sonra susan cihaz süre dolunca sağlıklı, hiç bildirmeden kopan da "atlandı" sayılıyordu, sonraki dalga başlıyordu. Artık bekleme süresinden sonraki nabız şart; güncelleme iletildiyse (`pin_unsent`) sessizlik başarısızlık. Yapılandırma dalgası da tutar (`silent`), 10 dk sonra durur
- Anahtar (açık 4a47f1c): nabızda `trusted_keys`/`key_error`; liste reddi ya da kaybolması rapor hatası; geri çekme yalnız anahtarın kendisi ya da devirle ilişkili olanın imzasıyla (`introduced` dosyası). Panel: anahtar başına cihaz; `GET /devices?trusts=|lacks=`; olay `device.key_error`
- Ölçüm (x86): iki check.sh OK; key_handover_check 8/8; config_waves gerçek ajanlarla 8/8. Faz kapısı yeniden koşulmadı
- Karar: D-231
- Açık/sorun: sunucu, dalga ortasındaki saha kesintisini kötü güncellemeden ayıramaz (`max_failures` ile ayarlanır, belgede); sızan güvenilir anahtar çok yüksek `serial`le sonraki listeleri engelleyebilir

### faz-36/05-depo-temizligi — tamam (e81f6de)
- Neden: kullanıcı "Depo temizliğini yap" dedi (yayından önce açık depo)
- Açık depo (77524dd): faz/karar numaraları ve Türkçe metin çıktı; docs/OLCUM.md → docs/MEASURING.md; kök SECURITY.md + CONTRIBUTING.md; gate_faz1–17.py silindi, kalanlar gate_footprint.py, gate_install.sh, gate-chain, gate-update; board_run adları `footprint`, `docker-compare`. Faz adlı 21 eski sonuç ve filo demosu (results/demo) buraya taşındı (açık deponun geçmişinde durur)
- systemd: ajan birimi kapalı (ProtectSystem=strict, 3 yazma yolu, 5 yetki), edgeslotd yalnız kullanmadığı yetkileri bırakır; Debian 12 VM'de 9/9; ilk kullanıcı VM'i (sunucuya kayıt dahil) geçti → results/2026-12-22-vm-first-user.json
- vm_run.sh kalan testleri başarı sayıyordu: artık çıkış 1; armv7 + aarch64 VM tam koşu yeşil (import testleri ve 2 test VM'de koşmaz: GNU tar/python3 yok; qemu-user armv7'de geçtiler)
- Ölçüm (x86 / öykünülmüş; kart ölçülmedi): RSS 1264 KB x86_64, 1076 KB ARM VM; edgeslotd 1,03–1,19 MB; Docker'a karşı gecikme üstünlüğü yok → edgeslot:results/2026-12-22-*
- Açık/sorun: GitHub tarafı (onaylandı, oturumdan 403): bkz. "Kullanıcıdan beklenen"
