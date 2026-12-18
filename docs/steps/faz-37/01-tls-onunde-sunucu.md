# 01 — TLS önünde sunucu, belgeden

**Amaç:** FLEET.md sunucunun önüne TLS vekili koymayı söylüyor ama yolu sınanmadı; cihazlar https ile kurulup kaydolabilmeli.

**Oku:** docs/FLEET.md (Installing the server, Device identity), scripts/vm_first_user.py, edgeslot:scripts/install.sh (`--fleet`, curl).

**Yapılacaklar**
- FLEET.md'de işaretli blok: Debian paketiyle (nginx ya da caddy) TLS vekili, `--public-url https://...`; özel CA ile sınama (VM içinde, internet yok).
- vm_first_user.py bu bloğu da koşar; cihaz `https://` ile kurulur ve kaydolur, ajan düz http uyarısı vermez.
- Kısa sertifika süresi ve yenileme notu (belge).

**Kapsam dışı:** Let's Encrypt (internet ve alan adı gerekir).

**Bitti sayılır:** https yolu VM'de geçer; belge işaretli blokla aynı.
