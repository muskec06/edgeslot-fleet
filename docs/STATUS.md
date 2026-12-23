# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-39/03-uzun-kosu
**Rapor sayacı:** 3/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-23-faz-38-faz-sonu.md
**Tamamlanan fazlar:** Faz 0 (2026-12-03, x86), Faz 1 (2026-12-04, sanal donanım, D-049), Faz 2 (2026-12-04, sanal donanım), Faz 3 (2026-12-04, sanal donanım; yayın yok, D-062), Faz 4 (2026-12-05, sanal donanım), Faz 5 (2026-12-05, sanal donanım), Faz 6 (2026-12-05, x86 + registry:2), Faz 7 (2026-12-05, x86 + registry:2), Faz 8 (2026-12-05, sanal + ARM öykünme/bulut VM), Faz 9 (2026-12-06, x86 + aarch64 bulut VM), Faz 10 (2026-12-06, x86), Faz 11 (2026-12-06, x86 + aarch64 bulut VM), Faz 12 (2026-12-07, x86 + aarch64 bulut VM), Faz 13 (2026-12-07, x86 + aarch64 bulut VM), Faz 14 (2026-12-07, x86 + aarch64 bulut VM), Faz 15 (2026-12-08, x86 + aarch64 bulut VM), Faz 16 (2026-12-08, x86 + aarch64 bulut VM), Faz 17 (2026-12-08, x86 + aarch64 bulut VM), Faz 18 (2026-12-08, x86), Faz 19 (2026-12-08, x86), Faz 20 (2026-12-09, x86), Faz 21 (2026-12-09, x86), Faz 22 (2026-12-10, x86), Faz 23 (2026-12-10, x86), Faz 24 (2026-12-10, x86), Faz 25 (2026-12-11, x86), Faz 26 (2026-12-11, x86), Faz 27 (2026-12-12, x86), Faz 28 (2026-12-12, x86), Faz 29 (2026-12-12, x86), Faz 30 (2026-12-13, x86), Faz 31 (2026-12-13, x86), Faz 32 (2026-12-14, x86), Faz 33 (2026-12-14, x86), Faz 34 (2026-12-14, x86), Faz 35 (2026-12-18, x86 + öykünülmüş VM), Faz 36 (2026-12-18, x86 + öykünülmüş VM; 0.1.0 hazır, yayımlanmadı), Faz 37 (2026-12-22, x86 + öykünülmüş VM; yayımlanmadı), Faz 38 (2026-12-23, x86 + öykünülmüş VM; yayımlanmadı)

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
| 38 | armv7 Debian, sertifika uyarısı, TLS ardında yük, kilit dışında kayıt | 5 | tamam (x86 + öykünülmüş VM; kart ölçülmedi; 0.1.0 yayımlanmadı) |
| 39 | Sahadaki arızalar: elektrik kesintisi, dolu disk, toplu değişiklik kilidi, uzun koşu | 5 | aktif (kapı: devam, D-237) |

## Faz 39

**Sahadaki arızalar: fiş çekilir, disk dolar, büyük bir değişiklik filoyu bekletir, sistem aylarca çalışır. Her biri gerçek ikililerle sınanır, bulunan açık düzeltilir; kapıda yayın sorusu yeniden. Kart yok (D-049): ölçümler x86 ya da öykünülmüş.**

| Adım | Durum | Commit |
| --- | --- | --- |
| [00-elektrik-kesintisi](steps/faz-39/00-elektrik-kesintisi.md) | tamam | (3c749f6) |
| [01-dolu-disk](steps/faz-39/01-dolu-disk.md) | tamam | (3d129f4) |
| [02-toplu-degisiklik-kilidi](steps/faz-39/02-toplu-degisiklik-kilidi.md) | tamam | (bu commit) |
| [03-uzun-kosu](steps/faz-39/03-uzun-kosu.md) | bekliyor |  |
| [04-faz39-kapisi](steps/faz-39/04-faz39-kapisi.md) | bekliyor |  |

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

### faz-39/02-toplu-degisiklik-kilidi — tamam (bu commit)
- Ne var: toplu değişiklik tek dosyada, bir `fsync` ile yanıttan önce diskte; cihaz kayıtları sonra kilit dışında yazılır (`journal.rs`, `Tx::patch`, D-240). Değişiklik ya bütün cihazlarda ya hiçbirinde
- Ölçüm (`scripts/many_records.py`, 10 000 cihaz, en uzun nabız, x86; kart ölçülmedi), önce → sonra (üç koşunun en kötüsü): etiket 4199 → 30, CSV 3846 → 64, yayın dalgası 4382 → 65, geri alma 7054 → 33, toplu yeniden başlatma (önce ölçülemedi) 74, 10 000 cihaz birden susunca 11 057 → 63 ms → results/2026-12-23-many-records.json
- Aynı gözle bulunan: uyarı ve toplu eylem taramaları cihaz sayısının karesiyle büyüyordu; açık uyarıların "n dk önce" metni her değişiminde diske yazılıyordu
- Çökme: öldürme testi ve `power_cut.py` toplu değişikliği de kapsar: 32 kesinti, 882 değişiklik, 99 kurulum, 0 kayıp, yarım değişiklik yok → results/2026-12-23-power-cut-bulk.json
- Açık/sorun: tek kayıt değişikliği ve yayın kaydı hâlâ kilit altında `fsync`'lenir; diskin takıldığı anda (~200 ms, birkaç koşuda bir görüldü) o sürede nabız bekler. 10 000 hedefli yayın her saniye kilidi ~30 ms tutar

### faz-39/01-dolu-disk — tamam (3d129f4)
- Ne var: `scripts/disk_full.py` (check.sh'te `disk-full`): 60 ve 24 MB'lık gerçek ext4 disklerde sunucu ve cihaz, başka bir program diski son bloğa dek doldururken. 35/35 (art arda 3 koşu + kontrol) → results/2026-12-23-disk-full.json; x86, kart ölçülmedi
- Cihazda bulunup düzeltilen (açık depo 446f70d): diskte yer yokken başlaması gereken plugin yer açılsa da "failed" kalıyordu; sağlam yeni sürüm geri alınıp kara listeye giriyordu; plugin günlüğü bir yazma hatasından sonra susuyordu; sığmayan güncelleme son yeri de dolduruyordu; yapılandırma "failed" kalabiliyordu
- Diskten bağımsız bulunan: deneme süresindeki sürüm yapılandırma değişikliğiyle yeniden başlatılınca "çöktü" sayılıp geri alınabiliyordu; düzeltildi, testi var
- Sunucuda (D-239): yazılamayan olay bellekte bekler, zincir bozulmaz; fsync hatası artık "tamam" değil; 39/00'daki günlük onarımı dolu diskte açılışı engelliyordu, düzeltildi. `disk.low` uyarısı, Alerts sayfasında kart, `/metrics` `disk_free_bytes`, `unwritten`; cihazın boş yeri nabızda ve sayfasında
- Yeniden sınandı: 20 elektrik kesintisi, 528 değişiklik, 0 kayıp. 39/00'da düzeltilen oidc testinin düzeltmesi eksikti (yanlış oturum), tamamlandı
- Açık/sorun: cihazın az yeri için uyarı kuralı yok (yalnız görünür); inode bitmesi ve salt okunura dönen disk sınanmadı

### faz-39/00-elektrik-kesintisi — tamam (3c749f6)
- Ne var: `scripts/power_cut.py`: sunucu + edgeslotd bir VM'de; diski betiğin NBD sunucusu, flush edilmeyen yazı kesintide kaybolur. Kesinti onaydan ya da kurulumdan hemen sonra veya rastgele anda
- Önce (20 kesinti): olay zinciri ilk kesintiden sonra hep bozuk, 5 onaylı değişiklik kayıp (cihaz, etiket, kayıt jetonu). Sonra (40 kesinti, 1062 değişiklik, 137 kurulum): 0 kayıp, 0 açılmayan; fsync'siz kontrol dosyası 40/40 kayboldu (öykünülmüş; kart ölçülmedi) → results/2026-12-23-power-cut.json
- Düzeltildi (D-238): kayıt klasörü ve olay günlüğü yanıttan önce fsync; bozuk günlük sonu açılışta ayrılır; hasarlı geçmiş günlüğünün arkasına yazılmaz; anahtar yarım kalmaz; açık depoda (058151b) ajan dosyaları, keygen, pack
- edgeslotd'nin slot kurulumunda hata çıkmadı. Hız: toplu değişiklik eskisiyle aynı aralıkta (362–658; eski 357–1043 ms), yedekte en uzun nabız 10,7 ms, TLS ardında 5000 cihaz p99 49 ms
- Açık/sorun: fsync'in kendisi hata verirse değişiklik yine "tamam" yanıtı alır (yalnız günlük + `record_write_errors`) → 39/01. Disk katmanında sıra bozma az sınandı (17 blok); 32 bit ve SD kart sınanmadı
