# Faz 35 — tablo ve eski devir notları

## Faz 35

**Yayının kalan açıkları: filo sunucusu gerçek init (systemd) altında, geçmiş günlük kaydını küçültme, sürüm derlemesinin CI'da tekrarı; kapıda yayın sorusu yeniden (D-220). Kart yok (D-049): ölçümler x86.**

| Adım | Durum | Commit |
| --- | --- | --- |
| [00a-filo-depo-hazirlik](steps/faz-35/00a-filo-depo-hazirlik.md) | tamam | (9f6c42c) |
| [00b-filo-depo-tasima](steps/faz-35/00b-filo-depo-tasima.md) | tamam | (de80fa6) |
| [01-systemd-ile-sunucu](steps/faz-35/01-systemd-ile-sunucu.md) | tamam | (cb4e815) |
| [02-gunluk-kaydi-kucultme](steps/faz-35/02-gunluk-kaydi-kucultme.md) | tamam | (3376db2) |
| [03-surum-otomasyonu](steps/faz-35/03-surum-otomasyonu.md) | tamam | (8191ac7) |
| [04-faz35-kapisi](steps/faz-35/04-faz35-kapisi.md) | tamam | (78eccdd) |

### faz-35/00a-filo-depo-hazirlik — tamam (9f6c42c)
- Ne var: scripts/split_fleet.py (gizli deponun ağacı: subtree geçmişi 76 commit, git bağımlılığı sabit commit'te, gömülü install.sh kopyası + yeni depoda sync_runtime.sh, ajan testi tests/agent.rs, 32 betik, FLEET.md, filo sonuçları, kendi check.sh'ı)
- Sonraki adımın kullanacağı: `python3 scripts/split_fleet.py --out <d> [--rev <push edilmiş commit>]`; açık taraf listesi 00b dosyasında
- Çalıştır: üretilen ağaçta `bash scripts/check.sh`
- Ölçüm (x86): üretilen ağaçta check temiz (fmt, clippy, 3 musl hedefi, birim + ajan testleri, scope-scan, panel-xss)
- Karar: D-222 (ad önerisi edgeslot-fleet; açık depo geçmişi yeniden yazılmaz)
- Açık/sorun: açık depoda ajan–sunucu uçtan uca testi kalmaz → gizli depoda gece açık main'e karşı koşulacak

### faz-35/00b-filo-depo-tasima — tamam (de80fa6)
- Ne var: bu depo (geçmişli sunucu, runtime git bağımlılığı @ açık commit, release_fleet.sh, sync_runtime.sh, tests/agent.rs, check.sh + CI gece açık main'e karşı, süreç belgeleri); açık depo arındı (sunucu, 32 betik, sonuçlar, süreç belgeleri, filo birim/Caddy dosyaları çıktı; README/FLEET.md cihaz tarafı, SECURITY/CHANGELOG/NOTICE/CLAUDE.md İngilizce ve sade)
- Sonraki adımın kullanacağı: `bash scripts/release_fleet.sh --key K [--runtime-dist <açık dist>]`, `bash scripts/sync_runtime.sh <commit>`, doc_check `--refs-only`
- Çalıştır: `bash scripts/check.sh` (bu depo) · `bash ../edgeslot/scripts/check.sh`
- Ölçüm (x86): iki depoda check temiz; bu depoda 132 test
- Karar: D-223 (iki depo düzeni, sürüm eşitliği, `edgeslot:` öneki)
- Açık/sorun: install.sh --fleet'in sunucuya karşı uçtan uca testi (açıkta test_install_sh'ın filo kısmı) artık hiçbir check'te koşmuyor → 03'te açık dist + FLEET_BIN ile buraya

### faz-35/01-systemd-ile-sunucu — tamam (cb4e815)
- Ne var: scripts/vm_fleet_init.py (açık deponun vm_init.py yardımcıları; Debian 12 VM, iki açılış: install_fleet → yeniden başlatma → SIGKILL → aynı VM'de `curl …/install.sh | sh -s -- --fleet` cihaz kurulumu → işaretsiz klasörle yükseltme → `--uninstall --purge`), FLEET.md notu
- Sonraki adımın kullanacağı: `python3 scripts/vm_fleet_init.py --out <json>` (gate_faz35 çağırır; root + debootstrap gerekir)
- Çalıştır: `python3 scripts/vm_fleet_init.py --out results/<tarih>-vm-fleet-init.json`
- Ölçüm (öykünülmüş, qemu TCG; kart/sunucu sayısı değil): 15/15; kurulum 12,3 s, SIGKILL sonrası geri gelme 9,4 s, cihaz kurulumu 16,7 s, yükseltme 15,3 s; açılış sonrası sunucu RSS 4496 KB; toplam 227,1 s
- Bulgu: yeni kurulumda da 'yükseltme yedeği' alınıyordu (install_fleet.sh `dist/`'i veri klasörüne önce koyuyor, sunucu klasörü işaretsiz eski veri sanıyordu) → upgrade::state `dist`, `dist.new`, `upgrade-backups` dışında boş klasörü yeni sayar; birim testi + test_install_fleet `no_backup_on_new`
- Açık/sorun: install.sh --fleet uçtan uca artık VM'de sınanıyor ama check.sh'ta değil (03'te FLEET_BIN ile test_install_sh)

### faz-35/02-gunluk-kaydi-kucultme — tamam (3376db2)
- Ne var: geçmiş biçim 5 (DATA_FORMAT 2): günlük kaydı cihaz günlerinin yalnız değişimini taşır (her günün en sık değişimi bir kez + farklı değişen cihazlar); kayıt dayandığı anlık görüntünün özetini ve sıra numarasını taşır, iki kez ya da yeni görüntü üstüne uygulanmaz; biçim 4 kayıtları okunur
- Sonraki adımın kullanacağı: `cargo run -p edgeslot-fleet --release --example device_days` (journal_bytes, same_after_reload)
- Çalıştır: `cargo test -p edgeslot-fleet --lib history devdays`
- Ölçüm (x86, 10k cihaz, 35 gün; kartta ölçülmedi): kayıt 310 080 → 2 506 B, yazma 13,6 ms, yeniden yükleme aynı; hedef ≤40 KB
- Karar: D-224
- Açık/sorun: scripts/upgrade_check.py açık deponun bölünmeden önceki commit'ine (d0bd3c8) worktree açar, bu depoda yok; check.sh çağırmıyor → 03'te sürüm etiketine bağlanacak

### faz-35/03-surum-otomasyonu — tamam (8191ac7)
- Ne var: açıkta edgeslot:scripts/release_ci.sh + release.yml (4 mimari, `--repro` farkta artık hata, her slot yalnız .pub ile açılır, SHA256SUMS; yalnız yapıt, Release yok) ve workflow_check.py; burada release_fleet_ci.sh (açık sürüm sabit commit'ten, cargo'nun kendi kopyası: public_src.sh) + release.yml; release_fleet.sh `--repro`
- Sonraki adımın kullanacağı: `bash scripts/release_fleet_ci.sh [--tag vX]`; check.sh release-dry aynı betik (x86) + install_fleet + `install.sh --fleet` uçtan uca; upgrade_check.py eski sunucuyu açık deponun geçmişinden kurar
- Ölçüm (x86): açık 4 mimari ×2 derleme 253 s, 0 fark; filo 3 mimari 701 s, 0 fark, 5 slot doğrulandı; yükseltme biçim 0→2 (faz-30) ve 1→2 (faz-34) tamam
- Karar: D-225
- Açık/sorun: açık depoda CI 14 Aralık'tan beri kırmızı: test-armv7-qemu `a_plugin_cannot_reach_another_plugins_descriptors` (qemu-user altında fd'ye ulaşıyor; yerelde atlanıyor) → 04'te; iş akışları CI'da hiç koşmadı (gizli depoda ödeme)

### faz-35/04-faz35-kapisi — tamam (78eccdd)
- Ne var: scripts/gate_faz35.py (VM systemd, biçim 5 günlüğü, CI sürüm betiği + iki kurulum testi, iş akışları, yükseltme 0→2 ve 1→2, önceki kapılar); bu deponun check.sh'ı kendi TMPDIR'ı ve eski klasör temizliğiyle; gate_faz28/29 ajan testini burada, lockfile testini sabit açık kaynakta koşar
- Açık depo (027fafa): qemu altında kök olmadan eklentiler tek kullanıcı ve kısıtsız → o durumda descriptor testi atlanır; after_timeout testi start_all'dan önce ölçer → açık CI yeşil
- Ölçüm (x86): kapı 41/41 (tmp, bulk28, lock, backup yeniden koştu; nedenler results/2026-12-18-gate-faz35.json `rerun`); yedekte en uzun nabız 48,6 ms (ilk 72,7, sessiz 50,9)
- Karar: D-226 (devam; Faz 36; yayın kullanıcıda)
- Açık/sorun: yedek nabzı sınırda; gizli depoda CI ödeme yüzünden yok
