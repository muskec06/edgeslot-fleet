# 01 — Sertifika süresi uyarısı

**Amaç:** Süresi dolan sertifika bütün cihazları aynı anda koparır (37/01'de VM'de görüldü) ve kendi CA'sı olanı kimse uyarmaz.

**Oku:** docs/FLEET.md (TLS in front of the server, uyarılar), crates/edgeslot-fleet/src/alerts.rs (yerleşik uyarı `audit.anchor_failed`, D-191), D-071 ve D-138 (curl, yeni bağımlılık yok).

**Yapılacaklar**
- `--public-url https://` ise sunucu, dışarıdan görünen sertifikanın bitiş tarihini günde bir okur (curl ya da openssl; yeni bağımlılık yok, okuyamazsa sessiz kalmaz).
- Bitişe 21 gün kala yerleşik uyarı, son 7 günde ağırlaşır; yenilenince kapanır. Panelde tarih, metrikte saniye.
- vm_first_user.py: süresi dolan sertifika adımında uyarı açılır, yenilemede kapanır.

**Kapsam dışı:** Sertifikayı sunucunun yenilemesi (ACME).

**Bitti sayılır:** Birim testleri ve VM adımı geçer; belge güncel.
