# 00 — 32 bit Debian'da ilk kullanıcı yolu

**Amaç:** Hedef kartlardan BeagleBone armv7; ilk kullanıcı yolu yalnız x86_64 ve arm64 Debian'da sınandı, armv7'de install.sh yalnız busybox VM'inde koştu.

**Oku:** scripts/vm_first_user.py (ARCHS, binfmt_arm64, rootfs), edgeslot:scripts/emu_gate.sh (qemu-arm kaydı).

**Yapılacaklar**
- `--arch armv7`: Debian 12 armhf, qemu-system-arm `virt` (`linux-image-armmp`), aynı işaretli bloklar, armv7 sürüm dosyaları.
- Statik qemu-user kaydı iki ARM türü için; aynı kapta açık deponun `test-armv7-qemu` aşaması da koşar (37/02'de atlandı).
- Bulunan belge ya da kurulum açıkları düzeltilir.

**Kapsam dışı:** Gerçek kart (D-049); BeagleBoard.org imajı.

**Bitti sayılır:** armv7 VM'de 21/21 (öykünülmüş); sonuç results/'da.
