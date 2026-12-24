# faz-40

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
| [03-faz40-kapisi](../steps/faz-40/03-faz40-kapisi.md) | tamam | (bu commit) |
