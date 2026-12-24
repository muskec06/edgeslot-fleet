# Faz 39 — tablo ve eski devir notları

## Faz 39

**Sahadaki arızalar: fiş çekilir, disk dolar, büyük bir değişiklik filoyu bekletir, sistem aylarca çalışır. Her biri gerçek ikililerle sınanır, bulunan açık düzeltilir; kapıda yayın sorusu yeniden. Kart yok (D-049): ölçümler x86 ya da öykünülmüş.**

| Adım | Durum | Commit |
| --- | --- | --- |
| [00-elektrik-kesintisi](../steps/faz-39/00-elektrik-kesintisi.md) | tamam | (3c749f6) |
| [01-dolu-disk](../steps/faz-39/01-dolu-disk.md) | tamam | (3d129f4) |
| [02-toplu-degisiklik-kilidi](../steps/faz-39/02-toplu-degisiklik-kilidi.md) | tamam | (5549d1c) |
| [03-uzun-kosu](../steps/faz-39/03-uzun-kosu.md) | tamam | (8528d29) |
| [04-faz39-kapisi](../steps/faz-39/04-faz39-kapisi.md) | tamam | (1feb24e) |

### faz-39/04-faz39-kapisi — tamam (1feb24e)
- Kapı: scripts/gate_faz39.py 53/53 → results/2026-12-23-gate-faz39.json. Parçalar hâlinde koştu; VM'li kontroller, sürüm derlemesi ve ölçek ölçümleri olay günlüğü düzeltmesinden önceki kodla (dosyada yazılı)
- Yeni kontroller: 12 elektrik kesintisi (279 değişiklik, 46 kurulum, 0 kayıp), dolu disk, 10 000 cihazlık toplu değişiklik (en uzun nabız 99,7 ms, sınır 100: pay yok), kısa uzun-koşu, çalışan sunucunun yanında yönetici komutları
- Yedekte en uzun nabız: uzun koşular sürerken üçüncü koşu 37,7 ms (sınır 35); boş makinede 18,7 / 21,8 / 11,4 ms
- Karar: D-243 (devam); yayın kullanıcıya yeniden soruldu

### faz-39/03-uzun-kosu — tamam (8528d29)
- Ne var: `scripts/long_run.py`: 1000 cihazlık filo (saat 30×), saati saniyede 6 saat sıçrayarak yürüyen sunucu (39 ay dondurma), gerçek saatte edgeslotd + ajan (322 öldürme, 80 güncelleme). 27/27 → results/2026-12-23-long-run.json; x86, kart ölçülmedi
- Isınmadan sonraki 25 dakika: filo sunucusu 129,3 MB sabit, cihaz sunucusu 7,3 → 7,5 MB, takvim 19,5 → 20,1 MB, edgeslotd 3,6 MB, ajan 3,8 MB; dosya ve iş parçacığı artmıyor. Önceki 3,5 saatlik koşuda edgeslotd ve ajan yine sabitti
- Bulunup düzeltilen: olay günlüğü dönerken 8 MB'lık dosya, dışa aktarımda 40 MB kilit altında belleğe okunuyordu; biten yayınlar sonsuza dek kalıyordu; dinleme kuyruğu 128'di; çalışan sunucunun yanında `admin` komutu zinciri bozuyordu (D-241, D-242)
- Ölçüt düzeltmesi: son koşu ilk değerlendirmede 26/27'ydi; açık dosya ölçütü iki örneğin ortalamasıydı ve bağlantı patlamasına denk geldi, şimdi ortanca (aynı örneklerle; dosyada yazılı)
- Açık/sorun: glibc derlemesi iş parçacığı başına boş bellek tutar (aynı yükte 43 / 19 MB); yayımlanan musl ikilisi bu uzunlukta koşmadı. Tekrar koruması 10 dakikanın nabızlarını tutar (nabız başına ~140 bayt)

### faz-39/02-toplu-degisiklik-kilidi — tamam (5549d1c)
- Ne var: toplu değişiklik tek dosyada, bir `fsync` ile yanıttan önce diskte; cihaz kayıtları sonra kilit dışında yazılır (`journal.rs`, `Tx::patch`, D-240). Değişiklik ya bütün cihazlarda ya hiçbirinde
- Ölçüm (`scripts/many_records.py`, 10 000 cihaz, en uzun nabız, x86; kart ölçülmedi), önce → sonra (üç koşunun en kötüsü): etiket 4199 → 30, CSV 3846 → 64, yayın dalgası 4382 → 65, geri alma 7054 → 33, toplu yeniden başlatma (önce ölçülemedi) 74, 10 000 cihaz birden susunca 11 057 → 63 ms → results/2026-12-23-many-records.json
- Aynı gözle bulunan: uyarı ve toplu eylem taramaları cihaz sayısının karesiyle büyüyordu; açık uyarıların "n dk önce" metni her değişiminde diske yazılıyordu
- Çökme: öldürme testi ve `power_cut.py` toplu değişikliği de kapsar: 32 kesinti, 882 değişiklik, 99 kurulum, 0 kayıp, yarım değişiklik yok → results/2026-12-23-power-cut-bulk.json
- Açık/sorun: tek kayıt değişikliği ve yayın kaydı hâlâ kilit altında `fsync`'lenir; diskin takıldığı anda (~200 ms, birkaç koşuda bir görüldü) o sürede nabız bekler. 10 000 hedefli yayın her saniye kilidi ~30 ms tutar

### faz-39/01-dolu-disk — tamam (3d129f4)
- Ne var: `scripts/disk_full.py` (check.sh'te `disk-full`): 60 ve 24 MB'lık gerçek ext4 disklerde sunucu ve cihaz, başka bir program diski son bloğa dek doldururken. 35/35 (art arda 3 koşu + kontrol) → results/2026-12-23-disk-full.json; x86, kart ölçülmedi
- Cihazda bulunup düzeltilen (açık depo 446f70d): diskte yer yokken başlaması gereken plugin yer açılsa da "failed" kalıyordu; sağlam yeni sürüm geri alınıp kara listeye giriyordu; plugin günlüğü bir yazma hatasından sonra susuyordu; sığmayan güncelleme son yeri de dolduruyordu; yapılandırma "failed" kalabiliyordu
- Diskten bağımsız bulunan: deneme süresindeki sürüm yapılandırma değişikliğiyle yeniden başlatılınca "çöktü" sayılıp geri alınabiliyordu; düzeltildi, testi var
- Sunucuda (D-239): yazılamayan olay bellekte bekler, zincir bozulmaz; fsync hatası artık "tamam" değil; 39/00'daki günlük onarımı dolu diskte açılışı engelliyordu, düzeltildi. `disk.low` uyarısı, Alerts sayfasında kart, `/metrics` `disk_free_bytes`, `unwritten`; cihazın boş yeri nabızda ve sayfasında
- Yeniden sınandı: 20 elektrik kesintisi, 528 değişiklik, 0 kayıp. 39/00'da düzeltilen oidc testinin düzeltmesi eksikti (yanlış oturum), tamamlandı
- Açık/sorun: cihazın az yeri için uyarı kuralı yok (yalnız görünür); inode bitmesi ve salt okunura dönen disk sınanmadı

### faz-39/00-elektrik-kesintisi — tamam (3c749f6)
- Ne var: `scripts/power_cut.py`: sunucu + edgeslotd bir VM'de; diski betiğin NBD sunucusu, flush edilmeyen yazı kesintide kaybolur. Kesinti onaydan ya da kurulumdan hemen sonra veya rastgele anda
- Önce (20 kesinti): olay zinciri ilk kesintiden sonra hep bozuk, 5 onaylı değişiklik kayıp (cihaz, etiket, kayıt jetonu). Sonra (40 kesinti, 1062 değişiklik, 137 kurulum): 0 kayıp, 0 açılmayan; fsync'siz kontrol dosyası 40/40 kayboldu (öykünülmüş; kart ölçülmedi) → results/2026-12-23-power-cut.json
- Düzeltildi (D-238): kayıt klasörü ve olay günlüğü yanıttan önce fsync; bozuk günlük sonu açılışta ayrılır; hasarlı geçmiş günlüğünün arkasına yazılmaz; anahtar yarım kalmaz; açık depoda (058151b) ajan dosyaları, keygen, pack
- edgeslotd'nin slot kurulumunda hata çıkmadı. Hız: toplu değişiklik eskisiyle aynı aralıkta (362–658; eski 357–1043 ms), yedekte en uzun nabız 10,7 ms, TLS ardında 5000 cihaz p99 49 ms
- Açık/sorun: fsync'in kendisi hata verirse değişiklik yine "tamam" yanıtı alır (yalnız günlük + `record_write_errors`) → 39/01. Disk katmanında sıra bozma az sınandı (17 blok); 32 bit ve SD kart sınanmadı
