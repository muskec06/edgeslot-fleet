<!-- Taslak (faz-36/00): açık deponun GitHub Release sayfası için. Yayın yalnız
kullanıcı "Release yap" derse (D-215, D-226); o adımda edgeslot:CHANGELOG.md
başlığı yayın tarihine çekilir ve aşağıdaki <...> yerleri doldurulur. -->

# Edgeslot 0.1.0

The first release of Edgeslot, a light plugin runtime for Raspberry Pi /
BeagleBone class Linux boards and industrial gateways: each plugin is its own
native process, reaches serial, I2C and GPIO only as far as its manifest
declares, and plugins exchange data over shared memory without copies.

**Tested on** x86_64 and i686 machines and in emulated ARM (aarch64, armv7)
virtual machines. It has not run on a real board yet: memory, latency and
start time on a board are not measured.

## What is in it

- `edgeslotd`: one static binary for aarch64, armv7, x86_64 and i686;
  permissions by manifest as file descriptors; namespaces, seccomp, cgroup v2
  limits and Landlock where the kernel has them; zero-copy publish/subscribe;
  signed `.slot` packages with health checks, rollback and self-update.
- `edgeslot`: signed package repositories (folders, HTTP, OCI registries),
  channels, delta updates, the update agent, Docker image and compose import.
- `install.sh`: one command per device (systemd, OpenRC, busybox), and
  `install.sh --fleet` to join a fleet server.
- C and Python SDKs; Modbus reader, MQTT bridge and a Modbus simulator.

The full list is in [CHANGELOG.md](CHANGELOG.md).

## Install

On a fresh Debian or Raspberry Pi OS machine (the same lines as the README's
Install section):

```sh
RELEASE=https://github.com/muskec06/edgeslot/releases/download/v0.1.0
curl -fsSLO "$RELEASE/install.sh"
curl -fsSLO "$RELEASE/edgeslot-release.pub"
sudo sh install.sh --from "$RELEASE" --key edgeslot-release.pub --with-examples
```

<!-- faz-36/01: bu satırlar README'deki "vm-check install" bloğu; temiz
Debian 12 VM'de çalıştırıldı (vm_first_user.py). install.sh artık sürüm
klasöründe (release.sh). -->

## Verify

- `sha256sum -c SHA256SUMS` in the release folder.
- Every `.slot` is signed; `edgeslotd unpack <file.slot> <dir> --trust <dir with edgeslot-release.pub>`
  refuses a package that key did not sign.
- The release key's fingerprint: `<fingerprint of edgeslot-release.pub>`.
- The binaries are reproducible on one machine: `bash scripts/release_ci.sh`
  builds every architecture twice and compares them byte for byte.

## License

Apache-2.0 (LICENSE, NOTICE); third-party crates in THIRD_PARTY.md.
