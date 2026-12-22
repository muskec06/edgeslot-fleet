# 02 — TLS vekili ardında çok cihaz

**Amaç:** Belge "Debian nginx'i çekirdek başına ~380 cihazda tıkanır, 10000'e çıkar" diyor; bu hesap, ölçüm değil. Ajan https'te her istek için ayrı curl süreci açar: her istek yeni TLS el sıkışması.

**Oku:** docs/FLEET.md (TLS, ölçek), crates/edgeslot-fleet/examples/fleet_load.rs, results/2026-12-09-fleet-wait.json, edgeslot:crates/edgeslot-tool/src/http.rs (curl).

**Yapılacaklar**
- Belgedeki nginx ayarıyla ve varsayılanıyla 1000 ve 5000 bekleyen cihaz, x86: nabız p99, hata sayısı, nginx işlemci ve belleği; vekilsiz ölçümle yan yana.
- Yeniden başlatmada hep birlikte dönüş (nginx reload ve restart).
- Sınır çıkarsa ayar ya da belge düzeltilir.

**Kapsam dışı:** Kart tarafı ölçümü (kart yok).

**Bitti sayılır:** results/'da ölçüm; belgedeki sayı ölçülmüş değerle değişir.
