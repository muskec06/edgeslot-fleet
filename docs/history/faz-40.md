# faz-40

### faz-40/03-faz40-kapisi — tamam (5e82143)
- Kapı: scripts/gate_faz40.py 57/58 → results/2026-12-24-gate-faz40.json (parçalar hâlinde; hangi kontrolün hangi kodla koştuğu dosyada). Kırmızı `version`: `v0.1.0` etiketi yok, Release'i kullanıcı açacak; kontrol gevşetilmedi
- 80 dakikalık uzun koşu 40/02'nin koduyla yeniden: geçti (`results/2026-12-24-long-run.json`)
- Kapıda bulunan (düzeltildi): sunucu çöktükten sonra kapalıyken `admin user/token` ile yapılan değişikliği sonraki açılışta günlükteki eski kayıt ezebiliyordu; komut artık önce günlüğü boşaltır. Sunucu günlüğü açılışın ilk anından kullanır
- Rapor: docs/reports/2026-12-24-faz-40-faz-sonu.md
- Açık/sorun: yavaş diskte yayın ölçümü yüklü makinede sınırın dibinde (49/50 ms)

### faz-40/02-tek-kayit-kilidi — tamam (edb6824)
- Ne var: hiçbir `fsync` depo kilidi altında değil; onay yine elektrik kesintisine dayanır. Günlük (`journal.rs`) her kayıt türünü, silmeyi ve yayın farkını taşır; açılışta sırayla yeniden yapılır
- `scripts/slow_fsync.py` (her `fsync` 200 ms, 10 000 cihaz, x86): en uzun nabız 604/419/26 941/3 659 ms → 20/17/21/39 ms (tekil/kayıt/çevrimdışı/yayın), SIGKILL sonrası 0 kayıp; `results/2026-12-24-slow-fsync.json`. `check.sh`'te küçük hâli `slow-fsync`
- Elektrik kesintisi yeniden: 24 kesinti, 719 değişiklik, 0 kayıp (`results/2026-12-24-power-cut.json`, öykünülmüş). Dolu disk 21/21, bozuk disk 70/70; 10 000 cihazda en uzun nabız 64 ms (sınır 100)
- Yan bulgular: olay günlüğü dönerken eski parçanın `fsync`'i kaçabilirdi; kesintide toplu değişiklik birkaç cihazda kalabilirdi (nabız kuyruğundaki kayıt günlükten önce yazılabiliyordu); ikisi de kapatıldı
- Açık/sorun: çok yavaş diskte 30 s'de yazılamayan kayıtlar kapanışta `batches/`'te kalır, sunucu bunu yazar; o hâlde eski sürüme dönülmemeli (docs/FLEET.md). Tek cihaz bir değişikliği yine ~0,6 s bekler (üç `fsync`)

### faz-40/01-cihaz-uyarilari — tamam (1bfa73f)
- Ne var: panelde ve API'de iki yeni uyarı kuralı (cihaz diski, cihaz belleği), yüzde eşikli; sunucunun kendi disk uyarısı inode'u ve salt okunur diski de görür; metrikler `disk_files_free`, `disk_read_only`
- `scripts/bad_disk.py` (24 sn, dört parça yan yana): inode'u biten ve ext4 hatasıyla salt okunura dönen disk, sunucuda ve cihazda; `results/2026-12-24-bad-disk.json` 70/70. `check.sh`'te `bad-disk` aşaması
- Bulunup düzeltilen (açık depo): salt okunur diskte ajan hiç başlamıyordu; plugin günlük dosyası açılamayınca başlamıyordu; sürüm ve yapılandırma kalıcı hata sayılıyordu
- Sunucuda açık çıkmadı: nabızlar sürdü, onaylanan her şey yerinde. Salt okunur diskte yeniden başlatılan sunucu nedenini yazıp kapanır (fsck gerekir)
- Açık/sorun: 0.1.0 ajanı inode ve salt okunur bilgisini göndermez (boş yer ve belleği gönderir); xfs/btrfs hata durumu denenmedi

### faz-40/00-ag-ve-saat — tamam (6a4b2cf)
- Ne var: `scripts/net_faults.py` (4 dk): gerçek ajan ve sunucu arasında yavaş/düşen bağlantı, 1 MB'ta kesilen indirme, sessiz ağ, ret, ölen sunucu; 1970 ve ±400 gün saat, sunucunun saati ±1 yıl; 1000/5000 cihazın birden dönüşü. `results/2026-12-23-net-faults.json`: 35/35
- Bulunan açık (D-245, açık depo d973c5e): saati 5 dakikadan çok sapan cihaz sonsuza dek 401 alıyordu, saha verisi de kaydolmuyordu; artık sunucunun imzalı saatiyle sürer
- Ağda açık çıkmadı: 6 MB'lık paket kesile kesile 6,0 MB indi; sessiz ağdan sonra dönüş 28 s (30 s okuma sınırı), 5000 cihaz dönerken en uzun yanıt 134 ms
- `check.sh`'te `wrong-clock` aşaması (libfaketime ve root ister, yoksa atlar; CI'da atlanır)
- Açık/sorun: https'te sertifika tarihi hâlâ doğruya yakın saat ister; paket kaybı (netem) bu çekirdekte yok, denenmedi; kopukluk en çok 35 s sınandı, saatlercesi değil. 0.1.0'daki ajan düzeltmeyi içermez, sonraki sürümle gelir
- 0.1.0: dosyalar ve imzalı sunucu paketi kullanıcıda; GitHub Release'i kullanıcı açacak (D-244)

## Faz 40

**Bağlantı ve saat bozulur, cihazın diski ve belleği azalır, sunucunun diski takılır. Her biri gerçek ikililerle sınanır, bulunan açık düzeltilir; kapıda yayın sorusu yeniden. Kart yok (D-049): ölçümler x86 ya da öykünülmüş.**

| Adım | Durum | Commit |
| --- | --- | --- |
| [00-ag-ve-saat](../steps/faz-40/00-ag-ve-saat.md) | tamam | (6a4b2cf) |
| [01-cihaz-uyarilari](../steps/faz-40/01-cihaz-uyarilari.md) | tamam | (1bfa73f) |
| [02-tek-kayit-kilidi](../steps/faz-40/02-tek-kayit-kilidi.md) | tamam | (edb6824) |
| [03-faz40-kapisi](../steps/faz-40/03-faz40-kapisi.md) | tamam | (5e82143) |
