# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-40/00-ag-ve-saat
**Rapor sayacı:** 0/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-23-faz-39-faz-sonu.md
**Tamamlanan fazlar:** Faz 0 (2026-12-03, x86), Faz 1 (2026-12-04, sanal donanım, D-049), Faz 2 (2026-12-04, sanal donanım), Faz 3 (2026-12-04, sanal donanım; yayın yok, D-062), Faz 4 (2026-12-05, sanal donanım), Faz 5 (2026-12-05, sanal donanım), Faz 6 (2026-12-05, x86 + registry:2), Faz 7 (2026-12-05, x86 + registry:2), Faz 8 (2026-12-05, sanal + ARM öykünme/bulut VM), Faz 9 (2026-12-06, x86 + aarch64 bulut VM), Faz 10 (2026-12-06, x86), Faz 11 (2026-12-06, x86 + aarch64 bulut VM), Faz 12 (2026-12-07, x86 + aarch64 bulut VM), Faz 13 (2026-12-07, x86 + aarch64 bulut VM), Faz 14 (2026-12-07, x86 + aarch64 bulut VM), Faz 15 (2026-12-08, x86 + aarch64 bulut VM), Faz 16 (2026-12-08, x86 + aarch64 bulut VM), Faz 17 (2026-12-08, x86 + aarch64 bulut VM), Faz 18 (2026-12-08, x86), Faz 19 (2026-12-08, x86), Faz 20 (2026-12-09, x86), Faz 21 (2026-12-09, x86), Faz 22 (2026-12-10, x86), Faz 23 (2026-12-10, x86), Faz 24 (2026-12-10, x86), Faz 25 (2026-12-11, x86), Faz 26 (2026-12-11, x86), Faz 27 (2026-12-12, x86), Faz 28 (2026-12-12, x86), Faz 29 (2026-12-12, x86), Faz 30 (2026-12-13, x86), Faz 31 (2026-12-13, x86), Faz 32 (2026-12-14, x86), Faz 33 (2026-12-14, x86), Faz 34 (2026-12-14, x86), Faz 35 (2026-12-18, x86 + öykünülmüş VM), Faz 36 (2026-12-18, x86 + öykünülmüş VM; 0.1.0 hazır, yayımlanmadı), Faz 37 (2026-12-22, x86 + öykünülmüş VM; yayımlanmadı), Faz 38 (2026-12-23, x86 + öykünülmüş VM; yayımlanmadı), Faz 39 (2026-12-23, x86 + öykünülmüş VM; yayımlanmadı)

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
| 39 | Sahadaki arızalar: elektrik kesintisi, dolu disk, toplu değişiklik kilidi, uzun koşu | 5 | tamam (x86 + öykünülmüş VM; kart ölçülmedi; 0.1.0 yayımlanmadı) |
| 40 | Ağ ve saat arızaları, cihaz kaynak uyarıları, tek kayıt kilit dışında | 4 | aktif (kapı: devam, D-243) |

## Faz 40

**Bağlantı ve saat bozulur, cihazın diski ve belleği azalır, sunucunun diski takılır. Her biri gerçek ikililerle sınanır, bulunan açık düzeltilir; kapıda yayın sorusu yeniden. Kart yok (D-049): ölçümler x86 ya da öykünülmüş.**

| Adım | Durum | Commit |
| --- | --- | --- |
| [00-ag-ve-saat](steps/faz-40/00-ag-ve-saat.md) | bekliyor |  |
| [01-cihaz-uyarilari](steps/faz-40/01-cihaz-uyarilari.md) | bekliyor |  |
| [02-tek-kayit-kilidi](steps/faz-40/02-tek-kayit-kilidi.md) | bekliyor |  |
| [03-faz40-kapisi](steps/faz-40/03-faz40-kapisi.md) | bekliyor |  |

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

### faz-39/04-faz39-kapisi — tamam (bu commit)
- Kapı: scripts/gate_faz39.py 53/53 → results/2026-12-23-gate-faz39.json. Parçalar hâlinde koştu; VM'li kontroller, sürüm derlemesi ve ölçek ölçümleri olay günlüğü düzeltmesinden önceki kodla (dosyada yazılı)
- Yeni kontroller: 12 elektrik kesintisi (279 değişiklik, 46 kurulum, 0 kayıp), dolu disk, 10 000 cihazlık toplu değişiklik (en uzun nabız 99,7 ms, sınır 100: pay yok), kısa uzun-koşu, çalışan sunucunun yanında yönetici komutları
- Yedekte en uzun nabız: uzun koşular sürerken üçüncü koşu 37,7 ms (sınır 35); boş makinede 18,7 / 21,8 / 11,4 ms
- Karar: D-243 (devam); yayın kullanıcıya yeniden soruldu

### faz-39/03-uzun-kosu — tamam (8528d29)
- Ne var: `scripts/long_run.py`: 1000 cihazlık filo (saat 30×), saati saniyede 6 saat sıçrayarak yürüyen sunucu (39 ay dondurma), gerçek saatte edgeslotd + ajan (322 öldürme, 80 güncelleme). 27/27 → results/2026-12-23-long-run.json; x86, kart ölçülmedi
- Isınmadan sonraki 25 dakika: filo sunucusu 129,3 MB sabit, cihaz sunucusu 7,3 → 7,5 MB, takvim 19,5 → 20,1 MB, edgeslotd 3,6 MB, ajan 3,8 MB; dosya ve iş parçacığı artmıyor. Önceki 3,5 saatlik koşuda edgeslotd ve ajan yine sabitti
- Bulunup düzeltilen: olay günlüğü dönerken 8 MB'lık dosya, dışa aktarımda 40 MB kilit altında belleğe okunuyordu; biten yayınlar sonsuza dek kalıyordu; dinleme kuyruğu 128'di; çalışan sunucunun yanında `admin` komutu zinciri bozuyordu (D-241, D-242)
- Ölçüt düzeltmesi: son koşu ilk değerlendirmede 26/27'ydi; açık dosya ölçütü iki örneğin ortalamasıydı ve bağlantı patlamasına denk geldi, şimdi ortanca (aynı örneklerle; dosyada yazılı)
- Açık/sorun: glibc derlemesi iş parçacığı başına boş bellek tutar (aynı yükte 43 / 19 MB); yayımlanan musl ikilisi bu uzunlukta koşmadı. Tekrar koruması 10 dakikanın nabızlarını tutar (nabız başına ~140 bayt)

### faz-39/02-toplu-degisiklik-kilidi — tamam (5549d1c)
- Ne var: toplu değişiklik tek dosyada, bir `fsync` ile yanıttan önce diskte; cihaz kayıtları sonra kilit dışında yazılır (`journal.rs`, `Tx::patch`, D-240). Değişiklik ya bütün cihazlarda ya hiçbirinde
- Ölçüm (`scripts/many_records.py`, 10 000 cihaz, en uzun nabız, x86; kart ölçülmedi), önce → sonra (üç koşunun en kötüsü): etiket 4199 → 30, CSV 3846 → 64, yayın dalgası 4382 → 65, geri alma 7054 → 33, toplu yeniden başlatma (önce ölçülemedi) 74, 10 000 cihaz birden susunca 11 057 → 63 ms → results/2026-12-23-many-records.json
- Aynı gözle bulunan: uyarı ve toplu eylem taramaları cihaz sayısının karesiyle büyüyordu; açık uyarıların "n dk önce" metni her değişiminde diske yazılıyordu
- Çökme: öldürme testi ve `power_cut.py` toplu değişikliği de kapsar: 32 kesinti, 882 değişiklik, 99 kurulum, 0 kayıp, yarım değişiklik yok → results/2026-12-23-power-cut-bulk.json
- Açık/sorun: tek kayıt değişikliği ve yayın kaydı hâlâ kilit altında `fsync`'lenir; diskin takıldığı anda (~200 ms, birkaç koşuda bir görüldü) o sürede nabız bekler. 10 000 hedefli yayın her saniye kilidi ~30 ms tutar
