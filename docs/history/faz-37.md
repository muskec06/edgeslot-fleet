# Faz 37 — tablo ve eski devir notları

## Faz 37

**ARM'da ilk kullanıcı, TLS önünde sunucu, kayıt deposunda anahtar listesi: README yolu arm64 Debian VM'de, sunucu önünde TLS vekiliyle https kurulum ve kayıt (belgeden), OCI depolarında anahtar devri; kapıda yayın sorusu yeniden. Kart yok (D-049): ölçümler x86 ya da öykünülmüş.**

| Adım | Durum | Commit |
| --- | --- | --- |
| [00-arm64-vmde-ilk-kullanici](steps/faz-37/00-arm64-vmde-ilk-kullanici.md) | tamam | (cb57f8c) |
| [01-tls-onunde-sunucu](steps/faz-37/01-tls-onunde-sunucu.md) | tamam | (9bb48cd) |
| [02-oci-anahtar-listesi](steps/faz-37/02-oci-anahtar-listesi.md) | tamam | (38b7d32) |
| [03-faz37-kapisi](steps/faz-37/03-faz37-kapisi.md) | tamam | (bu commit) |

### faz-37/00-arm64-vmde-ilk-kullanici — tamam (cb57f8c)
- Ne var: `python3 scripts/vm_first_user.py --arch aarch64`: qemu `virt` üzerinde Debian 12 arm64, aynı `vm-check` blokları, aarch64 sürüm dosyaları. Kök kurulumu statik qemu-user ile (`apt-get download`, sisteme kurulmaz); ilk sefer ~35 dk, sonra önbellekten
- Ölçüm (öykünülmüş; kart ölçülmedi): 13/13; kurulum 21,1 s, örnek 16,0 s, sunucu 26,0 s, cihaz kaydı 28,8 s (x86 VM: 15,0 / 22,1 / 21,8 / 17,0) → results/2026-12-22-vm-first-user{,-aarch64}.json
- Belgede ya da kurulumda düzeltilecek açık çıkmadı
- Açık/sorun: 32 bit armv7 Debian'da (BeagleBone) bu yol sınanmadı; orada install.sh yalnız busybox VM'inde (edgeslot:scripts/vm_run.sh) koştu
