# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-35/04-faz35-kapisi
**Rapor sayacı:** 1/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-18-faz-35-ara.md
**Tamamlanan fazlar:** Faz 0 (2026-12-03, x86), Faz 1 (2026-12-04, sanal donanım, D-049), Faz 2 (2026-12-04, sanal donanım), Faz 3 (2026-12-04, sanal donanım; yayın yok, D-062), Faz 4 (2026-12-05, sanal donanım), Faz 5 (2026-12-05, sanal donanım), Faz 6 (2026-12-05, x86 + registry:2), Faz 7 (2026-12-05, x86 + registry:2), Faz 8 (2026-12-05, sanal + ARM öykünme/bulut VM), Faz 9 (2026-12-06, x86 + aarch64 bulut VM), Faz 10 (2026-12-06, x86), Faz 11 (2026-12-06, x86 + aarch64 bulut VM), Faz 12 (2026-12-07, x86 + aarch64 bulut VM), Faz 13 (2026-12-07, x86 + aarch64 bulut VM), Faz 14 (2026-12-07, x86 + aarch64 bulut VM), Faz 15 (2026-12-08, x86 + aarch64 bulut VM), Faz 16 (2026-12-08, x86 + aarch64 bulut VM), Faz 17 (2026-12-08, x86 + aarch64 bulut VM), Faz 18 (2026-12-08, x86), Faz 19 (2026-12-08, x86), Faz 20 (2026-12-09, x86), Faz 21 (2026-12-09, x86), Faz 22 (2026-12-10, x86), Faz 23 (2026-12-10, x86), Faz 24 (2026-12-10, x86), Faz 25 (2026-12-11, x86), Faz 26 (2026-12-11, x86), Faz 27 (2026-12-12, x86), Faz 28 (2026-12-12, x86), Faz 29 (2026-12-12, x86), Faz 30 (2026-12-13, x86), Faz 31 (2026-12-13, x86), Faz 32 (2026-12-14, x86), Faz 33 (2026-12-14, x86), Faz 34 (2026-12-14, x86)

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
| 35 | Yayının kalan açıkları: systemd altında sunucu, küçük günlük kaydı, CI sürüm derlemesi | 4 | aktif (kapı: devam, D-220) |

## Faz 35

**Yayının kalan açıkları: filo sunucusu gerçek init (systemd) altında, geçmiş günlük kaydını küçültme, sürüm derlemesinin CI'da tekrarı; kapıda yayın sorusu yeniden (D-220). Kart yok (D-049): ölçümler x86.**

| Adım | Durum | Commit |
| --- | --- | --- |
| [00a-filo-depo-hazirlik](steps/faz-35/00a-filo-depo-hazirlik.md) | tamam | (9f6c42c) |
| [00b-filo-depo-tasima](steps/faz-35/00b-filo-depo-tasima.md) | tamam | (de80fa6) |
| [01-systemd-ile-sunucu](steps/faz-35/01-systemd-ile-sunucu.md) | tamam | (cb4e815) |
| [02-gunluk-kaydi-kucultme](steps/faz-35/02-gunluk-kaydi-kucultme.md) | tamam | (3376db2) |
| [03-surum-otomasyonu](steps/faz-35/03-surum-otomasyonu.md) | tamam | (bu commit) |
| [04-faz35-kapisi](steps/faz-35/04-faz35-kapisi.md) | bekliyor |  |

Durum değerleri: bekliyor · yarım · tamam · atlandı · ertelendi

## Kullanıcıdan beklenen
- İki depo (D-223): bu depo `edgeslot-fleet` gizli (sunucu + süreç belgeleri); açık depo `edgeslot` (Apache-2.0) açık kalabilir. Açık deponun eski geçmişinde filo kodu ve süreç belgeleri durur (yeniden yazılmadı, D-222).
- Yeni oturumlar bu depoyla açılır, `muskec06/edgeslot` ikinci depo olarak eklenir (docs/CONTINUE.md).
- Resmî marka sorgusu (TÜRKPATENT/EUIPO/USPTO) ve yayın onayı (Release yap / yalnız hazırla / ertele) sizde. Hostslot ayrı repo ve bağımsız (D-065).
- Gizli depoda CI başlamıyor: GitHub "recent account payments have failed or your spending limit needs to be increased" diyor (Settings → Billing & plans). Düzelene kadar bu depoda yalnız yerel check koşuyor. Ücretsiz planda gizli depo için ayda 2000 dakika.
- Yayın imzası için (yayın kararı verilince): `edgeslotd keygen edgeslot-release` ile anahtar; iki depoda Settings → Secrets and variables → Actions: sır `EDGESLOT_RELEASE_KEY` (.key metni), değişken `EDGESLOT_RELEASE_PUB` (.pub metni). Yoksa release iş akışı geçici anahtarla imzalar ve klasöre UNSIGNED.txt koyar.
- Kart elde olursa (isteğe bağlı ek kanıt, açık depoda): `bash edgeslot:scripts/board_run.sh faz0|sandbox|soak|docker-karsilastirma`.

## Denenip alınmayanlar (en fazla 5 satır; eskiler history'ye)
- Yedekte tabloları kilit altında kopyalamak (faz-30/05): kilit 28–132 ms, +236 MB; yerine cihazlar parça parça yazıldı.

## Devir notları (son 3)

### faz-35/03-surum-otomasyonu — tamam (bu commit)
- Ne var: açıkta edgeslot:scripts/release_ci.sh + release.yml (4 mimari, `--repro` farkta artık hata, her slot yalnız .pub ile açılır, SHA256SUMS; yalnız yapıt, Release yok) ve workflow_check.py; burada release_fleet_ci.sh (açık sürüm sabit commit'ten, cargo'nun kendi kopyası: public_src.sh) + release.yml; release_fleet.sh `--repro`
- Sonraki adımın kullanacağı: `bash scripts/release_fleet_ci.sh [--tag vX]`; check.sh release-dry aynı betik (x86) + install_fleet + `install.sh --fleet` uçtan uca; upgrade_check.py eski sunucuyu açık deponun geçmişinden kurar
- Ölçüm (x86): açık 4 mimari ×2 derleme 253 s, 0 fark; filo 3 mimari 701 s, 0 fark, 5 slot doğrulandı; yükseltme biçim 0→2 (faz-30) ve 1→2 (faz-34) tamam
- Karar: D-225
- Açık/sorun: açık depoda CI 14 Aralık'tan beri kırmızı: test-armv7-qemu `a_plugin_cannot_reach_another_plugins_descriptors` (qemu-user altında fd'ye ulaşıyor; yerelde atlanıyor) → 04'te; iş akışları CI'da hiç koşmadı (gizli depoda ödeme)

### faz-35/02-gunluk-kaydi-kucultme — tamam (3376db2)
- Ne var: geçmiş biçim 5 (DATA_FORMAT 2): günlük kaydı cihaz günlerinin yalnız değişimini taşır (her günün en sık değişimi bir kez + farklı değişen cihazlar); kayıt dayandığı anlık görüntünün özetini ve sıra numarasını taşır, iki kez ya da yeni görüntü üstüne uygulanmaz; biçim 4 kayıtları okunur
- Sonraki adımın kullanacağı: `cargo run -p edgeslot-fleet --release --example device_days` (journal_bytes, same_after_reload)
- Çalıştır: `cargo test -p edgeslot-fleet --lib history devdays`
- Ölçüm (x86, 10k cihaz, 35 gün; kartta ölçülmedi): kayıt 310 080 → 2 506 B, yazma 13,6 ms, yeniden yükleme aynı; hedef ≤40 KB
- Karar: D-224
- Açık/sorun: scripts/upgrade_check.py açık deponun bölünmeden önceki commit'ine (d0bd3c8) worktree açar, bu depoda yok; check.sh çağırmıyor → 03'te sürüm etiketine bağlanacak

### faz-35/01-systemd-ile-sunucu — tamam (cb4e815)
- Ne var: scripts/vm_fleet_init.py (açık deponun vm_init.py yardımcıları; Debian 12 VM, iki açılış: install_fleet → yeniden başlatma → SIGKILL → aynı VM'de `curl …/install.sh | sh -s -- --fleet` cihaz kurulumu → işaretsiz klasörle yükseltme → `--uninstall --purge`), FLEET.md notu
- Sonraki adımın kullanacağı: `python3 scripts/vm_fleet_init.py --out <json>` (gate_faz35 çağırır; root + debootstrap gerekir)
- Çalıştır: `python3 scripts/vm_fleet_init.py --out results/<tarih>-vm-fleet-init.json`
- Ölçüm (öykünülmüş, qemu TCG; kart/sunucu sayısı değil): 15/15; kurulum 12,3 s, SIGKILL sonrası geri gelme 9,4 s, cihaz kurulumu 16,7 s, yükseltme 15,3 s; açılış sonrası sunucu RSS 4496 KB; toplam 227,1 s
- Bulgu: yeni kurulumda da 'yükseltme yedeği' alınıyordu (install_fleet.sh `dist/`'i veri klasörüne önce koyuyor, sunucu klasörü işaretsiz eski veri sanıyordu) → upgrade::state `dist`, `dist.new`, `upgrade-backups` dışında boş klasörü yeni sayar; birim testi + test_install_fleet `no_backup_on_new`
- Açık/sorun: install.sh --fleet uçtan uca artık VM'de sınanıyor ama check.sh'ta değil (03'te FLEET_BIN ile test_install_sh)
