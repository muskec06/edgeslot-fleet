# 03 — Sürüm derlemesinin CI'da tekrarı

**Amaç:** Yayın kararı verildiğinde (D-215) dist/ elde değil CI'da, tekrarlanabilir biçimde üretilmeli; bugün yalnız yerel `release.sh --repro` var.

**Oku:** .github/workflows/check.yml (iki depo), edgeslot:scripts/release.sh, scripts/release_fleet.sh (D-223: açık sürüm önce, filo sürümü onu `--runtime-dist` ile içerir).

**Yapılacaklar**
- `.github/workflows/release.yml`: elle tetiklenir (workflow_dispatch) ve `v*` etiketinde; release.sh 4 mimari + `--repro`, geçici anahtarla imza denemesi, dist/ yapıt olarak yüklenir. Gerçek imza anahtarı yalnız depo sırrı olarak (kullanıcı ekler; yoksa iş açıkça "anahtarsız" der).
- GitHub Release taslak olarak bile oluşturulmaz (yayın kullanıcı kararı).
- Belge: README "Releases" ve CHANGELOG yayın adımları.

**Kapsam dışı:** Yayının kendisi, crates.io.

**Bitti sayılır:** İş akışı sözdizimi denetlenir; yerelde aynı adımlar betikle koşar.
