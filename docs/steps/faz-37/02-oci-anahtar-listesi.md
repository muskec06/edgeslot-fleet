# 02 — Kayıt depolarında anahtar listesi

**Amaç:** Anahtar devri (faz-36/02) klasör/HTTP depolarında çalışıyor; OCI kayıt depolarında (`oci://`) liste yok.

**Oku:** edgeslot:crates/edgeslot-tool/src/keys.rs, src/oci.rs (indeks yapıtı), docs/REPO.md (Key list, OCI registries).

**Yapılacaklar**
- Anahtar listesi bir yapıt olarak (`<ns>/edgeslot-keys:latest`), indeksle aynı imza düzeni; `repo keys oci://...`.
- Ajan kayıt deposunda da listeyi okur; registry:2 ile uçtan uca devir (key_handover_check.py `--oci`).
- Geriye uyum: listesiz kayıt deposu bir şey değiştirmez.

**Kapsam dışı:** Kayıt deposunun kendi imza sistemleri (cosign, notation).

**Bitti sayılır:** `--oci` devir testi geçer; belge güncel.
