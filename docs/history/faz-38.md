# Faz 38 — eski devir notları

### faz-38/00-armv7-debian-ilk-kullanici — tamam (d4b9f4f)
- Ne var: `vm_first_user.py --arch armv7`: Debian 12 armhf, qemu `virt` (Cortex-A7, `linux-image-armmp`), armv7 sürüm dosyaları, aynı belge blokları (TLS'li filo dahil). İlk koşuda 21/21; belgede ve install.sh'ta değişiklik gerekmedi
- Ölçüm (öykünülmüş, tek VM; kart ölçülmedi): kurulum 21,7 s, örnek 23,9 s, sunucu 26,8 s, cihaz kaydı 40,6 s → results/2026-12-22-vm-first-user-armv7.json
- `binfmt()` iki ARM türünü kaydeder, kök kurulunca kaydı siler; armhf kökünün ilk kurulumu bu kapta ~35 dk (sonra önbellekte)
- Açık deponun test paketi (0597ed9) armv7 olarak qemu-arm altında: 47 test ikilisi, 260 test, 0 hata. Tek parça koşu 590 s'ye sığmadı, kalanı ayrı koşuldu (`live_update` tek başına 237 s)
- Açık/sorun: BeagleBone çekirdeği Cortex-A8; `virt` onu sunmuyor, A7'de sınandı. BeagleBoard.org imajı ve kart denenmedi; kapı üç mimariyi birden koşmalı (38/04)
