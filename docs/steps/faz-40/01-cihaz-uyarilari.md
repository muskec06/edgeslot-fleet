# 01 — Cihazın kaynak uyarıları

**Amaç:** Cihazın boş diski nabızda ve sayfasında görünür (39/01) ama kimseyi uyarmaz. İnode bitmesi ve hata sonrası salt okunura dönen disk hiç sınanmadı.

**Oku:** crates/edgeslot-fleet/src/alerts.rs, scripts/disk_full.py, results/2026-12-23-disk-full.json.

**Yapılacaklar**
- Uyarı kuralı: cihazda az boş disk ve az boş bellek (eşik, süre, etiket seçicisi); panelde kural formu, webhook.
- `disk_full.py`'ye inode'u biten ve salt okunur bağlanan disk eklenir, iki tarafta da; bulunan açıklar düzeltilir.

**Kapsam dışı:** SMART ve SD kart ömrü.

**Bitti sayılır:** Uyarı gerçek ikililerle açılıp kapanır; iki yeni disk durumu geçer.
