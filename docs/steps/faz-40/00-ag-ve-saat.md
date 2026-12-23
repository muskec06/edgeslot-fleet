# 00 — Ağ ve saat arızaları

**Amaç:** Sahada bağlantı saatlerce kopar, paketler kaybolur, pilsiz kart 1970'te ya da eski bir saatte açılır. Bugüne dek yalnız temiz yerel bağlantı ve doğru saat sınandı.

**Oku:** edgeslot:crates/edgeslot-tool/src/fleet.rs, edgeslot:crates/edgeslot-tool/src/main.rs (ajan döngüsü), crates/edgeslot-fleet/src/devices.rs (`device_auth`, `CLOCK_WINDOW`).

**Yapılacaklar**
- Kayıplı ve yavaş ağ (`tc netem` ya da araya giren vekil), saatlerce kopuk sunucu, yarıda kesilen indirme; ardından bütün filonun birden dönüşü (1000 ve 5000 cihaz).
- Saati ileri, geri ve 1970'te olan cihaz: kaydolur mu, nabız atar mı, imza ve anahtar listesi denetimi ne yapar; sunucunun saati de kayarsa ne olur.
- Bulunan açıklar düzeltilir (ajan değişikliği önce açık depoya).

**Kapsam dışı:** Gerçek hücresel bağlantı, RTC donanımı (kart yok, D-049).

**Bitti sayılır:** Her arızadan sonra cihaz elle müdahalesiz döner, güncelleme tamamlanır; ölçüm results/'da.
