# 03 — Cihaz kaydı kilit dışında yazılsın

**Amaç:** En uzun nabız yanıtının tabanı (yedekte 42–48 ms, x86) cihaz kaydının depo kilidi altında `fsync`'lenmesi: ölçülen tek tutuş 50 ms'ye çıktı (faz-37/03). Disk yavaşladıkça bütün filo bekler; SD kartta daha kötü olması beklenir (ölçülmedi).

**Oku:** crates/edgeslot-fleet/src/store.rs (`Tx::put`, `write_atomic`), devices.rs (nabız: `WRITE_EVERY`), D-180, scripts/history_load.py.

**Yapılacaklar**
- Yalnız `last_seen`/durum tazeleyen dönemsel kayıt, kilit bırakıldıktan sonra yazılsın; sıra korunur (eski yazım yenisinin üstüne binmez), çökmede kayıt yarım kalmaz.
- İptal, sabitleme, yapılandırma revizyonu gibi değişiklikler yanıttan önce diskte olmayı sürdürür.
- Öldürme testi: SIGKILL altında kayıtlar okunur, onaylanmış değişiklik kaybolmaz.
- `--history-by` yolundaki örnekleme (gruplar, cihaz günleri) hâlâ tek kilitte bütün filoyu dolaşıyor: aynı parçalı tarama.

**Bitti sayılır:** Yedekte en uzun nabız üç koşunun hepsinde < 35 ms (x86, 10k + 10k); testler yeşil.
