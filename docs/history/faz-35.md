# Faz 35 — eski devir notları

### faz-35/00a-filo-depo-hazirlik — tamam (9f6c42c)
- Ne var: scripts/split_fleet.py (gizli deponun ağacı: subtree geçmişi 76 commit, git bağımlılığı sabit commit'te, gömülü install.sh kopyası + yeni depoda sync_runtime.sh, ajan testi tests/agent.rs, 32 betik, FLEET.md, filo sonuçları, kendi check.sh'ı)
- Sonraki adımın kullanacağı: `python3 scripts/split_fleet.py --out <d> [--rev <push edilmiş commit>]`; açık taraf listesi 00b dosyasında
- Çalıştır: üretilen ağaçta `bash scripts/check.sh`
- Ölçüm (x86): üretilen ağaçta check temiz (fmt, clippy, 3 musl hedefi, birim + ajan testleri, scope-scan, panel-xss)
- Karar: D-222 (ad önerisi edgeslot-fleet; açık depo geçmişi yeniden yazılmaz)
- Açık/sorun: açık depoda ajan–sunucu uçtan uca testi kalmaz → gizli depoda gece açık main'e karşı koşulacak
