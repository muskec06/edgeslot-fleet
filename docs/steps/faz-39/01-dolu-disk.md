# 01 — Dolu disk

**Amaç:** Küçük kartta ve küçük sunucuda disk dolar (günlük, başka program). Ne olduğu sınanmadı.

**Oku:** store.rs (`Tx::put` hata yolu, `record_write_errors`), history.rs, edgeslot: slot kurulumu ve plugin günlükleri.

**Yapılacaklar**
- Küçük bir dosya sisteminde sunucu: disk doluyken nabızlar yanıt alır, yazılamayan değişiklik "tamam" denmeden reddedilir, var olan kayıt bozulmaz; yer açılınca elle bir şey yapmadan sürer.
- `Store::update`'in sonundaki fsync (39/00) hata verirse yanıt bugün yine "tamam"; o da reddedilmeli ya da açıkça bildirilmeli.
- Aynısı edgeslotd ve ajan için: çalışan pluginler durmaz, yarım güncelleme etkinleşmez, yer açılınca güncelleme tamamlanır.
- Sunucuda boş yer metriği ve yerleşik uyarı; cihazın boş yeri nabızda varsa panelde görünür.

**Kapsam dışı:** Disk kotası yönetimi.

**Bitti sayılır:** İki tarafta test yeşil; belge doluluk halinde ne olacağını söyler.
