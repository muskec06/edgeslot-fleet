# 01 — Saatler süren kopukluk ve paket kaybı

**Amaç:** Kopukluk en çok 35 s sınandı (40/00); sahada saatler, günler sürer ve hat paket kaybeder.

**Oku:** scripts/net_faults.py, results/2026-12-23-net-faults.json, edgeslot:crates/edgeslot-tool/src/main.rs (ajan döngüsü).

**Yapılacaklar**
- Hızlandırılmış saatle (libfaketime) 3 günlük kopukluk: ajanın belleği, günlüğü, yeniden deneme aralığı; dönüşte sırada bekleyen yayın, yapılandırma, süresi geçen eylem ve bakım penceresi.
- Paket kaybı ve sırasız paket: çekirdekte `netem` yok; TUN üstünde kaybeden küçük bir geçit ya da QEMU ağıyla.
- Bulunan açıklar düzeltilir (ajan değişikliği önce açık depoya).

**Kapsam dışı:** Gerçek hücresel bağlantı.

**Bitti sayılır:** Kopukluktan sonra elle müdahalesiz dönüş; %5 kayıpta güncelleme tamamlanır; ölçüm results/'da.
