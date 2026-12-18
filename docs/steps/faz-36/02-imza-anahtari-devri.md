# 02 — Sürüm anahtarının devri

**Amaç:** Yayın anahtarı sızar ya da değişirse cihazlar ve sunucular yeni anahtara kesintisiz geçebilmeli.

**Oku:** edgeslot:crates/edgeslotd/src/package.rs (imza, güvenilen anahtarlar), edgeslot:scripts/install.sh (`--key`), docs/SECURITY.md.

**Yapılacaklar**
- Çift imza ya da geçiş dönemi: bir sürüm hem eski hem yeni anahtarla imzalı; cihaz yeni anahtarı güncellemeyle alır, eski anahtar sonra kaldırılır. Gerekirse paket biçiminde çoklu imza (geriye uyumlu okuma testiyle).
- Geri çekme: kaldırılan anahtarla imzalı paket reddedilir (test).
- SECURITY.md'de anahtar saklama ve devir adımları (CI sırrı dahil, D-225).

**Kapsam dışı:** Donanım güvenlik modülü.

**Bitti sayılır:** Devir testi uçtan uca geçer (sahte filo, 3 cihaz); belge yazılı.
