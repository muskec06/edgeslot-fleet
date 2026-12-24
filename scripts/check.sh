#!/usr/bin/env bash
# Checks of the fleet server repository: format, lints, tests (the agent
# test drives the pinned runtime's `edgeslot` binary), the static musl build
# and the fleet-only scripts. Full log: /tmp/edgeslot-fleet-check.log.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
log=/tmp/edgeslot-fleet-check.log
: >"$log"
fail=0
# Tests make their scratch folders under TMPDIR: one folder per run, removed
# when the run passes, kept for a look when it fails (as in the public
# repository's check.sh, faz-27/02).
RUN_TMP="$(mktemp -d /tmp/es.XXXX)" && chmod 1777 "$RUN_TMP" || exit 1
export TMPDIR="$RUN_TMP"
stage() {
    local name=$1; shift
    if "$@" >>"$log" 2>&1; then echo "ok   $name"; else echo "FAIL $name"; fail=1; fi
}
stage fmt    cargo fmt --all -- --check
stage clippy cargo clippy --workspace --all-targets -- -D warnings
stage agent-bin cargo build -q -p edgeslot-tool --bin edgeslot
stage test   cargo test --workspace -q
for t in x86_64-unknown-linux-musl aarch64-unknown-linux-musl armv7-unknown-linux-musleabihf; do
    stage "build-$t" cargo build -q --release -p edgeslot-fleet --target "$t"
done
stage install-sh-pin bash scripts/sync_runtime.sh --verify
# scripts/ paths and FLEET.md API rows name real files and routes (faz-34/04).
stage doc-refs python3 scripts/doc_check.py --refs-only README.md docs/FLEET.md docs/SECURITY.md
# The release build as CI runs it (scripts/release_fleet_ci.sh, faz-35/03),
# for one target, built once, with a throwaway key: install_fleet.sh
# installs, upgrades and removes the server from it (faz-34/01), and the
# pinned install.sh installs a device from that server with --fleet
# (the public repository's test_install_sh.sh, FLEET_BIN).
release_dry() {
    local d rc pub
    d=$(mktemp -d)
    rc=0
    if pub=$(bash scripts/public_src.sh) &&
        bash scripts/release_fleet_ci.sh --out "$d/dist" --targets x86_64-unknown-linux-musl \
            --no-repro --public "$pub" >"$d/rel.log" 2>&1; then
        sh scripts/test_install_fleet.sh "$d/dist" >"$d/ifl.log" 2>&1 || { cat "$d/ifl.log"; rc=1; }
        FLEET_BIN=target/dist-build/x86_64-unknown-linux-musl/release/edgeslot-fleet \
            sh "$pub/scripts/test_install_sh.sh" "$d/dist" crates/edgeslot-fleet/dist/install.sh \
            >"$d/ish.log" 2>&1 || { cat "$d/ish.log"; rc=1; }
        grep -q "^PASS fleet_install" "$d/ish.log" || { echo "install.sh --fleet did not run"; rc=1; }
    else
        cat "$d/rel.log"
        rc=1
    fi
    rm -r -- "$d"; return $rc
}
stage release-dry release_dry
# Workflows parse, run scripts that exist, and publish nothing (faz-35/03).
stage workflows python3 scripts/workflow_check.py
if command -v shellcheck >/dev/null; then
    stage shellcheck bash -c 'shellcheck -s sh scripts/install_fleet.sh scripts/test_install_fleet.sh && shellcheck scripts/release_fleet.sh scripts/release_fleet_ci.sh scripts/public_src.sh scripts/sync_runtime.sh scripts/check.sh'
fi
# The server and a device on full disks (faz-39/01), side by side.
if [ "$(id -u)" = 0 ] && losetup -f >/dev/null 2>&1; then
    disk_full() {
        cargo build -q --release -p edgeslot-fleet -p edgeslotd -p edgeslot-tool --bins --example fleet_load || return 1
        python3 scripts/disk_full.py --no-build --only server & local s=$!
        local rc=0
        python3 scripts/disk_full.py --no-build --only device || rc=1
        wait "$s" || rc=1
        return $rc
    }
    stage disk-full disk_full
else
    echo "info  disk-full skipped: needs root and loop devices"
fi
# Devices and a server with wrong clocks (faz-40/00); the network and the
# returning fleet: scripts/net_faults.py by hand (3 min).
if [ "$(id -u)" = 0 ] && ls /usr/lib/*/faketime/libfaketimeMT.so.1 >/dev/null 2>&1; then
    stage wrong-clock bash -c 'cargo build -q --release -p edgeslot-fleet -p edgeslotd -p edgeslot-tool --bins && python3 scripts/net_faults.py --no-build --only clock'
else
    echo "info  wrong-clock skipped: needs root and libfaketime"
fi
# Disks without inodes and gone read-only (faz-40/01).
if [ "$(id -u)" = 0 ] && losetup -f >/dev/null 2>&1; then
    stage bad-disk bash -c 'cargo build -q --release -p edgeslot-fleet -p edgeslotd -p edgeslot-tool --bins --example fleet_load && python3 scripts/bad_disk.py --no-build'
fi
# Every fsync takes 200 ms: heartbeats do not wait, nothing confirmed is
# lost (faz-40/02). Fewer devices and a wider limit than by hand: the
# machine may be busy.
stage slow-fsync bash -c 'cargo build -q --release -p edgeslot-fleet --bins --example fleet_load && python3 scripts/slow_fsync.py --no-build --devices 500 --seconds 4 --limit 150'
stage scope-scan bash -c 'cargo build -q --release -p edgeslot-fleet -p edgeslot-tool && python3 scripts/scope_scan.py >/dev/null'
if command -v node >/dev/null && node -e 'require("playwright")' 2>/dev/null; then
    stage panel-xss bash -c 'cargo build -q --release -p edgeslot-fleet && python3 scripts/panel_xss_check.py'
    stage panel-qr node scripts/qr_test.js
fi
# Folders kept by earlier failed runs go once nothing touched them for two
# hours.
find /tmp -maxdepth 1 -type d -name 'es.????' -mmin +120 ! -path "$RUN_TMP" 2>/dev/null |
    while read -r old; do
        case "$old" in /tmp/es.????) rm -r -- "$old" && echo "info  removed a kept tmp of an earlier run: $old" ;; esac
    done
if [ "$fail" = 0 ]; then
    case "$RUN_TMP" in /tmp/es.?*) rm -r -- "$RUN_TMP" ;; esac
    echo "check: OK"
else
    echo "info  tmp kept: $RUN_TMP"
    echo "check: FAIL (log: $log)"
    exit 1
fi
