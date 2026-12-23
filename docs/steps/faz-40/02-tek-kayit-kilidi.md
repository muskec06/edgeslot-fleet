# 02 — Tek kayıt değişikliği ve yayın kaydı kilit dışında

**Amaç:** Toplu değişiklik kilit dışında `fsync`'lenir (D-240), tek kayıt ve yayın kaydı hâlâ kilit altında. Disk takılınca (~200 ms görüldü) bütün nabızlar bekler; 10 000 hedefli yayın her saniye kilidi ~30 ms tutar.

**Oku:** crates/edgeslot-fleet/src/store.rs (`Tx::put`, `Settle`), crates/edgeslot-fleet/src/rollouts.rs (`rollouts_tick`), scripts/many_records.py, scripts/power_cut.py.

**Yapılacaklar**
- Kaydın `fsync`'i kilitten sonra, yanıttan önce; aynı kayda art arda yazılarda sıra korunur. Yayın kaydı yalnız değişen hedefleri yazar ya da seyrek yazılır.
- Yavaş diskle ölçüm (gecikme eklenmiş aygıt); elektrik kesintisi sınaması yeniden.

**Kapsam dışı:** Veritabanına geçiş.

**Bitti sayılır:** 200 ms'lik `fsync` sırasında en uzun nabız < 50 ms; 0 kayıp.
