# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-40/03-faz40-kapisi
**Rapor sayacı:** 3/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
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
| [00-ag-ve-saat](steps/faz-40/00-ag-ve-saat.md) | tamam | (6a4b2cf) |
| [01-cihaz-uyarilari](steps/faz-40/01-cihaz-uyarilari.md) | tamam | (1bfa73f) |
| [02-tek-kayit-kilidi](steps/faz-40/02-tek-kayit-kilidi.md) | tamam | (bu commit) |
| [03-faz40-kapisi](steps/faz-40/03-faz40-kapisi.md) | bekliyor |  |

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

### faz-40/02-tek-kayit-kilidi — tamam (bu commit)
- Ne var: hiçbir `fsync` depo kilidi altında değil; onay yine elektrik kesintisine dayanır. Günlük (`journal.rs`) her kayıt türünü, silmeyi ve yayın farkını taşır; açılışta sırayla yeniden yapılır
- `scripts/slow_fsync.py` (her `fsync` 200 ms, 10 000 cihaz, x86): en uzun nabız 604/419/26 941/3 659 ms → 20/17/21/39 ms (tekil/kayıt/çevrimdışı/yayın), SIGKILL sonrası 0 kayıp; `results/2026-12-24-slow-fsync.json`. `check.sh`'te küçük hâli `slow-fsync`
- Elektrik kesintisi yeniden: 24 kesinti, 719 değişiklik, 0 kayıp (`results/2026-12-24-power-cut.json`, öykünülmüş). Dolu disk 21/21, bozuk disk 70/70; 10 000 cihazda en uzun nabız 64 ms (sınır 100)
- Yan bulgular: olay günlüğü dönerken eski parçanın `fsync`'i kaçabilirdi; kesintide toplu değişiklik birkaç cihazda kalabilirdi (nabız kuyruğundaki kayıt günlükten önce yazılabiliyordu); ikisi de kapatıldı
- Açık/sorun: çok yavaş diskte 30 s'de yazılamayan kayıtlar kapanışta `batches/`'te kalır, sunucu bunu yazar; o hâlde eski sürüme dönülmemeli (docs/FLEET.md). Tek cihaz bir değişikliği yine ~0,6 s bekler (üç `fsync`)

### faz-40/01-cihaz-uyarilari — tamam (1bfa73f)
- Ne var: panelde ve API'de iki yeni uyarı kuralı (cihaz diski, cihaz belleği), yüzde eşikli; sunucunun kendi disk uyarısı inode'u ve salt okunur diski de görür; metrikler `disk_files_free`, `disk_read_only`
- `scripts/bad_disk.py` (24 sn, dört parça yan yana): inode'u biten ve ext4 hatasıyla salt okunura dönen disk, sunucuda ve cihazda; `results/2026-12-24-bad-disk.json` 70/70. `check.sh`'te `bad-disk` aşaması
- Bulunup düzeltilen (açık depo): salt okunur diskte ajan hiç başlamıyordu; plugin günlük dosyası açılamayınca başlamıyordu; sürüm ve yapılandırma kalıcı hata sayılıyordu
- Sunucuda açık çıkmadı: nabızlar sürdü, onaylanan her şey yerinde. Salt okunur diskte yeniden başlatılan sunucu nedenini yazıp kapanır (fsck gerekir)
- Açık/sorun: 0.1.0 ajanı inode ve salt okunur bilgisini göndermez (boş yer ve belleği gönderir); xfs/btrfs hata durumu denenmedi

### faz-40/00-ag-ve-saat — tamam (6a4b2cf)
- Ne var: `scripts/net_faults.py` (4 dk): gerçek ajan ve sunucu arasında yavaş/düşen bağlantı, 1 MB'ta kesilen indirme, sessiz ağ, ret, ölen sunucu; 1970 ve ±400 gün saat, sunucunun saati ±1 yıl; 1000/5000 cihazın birden dönüşü. `results/2026-12-23-net-faults.json`: 35/35
- Bulunan açık (D-245, açık depo d973c5e): saati 5 dakikadan çok sapan cihaz sonsuza dek 401 alıyordu, saha verisi de kaydolmuyordu; artık sunucunun imzalı saatiyle sürer
- Ağda açık çıkmadı: 6 MB'lık paket kesile kesile 6,0 MB indi; sessiz ağdan sonra dönüş 28 s (30 s okuma sınırı), 5000 cihaz dönerken en uzun yanıt 134 ms
- `check.sh`'te `wrong-clock` aşaması (libfaketime ve root ister, yoksa atlar; CI'da atlanır)
- Açık/sorun: https'te sertifika tarihi hâlâ doğruya yakın saat ister; paket kaybı (netem) bu çekirdekte yok, denenmedi; kopukluk en çok 35 s sınandı, saatlercesi değil. 0.1.0'daki ajan düzeltmeyi içermez, sonraki sürümle gelir
- 0.1.0: dosyalar ve imzalı sunucu paketi kullanıcıda; GitHub Release'i kullanıcı açacak (D-244)
