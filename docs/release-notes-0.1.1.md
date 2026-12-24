<!-- Taslak (faz-41/02): yayımlanmadı, "Release yap" beklenir. Hedef commit yayın anında yazılır; dosyalar o commit'ten `scripts/release_ci.sh --key` ile. README'nin iki v0.1.0 adresi yayınla birlikte v0.1.1 olur. -->

# Edgeslot 0.1.1

Corrections to 0.1.0. The package format, the plugin protocol and the fleet
protocol are the same.

- **A wrong clock:** a board without a battery clock or NTP is no longer
  refused by its fleet server; the agent goes on with the server's signed
  time. The system clock is not touched.
- **A failing disk:** a disk that went read-only after an error, or has no
  inodes left, no longer keeps plugins from starting; the agent goes on and
  reports it.
- **A quiet journal:** an agent out of reach of its server or repository says
  each error once and then once an hour (before: about 9000 lines a day).

**Tested on** x86_64 and i686 machines and in emulated ARM (aarch64, armv7)
virtual machines. It has not run on a real board yet: memory, latency and
start time on a board are not measured.

The full list is in [CHANGELOG.md](https://github.com/muskec06/edgeslot/blob/v0.1.1/CHANGELOG.md).

## Update from 0.1.0

Run the new `install.sh` over it: the runtime and the agent change to the new
version in place and plugins start again; what is installed stays.

```sh
RELEASE=https://github.com/muskec06/edgeslot/releases/download/v0.1.1
curl -fsSLO "$RELEASE/install.sh"
curl -fsSLO "$RELEASE/edgeslot-release.pub"
sudo sh install.sh --from "$RELEASE" --key edgeslot-release.pub
```

Devices with an update agent take it from their repository instead: add
`edgeslotd-0.1.1.slot` and `edgeslot-0.1.1.slot` to it. A version that does
not start, or an agent that no longer reaches its fleet server, goes back by
itself.

## Install

The same lines on a fresh Debian or Raspberry Pi OS machine; add
`--with-examples` for the plugins of the README's quick start.

## Verify

- `sha256sum -c SHA256SUMS` in the release folder.
- Every `.slot` is signed; `edgeslotd unpack <file.slot> <dir> --trust <dir with edgeslot-release.pub>`
  refuses a package that key did not sign.
- The release key's fingerprint: `817df9dbef71d678`.

## License

Apache-2.0 (LICENSE, NOTICE); third-party crates in THIRD_PARTY.md.
