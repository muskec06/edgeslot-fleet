# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-36/01-temiz-makinede-ilk-kurulum
**Rapor sayacı:** 1/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-18-faz-35-faz-sonu.md
**Tamamlanan fazlar:** Faz 0 (2026-12-03, x86), Faz 1 (2026-12-04, sanal donanım, D-049), Faz 2 (2026-12-04, sanal donanım), Faz 3 (2026-12-04, sanal donanım; yayın yok, D-062), Faz 4 (2026-12-05, sanal donanım), Faz 5 (2026-12-05, sanal donanım), Faz 6 (2026-12-05, x86 + registry:2), Faz 7 (2026-12-05, x86 + registry:2), Faz 8 (2026-12-05, sanal + ARM öykünme/bulut VM), Faz 9 (2026-12-06, x86 + aarch64 bulut VM), Faz 10 (2026-12-06, x86), Faz 11 (2026-12-06, x86 + aarch64 bulut VM), Faz 12 (2026-12-07, x86 + aarch64 bulut VM), Faz 13 (2026-12-07, x86 + aarch64 bulut VM), Faz 14 (2026-12-07, x86 + aarch64 bulut VM), Faz 15 (2026-12-08, x86 + aarch64 bulut VM), Faz 16 (2026-12-08, x86 + aarch64 bulut VM), Faz 17 (2026-12-08, x86 + aarch64 bulut VM), Faz 18 (2026-12-08, x86), Faz 19 (2026-12-08, x86), Faz 20 (2026-12-09, x86), Faz 21 (2026-12-09, x86), Faz 22 (2026-12-10, x86), Faz 23 (2026-12-10, x86), Faz 24 (2026-12-10, x86), Faz 25 (2026-12-11, x86), Faz 26 (2026-12-11, x86), Faz 27 (2026-12-12, x86), Faz 28 (2026-12-12, x86), Faz 29 (2026-12-12, x86), Faz 30 (2026-12-13, x86), Faz 31 (2026-12-13, x86), Faz 32 (2026-12-14, x86), Faz 33 (2026-12-14, x86), Faz 34 (2026-12-14, x86), Faz 35 (2026-12-18, x86 + öykünülmüş VM)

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
| 36 | Sürüm 0.1.0 ve ilk kullanıcı: sürüm dosyaları, temiz makinede kurulum, imza anahtarı devri | 4 | aktif (kapı: devam, D-226) |

## Faz 36

**Sürüm 0.1.0 ve ilk kullanıcı: iki depoda 0.1.0 sürüm dosyaları (yayın yalnız kullanıcı "Release yap" derse), README'yi izleyen temiz makinede kurulum, yayın imza anahtarının devri. Kart yok (D-049): ölçümler x86 ya da öykünülmüş.**

| Adım | Durum | Commit |
| --- | --- | --- |
| [00-surum-0-1-0](steps/faz-36/00-surum-0-1-0.md) | tamam (yalnız hazırlık, D-227) | (bu commit) |
| [01-temiz-makinede-ilk-kurulum](steps/faz-36/01-temiz-makinede-ilk-kurulum.md) | bekliyor |  |
| [02-imza-anahtari-devri](steps/faz-36/02-imza-anahtari-devri.md) | bekliyor |  |
| [03-faz36-kapisi](steps/faz-36/03-faz36-kapisi.md) | bekliyor |  |

Durum değerleri: bekliyor · yarım · tamam · atlandı · ertelendi

## Kullanıcıdan beklenen
- İki depo (D-223): bu depo `edgeslot-fleet` gizli (sunucu + süreç belgeleri); açık depo `edgeslot` (Apache-2.0) açık kalabilir. Açık deponun eski geçmişinde filo kodu ve süreç belgeleri durur (yeniden yazılmadı, D-222).
- Yeni oturumlar bu depoyla açılır, `muskec06/edgeslot` ikinci depo olarak eklenir (docs/CONTINUE.md).
- Resmî marka sorgusu (TÜRKPATENT/EUIPO/USPTO) sizde. 0.1.0 hazır, yayımlanmadı (kullanıcı: "Yalnız hazırla", D-227); yayın için "Release yap" yeterli: etiketler v0.1.0, iş akışı yapıtları, açık depoda GitHub Release (notu docs/release-notes-0.1.0.md). Hostslot ayrı repo ve bağımsız (D-065).
- Gizli depoda CI başlamıyor: GitHub "recent account payments have failed or your spending limit needs to be increased" diyor (Settings → Billing & plans). Düzelene kadar bu depoda yalnız yerel check koşuyor. Ücretsiz planda gizli depo için ayda 2000 dakika.
- Yayın imzası için (yayın kararı verilince): `edgeslotd keygen edgeslot-release` ile anahtar; iki depoda Settings → Secrets and variables → Actions: sır `EDGESLOT_RELEASE_KEY` (.key metni), değişken `EDGESLOT_RELEASE_PUB` (.pub metni). Yoksa release iş akışı geçici anahtarla imzalar ve klasöre UNSIGNED.txt koyar.
- Kart elde olursa (isteğe bağlı ek kanıt, açık depoda): `bash edgeslot:scripts/board_run.sh faz0|sandbox|soak|docker-karsilastirma`.

## Denenip alınmayanlar (en fazla 5 satır; eskiler history'ye)
- Yedekte tabloları kilit altında kopyalamak (faz-30/05): kilit 28–132 ms, +236 MB; yerine cihazlar parça parça yazıldı.

## Devir notları (son 3)

### faz-36/00-surum-0-1-0 — tamam (bu commit)
- Ne var: iki depoda sürüm 0.1.0 (açık c41e1cf; CHANGELOG "prepared 2026-12-18, not yet released", README durumu), sabit commit c41e1cf, yayın notu taslağı docs/release-notes-0.1.0.md; etiket ve GitHub Release yok (kullanıcı: yalnız hazırla)
- Sonraki adımın kullanacağı: `bash edgeslot:scripts/release_ci.sh --tag v0.1.0` (sürüm klasörü), `bash scripts/release_fleet_ci.sh --tag v0.1.0`
- Ölçüm (x86): açık 4 mimari ×2 294 s, 0 fark, 4 slot; filo 3 mimari 804 s, 0 fark, 5 slot; dosyalar ve SHA-256'lar results/2026-12-18-release-0.1.0-prepared.json (geçici anahtar: slot özetleri gerçek anahtarla değişir)
- Karar: D-227
- Açık/sorun: sürüm klasöründe install.sh yok (README ayrı indirmeyi söylüyor) → 01'de temiz makinede sınanıp eklenecek

### faz-35/04-faz35-kapisi — tamam (78eccdd)
- Ne var: scripts/gate_faz35.py (VM systemd, biçim 5 günlüğü, CI sürüm betiği + iki kurulum testi, iş akışları, yükseltme 0→2 ve 1→2, önceki kapılar); bu deponun check.sh'ı kendi TMPDIR'ı ve eski klasör temizliğiyle; gate_faz28/29 ajan testini burada, lockfile testini sabit açık kaynakta koşar
- Açık depo (027fafa): qemu altında kök olmadan eklentiler tek kullanıcı ve kısıtsız → o durumda descriptor testi atlanır; after_timeout testi start_all'dan önce ölçer → açık CI yeşil
- Ölçüm (x86): kapı 41/41 (tmp, bulk28, lock, backup yeniden koştu; nedenler results/2026-12-18-gate-faz35.json `rerun`); yedekte en uzun nabız 48,6 ms (ilk 72,7, sessiz 50,9)
- Karar: D-226 (devam; Faz 36; yayın kullanıcıda)
- Açık/sorun: yedek nabzı sınırda; gizli depoda CI ödeme yüzünden yok

### faz-35/03-surum-otomasyonu — tamam (8191ac7)
- Ne var: açıkta edgeslot:scripts/release_ci.sh + release.yml (4 mimari, `--repro` farkta artık hata, her slot yalnız .pub ile açılır, SHA256SUMS; yalnız yapıt, Release yok) ve workflow_check.py; burada release_fleet_ci.sh (açık sürüm sabit commit'ten, cargo'nun kendi kopyası: public_src.sh) + release.yml; release_fleet.sh `--repro`
- Sonraki adımın kullanacağı: `bash scripts/release_fleet_ci.sh [--tag vX]`; check.sh release-dry aynı betik (x86) + install_fleet + `install.sh --fleet` uçtan uca; upgrade_check.py eski sunucuyu açık deponun geçmişinden kurar
- Ölçüm (x86): açık 4 mimari ×2 derleme 253 s, 0 fark; filo 3 mimari 701 s, 0 fark, 5 slot doğrulandı; yükseltme biçim 0→2 (faz-30) ve 1→2 (faz-34) tamam
- Karar: D-225
- Açık/sorun: açık depoda CI 14 Aralık'tan beri kırmızı: test-armv7-qemu `a_plugin_cannot_reach_another_plugins_descriptors` (qemu-user altında fd'ye ulaşıyor; yerelde atlanıyor) → 04'te; iş akışları CI'da hiç koşmadı (gizli depoda ödeme)
