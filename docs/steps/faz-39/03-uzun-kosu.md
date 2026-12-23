# 03 — Uzun koşu

**Amaç:** En uzun ölçüm birkaç dakika. Bellek sızıntısı, dosya tanıtıcısı birikmesi ve ayda bir çalışan işler ancak uzun koşuda çıkar.

**Oku:** scripts/fleet_scale.py, scripts/history_load.py, edgeslot:scripts/board_run.sh (`soak`).

**Yapılacaklar**
- Arka planda en az 3 saat: 1000 cihaz sık nabızla, bekleme bağlantıları, yedek, yapılandırma ve yayınlar; edgeslotd'de pluginler düzenli çöker ve güncellenir.
- Bellek, açık dosya, iş parçacığı ve disk her dakika yazılır; ilk saatten sonraki eğim hesaplanır.
- Saat ileri alınarak ay dönümü (dondurulmuş rapor) ve olay günlüğü dönüşü koşuya girer.

**Kapsam dışı:** Kart ölçümü (`soak` kullanıcıda).

**Bitti sayılır:** Isınmadan sonra bellek ve dosya artışı yok ya da nedeni düzeltilmiş; ölçüm results/'da.
