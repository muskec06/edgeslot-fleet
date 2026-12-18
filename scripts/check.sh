#!/usr/bin/env bash
# Checks of the fleet server repository: format, lints, tests (the agent
# test drives the pinned runtime's `edgeslot` binary), the static musl build
# and the fleet-only scripts. Full log: /tmp/edgeslot-fleet-check.log.
set -uo pipefail
cd "$(dirname "$0")/.."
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
if command -v shellcheck >/dev/null; then
    stage shellcheck shellcheck -s sh scripts/install_fleet.sh scripts/test_install_fleet.sh
fi
stage scope-scan bash -c 'cargo build -q --release -p edgeslot-fleet -p edgeslot-tool && python3 scripts/scope_scan.py >/dev/null'
if command -v node >/dev/null && node -e 'require("playwright")' 2>/dev/null; then
    stage panel-xss bash -c 'cargo build -q --release -p edgeslot-fleet && python3 scripts/panel_xss_check.py'
    stage panel-qr node scripts/qr_test.js
fi
if [ "$fail" = 0 ]; then echo "check: OK"; else echo "check: FAIL (log: $log)"; exit 1; fi
