# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-41/03-faz41-kapisi
**Rapor sayacı:** 3/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-24-faz-40-faz-sonu.md
**Tamamlanan fazlar:** Faz 0 (2026-12-03, x86), Faz 1 (2026-12-04, sanal donanım, D-049), Faz 2 (2026-12-04, sanal donanım), Faz 3 (2026-12-04, sanal donanım; yayın yok, D-062), Faz 4 (2026-12-05, sanal donanım), Faz 5 (2026-12-05, sanal donanım), Faz 6 (2026-12-05, x86 + registry:2), Faz 7 (2026-12-05, x86 + registry:2), Faz 8 (2026-12-05, sanal + ARM öykünme/bulut VM), Faz 9 (2026-12-06, x86 + aarch64 bulut VM), Faz 10 (2026-12-06, x86), Faz 11 (2026-12-06, x86 + aarch64 bulut VM), Faz 12 (2026-12-07, x86 + aarch64 bulut VM), Faz 13 (2026-12-07, x86 + aarch64 bulut VM), Faz 14 (2026-12-07, x86 + aarch64 bulut VM), Faz 15 (2026-12-08, x86 + aarch64 bulut VM), Faz 16 (2026-12-08, x86 + aarch64 bulut VM), Faz 17 (2026-12-08, x86 + aarch64 bulut VM), Faz 18 (2026-12-08, x86), Faz 19 (2026-12-08, x86), Faz 20 (2026-12-09, x86), Faz 21 (2026-12-09, x86), Faz 22 (2026-12-10, x86), Faz 23 (2026-12-10, x86), Faz 24 (2026-12-10, x86), Faz 25 (2026-12-11, x86), Faz 26 (2026-12-11, x86), Faz 27 (2026-12-12, x86), Faz 28 (2026-12-12, x86), Faz 29 (2026-12-12, x86), Faz 30 (2026-12-13, x86), Faz 31 (2026-12-13, x86), Faz 32 (2026-12-14, x86), Faz 33 (2026-12-14, x86), Faz 34 (2026-12-14, x86), Faz 35 (2026-12-18, x86 + öykünülmüş VM), Faz 36 (2026-12-18, x86 + öykünülmüş VM; 0.1.0 hazır, yayımlanmadı), Faz 37 (2026-12-22, x86 + öykünülmüş VM; yayımlanmadı), Faz 38 (2026-12-23, x86 + öykünülmüş VM; yayımlanmadı), Faz 39 (2026-12-23, x86 + öykünülmüş VM; yayımlanmadı), Faz 40 (2026-12-24, x86 + öykünülmüş VM; yayımlanmadı)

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
| 40 | Ağ ve saat arızaları, cihaz kaynak uyarıları, tek kayıt kilit dışında | 4 | tamam (x86 + öykünülmüş VM; kart ölçülmedi; 0.1.0 yayımlanmadı) |
| 41 | 0.1.0'dan geçiş, günler süren kopukluk, sonraki sürümün hazırlığı | 4 | aktif (kapı: devam, D-248) |

## Faz 41

**0.1.0 kurulu bir saha yeni sürüme geçer, gerekirse geri döner; cihaz günlerce ulaşılamaz kalır; sonraki sürüm yayına hazır olur, yayın kararı kullanıcıda. Kart yok (D-049): ölçümler x86 ya da öykünülmüş.**

| Adım | Durum | Commit |
| --- | --- | --- |
| [00-surum-gecisi](steps/faz-41/00-surum-gecisi.md) | tamam | (0089d5f) |
| [01-uzun-kopukluk](steps/faz-41/01-uzun-kopukluk.md) | tamam | (a1b0850) |
| [02-surum-hazirligi](steps/faz-41/02-surum-hazirligi.md) | tamam | (bu commit) |
| [03-faz41-kapisi](steps/faz-41/03-faz41-kapisi.md) | bekliyor |  |

Durum değerleri: bekliyor · yarım · tamam · atlandı · ertelendi

## Kullanıcıdan beklenen
- İki depo (D-223): bu depo `edgeslot-fleet` gizli (sunucu + süreç belgeleri); açık depo `edgeslot` (Apache-2.0) açık kalabilir. Açık deponun eski geçmişinde filo kodu ve süreç belgeleri durur (yeniden yazılmadı, D-222).
- Yeni oturumlar bu depoyla açılır, `muskec06/edgeslot` ikinci depo olarak eklenir (docs/CONTINUE.md).
- Resmî marka sorgusu (TÜRKPATENT/EUIPO/USPTO) sizde. **0.1.0 yayını (D-244):** imzalı dosyalar ve anahtar sizde; Release sayfasını siz açarsınız (etiket v0.1.0, hedef edgeslot `3f60c68`, metin docs/release-notes-0.1.0.md). Açılana dek README'deki kurulum adresi 404 verir. Hostslot ayrı repo ve bağımsız (D-065).
- İmza anahtarı (parmak izi `817df9dbef71d678`) üretildi, çevrimdışı saklayın. CI'ın da imzalaması için iki depoda Settings → Secrets and variables → Actions: sır `EDGESLOT_RELEASE_KEY` (.key metni), değişken `EDGESLOT_RELEASE_PUB` (.pub metni). Devir: edgeslot:docs/SECURITY.md "Release keys".
- Açık depoda GitHub ayarları (oturumun erişimi izin vermedi, 403): açıklama + konular, Settings → Security'de "Private vulnerability reporting" (edgeslot:SECURITY.md buna yönlendiriyor), birleşmiş `wip/05b-ajan-kurulum` dalını silmek.
- Kart elde olursa (isteğe bağlı ek kanıt, açık depoda): `bash edgeslot:scripts/board_run.sh footprint|sandbox|soak|docker-compare`.

## Denenip alınmayanlar (en fazla 5 satır; eskiler history'ye)
- Yedekte tabloları kilit altında kopyalamak (faz-30/05): kilit 28–132 ms, +236 MB; yerine cihazlar parça parça yazıldı.

## Devir notları (son 3)

### faz-41/02-surum-hazirligi — tamam (bu commit)
- İki depo 0.1.1 (açık depo dafacbe, sabitlendi): Cargo, CHANGELOG "not released yet", yayın notu taslağı docs/release-notes-0.1.1.md. Dört mimari imzasız derlendi (7,5 dk)
- `scripts/release_update.py` (~3 dk; `--old` imzalı 0.1.0 klasörü): install.sh ile 0.1.0 → 0.1.1 → 0.1.0; kanaldan ve filo yayınıyla ajanın ve çalışma zamanının kendini güncellemesi (aynı süreç, 30 s deneme); açılmayan sürüm kendiliğinden geri döner. `results/2026-12-24-release-update.json` 23/23
- Sunucu elle denendi: imzalı 0.1.0 `install_fleet.sh` üstüne 0.1.1; yedek alındı, veri biçimi 2 → 3
- Yayın için kalan: "Release yap" → o commit'ten imzalı derleme, README'de iki adres, GitHub Release (kullanıcı)
- Açık/sorun: betiğin varsayılan `--old` yolu (0.1.0'ı kaynaktan derler) koşulmadı; kapı 36'nın `version` kontrolü 0.1.0 sayısına bağlı, 41/03'te yenisi yazılacak

### faz-41/01-uzun-kopukluk — tamam (a1b0850)
- Ne var: `scripts/long_outage.py` (2,5 dk): üç gün kopukluk (saat atlatarak; ajan ayrıca 2000 kat hızlı saatte), %5 ve %20 paket kaybı (`nft numgen`, ağ ad alanında). `results/2026-12-24-long-outage.json` 20/20
- Bulunan (düzeltildi, açık depo 3278fe7): ajanın günlüğü; üç günde 28 074 satır → 292 (x86, hızlı saat). Ajanın belleği, dosyaları sabit (4,2 MB, x86)
- Dönüş ~2 s; yapılandırma ve sürüm kendiliğinden gelir, tek uyarı açık kalır ve 2 dk sonra kapanır. %20 kayıpta nabız arası en çok 5 s (önceki koşularda 8–9 s)
- Açık/sorun: gecikme ve sırasız paket denenmedi (`netem` yok); kopukken ölçülen saha verisi kaybolur (cihazda biriktirme yok, ayrı bir özellik olur). Düzeltme sonraki sürümle gelir

### faz-41/00-surum-gecisi — tamam (0089d5f)
- Ne var: `scripts/version_change.py` (~1,5 dk), imzalı 0.1.0 dosyalarıyla (`--old`; yoksa 0.1.0 commit'inden derler): karışık sürümler, yayın sürerken öldürülen sunucudan geçiş, geri dönüş, cihazın ileri-geri gidişi. `results/2026-12-24-version-change.json` 44/44
- Bulunan (düzeltildi): 40/02 günlük biçimini değiştirmiş, veri biçimi numarasını artırmamıştı; artık 3
- docs/FLEET.md "Upgrading": karışık sürümler ve dönüş yolu
- Açık/sorun: çalışma zamanının ve ajanın kendini güncellemesi (OTA) yeni sürüm numarası ister, 41/02'de sınanacak
