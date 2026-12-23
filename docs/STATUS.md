# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-38/04-faz38-kapisi
**Rapor sayacı:** 0/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-23-faz-38-ara.md
**Tamamlanan fazlar:** Faz 0 (2026-12-03, x86), Faz 1 (2026-12-04, sanal donanım, D-049), Faz 2 (2026-12-04, sanal donanım), Faz 3 (2026-12-04, sanal donanım; yayın yok, D-062), Faz 4 (2026-12-05, sanal donanım), Faz 5 (2026-12-05, sanal donanım), Faz 6 (2026-12-05, x86 + registry:2), Faz 7 (2026-12-05, x86 + registry:2), Faz 8 (2026-12-05, sanal + ARM öykünme/bulut VM), Faz 9 (2026-12-06, x86 + aarch64 bulut VM), Faz 10 (2026-12-06, x86), Faz 11 (2026-12-06, x86 + aarch64 bulut VM), Faz 12 (2026-12-07, x86 + aarch64 bulut VM), Faz 13 (2026-12-07, x86 + aarch64 bulut VM), Faz 14 (2026-12-07, x86 + aarch64 bulut VM), Faz 15 (2026-12-08, x86 + aarch64 bulut VM), Faz 16 (2026-12-08, x86 + aarch64 bulut VM), Faz 17 (2026-12-08, x86 + aarch64 bulut VM), Faz 18 (2026-12-08, x86), Faz 19 (2026-12-08, x86), Faz 20 (2026-12-09, x86), Faz 21 (2026-12-09, x86), Faz 22 (2026-12-10, x86), Faz 23 (2026-12-10, x86), Faz 24 (2026-12-10, x86), Faz 25 (2026-12-11, x86), Faz 26 (2026-12-11, x86), Faz 27 (2026-12-12, x86), Faz 28 (2026-12-12, x86), Faz 29 (2026-12-12, x86), Faz 30 (2026-12-13, x86), Faz 31 (2026-12-13, x86), Faz 32 (2026-12-14, x86), Faz 33 (2026-12-14, x86), Faz 34 (2026-12-14, x86), Faz 35 (2026-12-18, x86 + öykünülmüş VM), Faz 36 (2026-12-18, x86 + öykünülmüş VM; 0.1.0 hazır, yayımlanmadı), Faz 37 (2026-12-22, x86 + öykünülmüş VM; yayımlanmadı)

## Fazlar

| Faz | Ad | Adım | Durum |
| --- | --- | --- | --- |
| 0 | Çekirdek kanıtı | 7 | tamam |
| 1 | Gerçek kart, gerçek protokol | 11 | tamam (sanal; kart ölçülmedi) |
| 2 | Paket ve güncelleme | 7 | tamam (sanal; kart ölçülmedi) |
| 3 | Yayın | 6 | tamam (sanal; yayın yapılmadı, D-062) |
| 4 | Depo, sanal kart v2, Docker içe aktarma | 9 | tamam (sanal; kart ölçülmedi) |
| 5 | glibc/podman imajları, ajan belleği, gerçek init | 6 | tamam (sanal; kart ölçülmedi) |
| 6 | Fark güncellemesi, OCI ajanı, durum raporu, import eksikleri | 7 | tamam (sanal; kart ölçülmedi) |
| 7 | İmaj düzeni, düşük port, OCI farkı | 9 | tamam (sanal; kart ölçülmedi) |
| 8 | İmaj görünümü, import denemesi, pull farkı, ARM öykünmesi | 6 | tamam (sanal + ARM öykünme/VM; kart ölçülmedi) |
| 9 | Paket bağları, kök olmayan görünüm, yerel ARM ölçümü, config yardımı | 6 | tamam (x86 + aarch64 VM; kart ölçülmedi) |
| 10 | Başlatma sırası, compose, ayrı kullanıcı, veri bağlama | 6 | tamam (x86; kart ölçülmedi) |
| 11 | Compose adları, kök olmayan /dev, giriş betiği env, ARM ölçümü | 6 | tamam (x86 + aarch64 VM; kart ölçülmedi) |
| 12 | Hazır işareti, AppArmor profili, gerçek compose, ARM ölçümü | 6 | tamam (x86 + aarch64 VM; kart ölçülmedi) |
| 13 | Compose podman yolu, giriş betiği kurulumu, devices, ARM ölçümü | 6 | tamam (x86 + aarch64 VM; kart ölçülmedi) |
| 14 | Container soket izni, bağlı dosyalar, imaj çekme sınırı, ARM ölçümü | 6 | tamam (x86 + aarch64 VM; kart ölçülmedi) |
| 15 | Container yolunda aygıt, motor soketi grubu, önbellek budama, ARM ölçümü | 6 | tamam (x86 + aarch64 VM; kart ölçülmedi) |
| 16 | Geçici klasörler, compose env_file/user, bellek sınırı, ARM ölçümü | 6 | tamam (x86 + aarch64 VM; kart ölçülmedi) |
| 17 | Compose değişkenleri, secrets/configs, yerel sınır cgroup v2, ARM ölçümü | 6 | tamam (x86 + aarch64 VM; kart ölçülmedi) |
| 18 | Filo sunucusu, cihaz kaydı, web paneli | 6 | tamam (x86; kart ölçülmedi) |
| 19 | OTA ve uzaktan yapılandırma | 7 | tamam (x86; kart ölçülmedi) |
| 20 | Ürünleşme: roller, uyarılar, günlük, kurulum, demo | 6 | tamam (x86; kart ölçülmedi) |
| 21 | Operasyon derinliği ve ölçek | 6 | tamam (x86; kart ölçülmedi) |
| 22 | Anlık kanal ve büyük filo | 8 | tamam (x86; kart ölçülmedi) |
| 23 | Çalışma zamanı OTA, iki aşamalı giriş, gözlem | 6 | tamam (x86; kart ölçülmedi) |
| 24 | Sahada işletme: yayın zaman aşımı, TOTP QR, geçmiş maliyeti, bakım penceresi | 5 | tamam (x86; kart ölçülmedi) |
| 25 | Uç güvenlik denetimi 2, webhook DNS, yük altında geçmiş, pencere görünürlüğü | 5 | tamam (x86; kart ölçülmedi) |
| 26 | Kurumsal güven: gecikme kaynağı, kurulumda sunucu anahtarı, iki kişi onayı, zincirli denetim kaydı | 5 | tamam (x86; kart ölçülmedi) |
| 27 | Güvenin kalıntıları: kısa kilit, test klasörleri, onay kapsamı, zincir sabitleme | 5 | tamam (x86; kart ölçülmedi) |
| 28 | Ölçek ve onay akışı: akışla anlık görüntü, onaylı toplu eylem, onay bildirimi, denetim görünürlüğü | 5 | tamam (x86; kart ölçülmedi) |
| 29 | Kurumsal işletme: akışla yedek, kilit kök nedeni, etiket kapsamlı roller, denetim raporu | 6 | tamam (x86; kart ölçülmedi) |
| 30 | Kurumsal kimlik ve saha yönetimi: kapsamlı geçmiş, toplu etiket, anahtar süresi, OIDC, yedek kalıntıları | 7 | tamam (x86; kart ölçülmedi) |
| 31 | Saha ölçeğinde işletme: sahalar görünümü, etiket değişkenleri, oturum yönetimi, toplu olay özeti | 5 | tamam (x86; kart ölçülmedi) |
| 32 | Sahada güven: kademeli yapılandırma, aylık saha raporu, içe aktarma ayrıntısı | 4 | tamam (x86; kart ölçülmedi) |
| 33 | Değişikliğin kanıtı: revizyon farkı, dondurulmuş aylık rapor, en kötü cihazlar | 4 | tamam (x86; kart ölçülmedi) |
| 34 | Yayına hazırlık: sunucu dağıtımı, yükseltme, güvenlik, belgeler | 5 | tamam (x86; kart ölçülmedi; yayın ertelendi, D-220) |
| 35 | Yayının kalan açıkları: systemd altında sunucu, küçük günlük kaydı, CI sürüm derlemesi | 6 | tamam (x86 + öykünülmüş VM; kart ölçülmedi; yayın kullanıcıda, D-226) |
| 36 | Sürüm 0.1.0 ve ilk kullanıcı: sürüm dosyaları, temiz makinede kurulum, imza anahtarı devri | 5 | tamam (x86 + öykünülmüş VM; kart ölçülmedi; 0.1.0 yayımlanmadı, D-227) |
| 37 | ARM'da ilk kullanıcı, TLS önünde sunucu, kayıt deposunda anahtar listesi | 4 | tamam (x86 + öykünülmüş VM; kart ölçülmedi; 0.1.0 yayımlanmadı) |
| 38 | armv7 Debian, sertifika uyarısı, TLS ardında yük, kilit dışında kayıt | 5 | aktif (kapı: devam, D-233) |

## Faz 38

**İlk kullanıcı yolu 32 bit armv7 Debian VM'de (BeagleBone sınıfı), sertifika bitmeden uyarı, TLS vekili ardında çok cihazla ölçüm, cihaz kaydının depo kilidi dışında yazılması; kapıda yayın sorusu yeniden. Kart yok (D-049): ölçümler x86 ya da öykünülmüş.**

| Adım | Durum | Commit |
| --- | --- | --- |
| [00-armv7-debian-ilk-kullanici](steps/faz-38/00-armv7-debian-ilk-kullanici.md) | tamam | (d4b9f4f) |
| [01-sertifika-suresi-uyarisi](steps/faz-38/01-sertifika-suresi-uyarisi.md) | tamam | (0a87540) |
| [02-tls-ardinda-yuk](steps/faz-38/02-tls-ardinda-yuk.md) | tamam | (f910bcf) |
| [03-kilit-disinda-kayit](steps/faz-38/03-kilit-disinda-kayit.md) | tamam | (bu commit) |
| [04-faz38-kapisi](steps/faz-38/04-faz38-kapisi.md) | bekliyor |  |

Durum değerleri: bekliyor · yarım · tamam · atlandı · ertelendi

## Kullanıcıdan beklenen
- İki depo (D-223): bu depo `edgeslot-fleet` gizli (sunucu + süreç belgeleri); açık depo `edgeslot` (Apache-2.0) açık kalabilir. Açık deponun eski geçmişinde filo kodu ve süreç belgeleri durur (yeniden yazılmadı, D-222).
- Yeni oturumlar bu depoyla açılır, `muskec06/edgeslot` ikinci depo olarak eklenir (docs/CONTINUE.md).
- Resmî marka sorgusu (TÜRKPATENT/EUIPO/USPTO) sizde. 0.1.0 hazır, yayımlanmadı (kullanıcı: "Yalnız hazırla", D-227); yayın için "Release yap" yeterli: etiketler v0.1.0, iş akışı yapıtları, açık depoda GitHub Release (notu docs/release-notes-0.1.0.md). Hostslot ayrı repo ve bağımsız (D-065).
- Gizli depoda CI başlamıyor: GitHub "recent account payments have failed or your spending limit needs to be increased" diyor (Settings → Billing & plans). Düzelene kadar bu depoda yalnız yerel check koşuyor. Ücretsiz planda gizli depo için ayda 2000 dakika.
- Yayın imzası için (yayın kararı verilince): `edgeslotd keygen edgeslot-release` ile anahtar; iki depoda Settings → Secrets and variables → Actions: sır `EDGESLOT_RELEASE_KEY` (.key metni), değişken `EDGESLOT_RELEASE_PUB` (.pub metni). Yoksa release iş akışı geçici anahtarla imzalar ve klasöre UNSIGNED.txt koyar. Anahtar devri gerekirse (sızma ya da planlı): edgeslot:docs/SECURITY.md "Release keys"; geçişte ek sır `EDGESLOT_RELEASE_NEXT_KEY` + değişken `EDGESLOT_RELEASE_NEXT_PUB`.
- Açık depoda GitHub ayarları (oturumun erişimi izin vermedi, 403): açıklama + konular, Settings → Security'de "Private vulnerability reporting" (edgeslot:SECURITY.md buna yönlendiriyor), birleşmiş `wip/05b-ajan-kurulum` dalını silmek.
- Kart elde olursa (isteğe bağlı ek kanıt, açık depoda): `bash edgeslot:scripts/board_run.sh footprint|sandbox|soak|docker-compare`.

## Denenip alınmayanlar (en fazla 5 satır; eskiler history'ye)
- Yedekte tabloları kilit altında kopyalamak (faz-30/05): kilit 28–132 ms, +236 MB; yerine cihazlar parça parça yazıldı.

## Devir notları (son 3)

### faz-38/03-kilit-disinda-kayit — tamam (bu commit)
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
