# Faz 36 — tablo ve eski devir notları

## Faz 36

**Sürüm 0.1.0 ve ilk kullanıcı: iki depoda 0.1.0 sürüm dosyaları (yayın yalnız kullanıcı "Release yap" derse), README'yi izleyen temiz makinede kurulum, yayın imza anahtarının devri. Kart yok (D-049): ölçümler x86 ya da öykünülmüş.**

| Adım | Durum | Commit |
| --- | --- | --- |
| [00-surum-0-1-0](steps/faz-36/00-surum-0-1-0.md) | tamam (yalnız hazırlık, D-227) | (f18a0c0) |
| [01-temiz-makinede-ilk-kurulum](steps/faz-36/01-temiz-makinede-ilk-kurulum.md) | tamam | (4f96507) |
| [02-imza-anahtari-devri](steps/faz-36/02-imza-anahtari-devri.md) | tamam | (debc4b1) |
| [03-faz36-kapisi](steps/faz-36/03-faz36-kapisi.md) | tamam | (bu commit) |

### faz-36/00-surum-0-1-0 — tamam (f18a0c0)
- Ne var: iki depoda sürüm 0.1.0 (açık c41e1cf; CHANGELOG "prepared 2026-12-18, not yet released", README durumu), sabit commit c41e1cf, yayın notu taslağı docs/release-notes-0.1.0.md; etiket ve GitHub Release yok (kullanıcı: yalnız hazırla)
- Sonraki adımın kullanacağı: `bash edgeslot:scripts/release_ci.sh --tag v0.1.0` (sürüm klasörü), `bash scripts/release_fleet_ci.sh --tag v0.1.0`
- Ölçüm (x86): açık 4 mimari ×2 294 s, 0 fark, 4 slot; filo 3 mimari 804 s, 0 fark, 5 slot; dosyalar ve SHA-256'lar results/2026-12-18-release-0.1.0-prepared.json (geçici anahtar: slot özetleri gerçek anahtarla değişir)
- Karar: D-227
- Açık/sorun: sürüm klasöründe install.sh yok (README ayrı indirmeyi söylüyor) → 01'de temiz makinede sınanıp eklenecek
