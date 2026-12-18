# edgeslot-fleet

The fleet server of [Edgeslot](https://github.com/muskec06/edgeslot): device enrollment, health,
staged rollouts, configuration, audit and the web panel, in one static binary.

Proprietary: see LICENSE. The device side (runtime, `edgeslot agent`,
`install.sh`) is open source (Apache-2.0) in the public repository; this
server is built against a pinned commit of it (`scripts/sync_runtime.sh`).

- Build: `cargo build --release -p edgeslot-fleet`
- Check: `bash scripts/check.sh`
- Docs: docs/FLEET.md
