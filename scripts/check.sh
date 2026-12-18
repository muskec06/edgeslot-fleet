#!/usr/bin/env bash
# Checks of the fleet server repository: format, lints, tests (the agent
# test drives the pinned runtime's `edgeslot` binary), the static musl build
# and the fleet-only scripts. Full log: /tmp/edgeslot-fleet-check.log.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
log=/tmp/edgeslot-fleet-check.log
: >"$log"
fail=0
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
# Release files for one target with a throwaway key; install_fleet.sh
# installs, upgrades and removes the server from them (faz-34/01).
release_dry() {
    local d rc es=target/x86_64-unknown-linux-musl/release/edgeslotd
    d=$(mktemp -d)
    rc=0
    if cargo build -q --release -p edgeslotd --bin edgeslotd --target x86_64-unknown-linux-musl &&
        mkdir "$d/trusted" && "$es" keygen "$d/trusted/ci" >/dev/null &&
        bash scripts/release_fleet.sh --key "$d/trusted/ci.key" --out "$d/dist" \
            --targets x86_64-unknown-linux-musl >/dev/null; then
        sh scripts/test_install_fleet.sh "$d/dist" >"$d/ifl.log" 2>&1 || { cat "$d/ifl.log"; rc=1; }
    else
        rc=1
    fi
    rm -r -- "$d"; return $rc
}
stage release-dry release_dry
if command -v shellcheck >/dev/null; then
    stage shellcheck bash -c 'shellcheck -s sh scripts/install_fleet.sh scripts/test_install_fleet.sh && shellcheck scripts/release_fleet.sh scripts/sync_runtime.sh scripts/check.sh'
fi
stage scope-scan bash -c 'cargo build -q --release -p edgeslot-fleet -p edgeslot-tool && python3 scripts/scope_scan.py >/dev/null'
if command -v node >/dev/null && node -e 'require("playwright")' 2>/dev/null; then
    stage panel-xss bash -c 'cargo build -q --release -p edgeslot-fleet && python3 scripts/panel_xss_check.py'
    stage panel-qr node scripts/qr_test.js
fi
if [ "$fail" = 0 ]; then echo "check: OK"; else echo "check: FAIL (log: $log)"; exit 1; fi
