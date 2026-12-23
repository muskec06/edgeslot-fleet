# Faz 37 — tablo ve eski devir notları

## Faz 37

**ARM'da ilk kullanıcı, TLS önünde sunucu, kayıt deposunda anahtar listesi: README yolu arm64 Debian VM'de, sunucu önünde TLS vekiliyle https kurulum ve kayıt (belgeden), OCI depolarında anahtar devri; kapıda yayın sorusu yeniden. Kart yok (D-049): ölçümler x86 ya da öykünülmüş.**

| Adım | Durum | Commit |
| --- | --- | --- |
| [00-arm64-vmde-ilk-kullanici](steps/faz-37/00-arm64-vmde-ilk-kullanici.md) | tamam | (cb57f8c) |
| [01-tls-onunde-sunucu](steps/faz-37/01-tls-onunde-sunucu.md) | tamam | (9bb48cd) |
| [02-oci-anahtar-listesi](steps/faz-37/02-oci-anahtar-listesi.md) | tamam | (38b7d32) |
| [03-faz37-kapisi](steps/faz-37/03-faz37-kapisi.md) | tamam | (48cf24a) |

### faz-37/02-oci-anahtar-listesi — tamam (38b7d32)
- Ne var (açık 0597ed9): `edgeslot repo keys oci://...`; ajan listeyi kayıt deposundan da okur. Yer `<ns>/edgeslot-index:keys` (adımdaki ayrı `edgeslot-keys` deposu değil, D-232); metin + imza tek manifest yazımıyla değişir
- Sınandı (x86, gerçek ikililer, `registry:2`): `key_handover_check.py --oci` 8/8, HTTP yolu 8/8; crate testi `a_registry_namespace_carries_the_key_list` (eski liste, yerine konan indeks, kaldırılan liste reddedilir; listesiz depo bir şey değiştirmez) → edgeslot:results/2026-12-22-key-handover-oci.json
- `--oci` koşusu check.sh'ta değil (docker ister); crate testi check.sh'ta
- Açık/sorun: eski ajanlar kayıt deposundaki listeyi sessizce yok sayar, devirden önce güncellenmeli (edgeslot:docs/REPO.md); GHCR/Docker Hub/Harbor'da denenmedi; check'in armv7 test aşaması bu kapta atlandı (qemu-arm kaydı yok)

### faz-37/01-tls-onunde-sunucu — tamam (9bb48cd)
- Ne var: docs/FLEET.md "TLS in front of the server": özel CA, 90 günlük sertifika, nginx vekili, cihazda CA, yenileme; dört yeni `vm-check` bloğu (fleet-ca, fleet-cert, fleet-tls, fleet-device-ca). vm_first_user.py filo bölümünü artık `https://fleet.example` ile koşar
- Sınandı (Debian 12 VM, x86_64 + arm64, 21/21): bilinmeyen CA reddedilir, http → https, çerez `Secure`, 8640 dışarı kapalı, ajan düz http uyarısı vermez; süresi dolan sertifikada edgeslotd ve ajan çalışır, yenilemeden sonra cihaz kendiliğinden döner (`--every 30` ile 7–10 s; varsayılan 300 s'de en çok bir tur)
- Belgeye giren sınır: Debian nginx'i çekirdek başına 768 bağlantı, bekleyen cihaz 2 bağlantı tutar (hesapla ~380 cihaz); blok 10000'e çıkarır. nginx arkasında çok cihazla yük ölçülmedi
- Ölçüm (öykünülmüş; kart ölçülmedi): nginx bloğu 5,4 / 5,7 s, cihaz kaydı 21,2 / 28,4 s → results/2026-12-22-vm-first-user-tls{,-aarch64}.json
- Açık/sorun: Caddy ve certbot yolu sınanmadı (internet gerekir; belge certbot için söylüyor)

### faz-37/00-arm64-vmde-ilk-kullanici — tamam (cb57f8c)
- Ne var: `python3 scripts/vm_first_user.py --arch aarch64`: qemu `virt` üzerinde Debian 12 arm64, aynı `vm-check` blokları, aarch64 sürüm dosyaları. Kök kurulumu statik qemu-user ile (`apt-get download`, sisteme kurulmaz); ilk sefer ~35 dk, sonra önbellekten
- Ölçüm (öykünülmüş; kart ölçülmedi): 13/13; kurulum 21,1 s, örnek 16,0 s, sunucu 26,0 s, cihaz kaydı 28,8 s (x86 VM: 15,0 / 22,1 / 21,8 / 17,0) → results/2026-12-22-vm-first-user{,-aarch64}.json
- Belgede ya da kurulumda düzeltilecek açık çıkmadı
- Açık/sorun: 32 bit armv7 Debian'da (BeagleBone) bu yol sınanmadı; orada install.sh yalnız busybox VM'inde (edgeslot:scripts/vm_run.sh) koştu
