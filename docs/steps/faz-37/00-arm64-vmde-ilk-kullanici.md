# 00 — ARM64 VM'de ilk kullanıcı yolu

**Amaç:** README'nin hedefi Raspberry Pi sınıfı kartlar; ilk kullanıcı yolu (faz-36/01) bir de arm64 Debian'da sınansın.

**Oku:** scripts/vm_first_user.py, edgeslot:scripts/vm_fleet.sh (aarch64 tam sistem VM), edgeslot:scripts/vm_init.py.

**Yapılacaklar**
- vm_first_user.py `--arch aarch64`: qemu-system-aarch64 (TCG) Debian 12 arm64, aynı işaretli bloklar; sürüm klasörü aarch64 hedefleriyle.
- Öykünülmüş süreler; x86 VM ile yan yana results/'a.
- Bulunan belge ya da kurulum açıkları düzeltilir.

**Kapsam dışı:** Gerçek kart (D-049); Raspberry Pi OS imajı (lisans/indirme kullanıcıda).

**Bitti sayılır:** arm64 VM'de bloklar geçer; sonuç results/'da.
