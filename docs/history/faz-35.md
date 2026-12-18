# Faz 35 — eski devir notları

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
