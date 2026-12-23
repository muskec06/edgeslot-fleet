# 00 — Elektrik kesintisi

**Amaç:** Sahadaki kart ve küçük sunucu fişten çekilir. Şimdiye dek sınanan SIGKILL'di (38/03): süreç ölür, çekirdeğin tamponu diske iner. Kesintide inmez; `fsync` sırasının ve klasör `fsync`'inin doğruluğu yalnız burada görünür.

**Oku:** store.rs (`write_atomic`, `put_later`, olay günlüğü), history.rs (anlık görüntü + günlük), edgeslot:crates/edgeslotd (slot etkinleştirme, `write_atomic`), scripts/vm_first_user.py (qemu, kök dosya sistemi).

**Yapılacaklar**
- Debian VM'inde sunucu ve edgeslotd yazarken qemu ansızın öldürülür; konuğun diske inmemiş yazmaları kaybolur (önbellek ayarı kanıtlanır: fsync'siz bir dosya gerçekten kaybolmalı). En az 20 kesinti, her birinden sonra açılış.
- Her açılışta: kayıtlar okunur, yanıtlanmış değişiklik (pin, iptal, etiket) durur, olay zinciri doğrulanır, geçmiş açılır; cihazda etkin slot çalışır, yarım güncelleme geri alınır.
- Bulunan açıklar düzeltilir (ör. `rename` sonrası klasör `fsync`'i).

**Kapsam dışı:** SD kartın kendi hataları (kart yok, D-049).

**Bitti sayılır:** 20 kesintide onaylanmış kayıp 0, açılmayan sunucu ya da cihaz 0; sonuç results/'da.
