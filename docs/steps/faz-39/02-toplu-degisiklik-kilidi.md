# 02 — Toplu değişiklik bütün filoyu bekletmesin

**Amaç:** `POST /devices/bulk` her kaydı depo kilidi altında tek tek `fsync`'liyor: 1000 cihazda 0,4–1,1 s (x86, 38/04), bu sürede hiçbir nabız yanıt almaz. 10 000 cihazda ~10 s beklenir (hesap, ölçülmedi).

**Oku:** groups.rs (`device.bulk`), store.rs (`Tx::put`, `put_later`, `let_others_in`), D-203, D-235.

**Yapılacaklar**
- Önce ölçüm: 10 000 cihazda toplu etiket sürerken en uzun nabız.
- Çözüm seçilir: parça parça kilit (yarıda çökerse ne olduğu belirli olmalı) ya da değişikliği tek dosyada bir kez `fsync`'leyip kayıtları sonra yazmak. Yanıt verilen değişiklik çökmede kaybolmaz.
- Çok kaydı tek tutuşta yazan başka yerler (yayın dalgası, `tick`, yapılandırma) aynı gözle taranır.

**Kapsam dışı:** Veritabanına geçmek (D-138).

**Bitti sayılır:** 10 000 cihazlık toplu değişiklikte en uzun nabız < 100 ms (x86, üç koşu); öldürme testi toplu değişikliği de kapsar.
