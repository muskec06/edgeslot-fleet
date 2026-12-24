# 00 — 0.1.0'dan yeni sürüme geçiş ve geri dönüş

**Amaç:** 0.1.0'dan sonra ajanda ve sunucuda önemli düzeltmeler birikti (saat, disk, günlük). Geçiş yalnız aynı kodun iki derlemesiyle denendi; yayımlanacak gerçek 0.1.0 dosyalarıyla hiç denenmedi.

**Oku:** edgeslot:docs/FLEET.md, scripts/upgrade_check.py, docs/FLEET.md "Changes".

**Yapılacaklar**
- 0.1.0 dosyaları (edgeslot `3f60c68`; sunucu D-244'teki commit) bir kez derlenir ya da eldeki sürüm dosyaları kullanılır.
- Dolu veriyle (cihaz, yayın sürerken, toplu değişiklik, uyarı) sunucu 0.1.0 → yeni → 0.1.0; ajan ve `edgeslotd` aynı yönde; eski ajan + yeni sunucu ve yeni ajan + eski sunucu.
- Kapanışta `batches/` boşalmadıysa eski sunucunun ne yaptığı; gerekiyorsa kurulum betiği engeller.

**Kapsam dışı:** Yayın.

**Bitti sayılır:** Dört birleşimde nabız, yayın ve yapılandırma çalışır; iki yönde 0 kayıp ya da açık bir ret iletisi.
