#!/usr/bin/env python3
"""Phase 38 gate (faz-38/04): the first user's path on 32 bit armv7 too, the
certificate watch, many devices behind the TLS proxy, records written after
the store lock; and the phase 37 gate's checks again. x86_64 container
(D-049: no board).

  first_user     scripts/vm_first_user.py on Debian 12 x86_64, arm64 and
                 armhf, two at a time (qemu TCG, emulated timings): every
                 marked doc block, https through nginx, and the built-in
                 alert for the expiring certificate (faz-38/00, 01);
                 skipped with --quick
  tls_load       scripts/tls_load.py: 1000 and 5000 devices waiting behind
                 nginx set up as documented: no error, nobody dropped,
                 heartbeat p99 under 100 ms (faz-38/02)
  killed         tests/serve.rs: SIGKILL amid heartbeats and changes, five
                 times over: every confirmed change is there (faz-38/03)
  backup         the longest heartbeat while backups are taken, three runs,
                 each under 35 ms (faz-38/03; one run under 50 ms before)
  everything else  the phase 37 gate's checks (scripts/gate_faz37.py)

Usage: python3 scripts/gate_faz38.py [--out results/<date>-gate-faz38.json] [--quick] [--only a,b]
Needs what gate_faz37.py needs and 20000 open files.
x86 numbers only (the VMs' are emulated); board: not measured.
"""
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate_faz36 as g36  # noqa: E402
import gate_faz37 as g37  # noqa: E402
from gate_faz29 import check_backup  # noqa: E402

BACKUP_MAX_MS = 35
TLS_P99_MS = 100


def check_first_user_all():
    archs = ("x86_64", "aarch64", "armv7")
    with ThreadPoolExecutor(2) as pool:
        got = dict(zip(archs, pool.map(g36.check_first_user, archs)))
    n = f"{g37.PATH_CHECKS}/{g37.PATH_CHECKS}"
    return all(ok and r["checks"] == n for ok, r in got.values()), {arch: r for arch, (_, r) in got.items()}


def check_tls_load():
    runs = {"documented-1000": 1000, "documented-5000": 5000}
    with tempfile.TemporaryDirectory(prefix="es-g38tls-") as d:
        out = os.path.join(d, "tls.json")
        p = subprocess.run([sys.executable, "scripts/tls_load.py", "--only", ",".join(runs), "--out", out],
                           cwd=g36.ROOT, capture_output=True, text=True, timeout=1800)
        try:
            with open(out) as f:
                got = json.load(f)["runs"]
        except (OSError, ValueError):
            return False, {"rc": p.returncode, "tail": (p.stdout + p.stderr)[-800:]}
    keys = ("errors", "wait_errors", "latency_ms", "waiting", "heartbeats", "nginx_pss_max_kb", "failed")
    r = {name: {k: got[name].get(k) for k in keys} for name in runs}
    ok = all(x["failed"] is None and x["errors"] == {} and x["latency_ms"]["p99"] < TLS_P99_MS
             and x["waiting"]["min"] >= 0.98 * runs[name] for name, x in r.items())
    return ok, r


def check_killed():
    name = "a_killed_server_keeps_every_confirmed_change"
    cmd = ["cargo", "test", "-q", "-p", "edgeslot-fleet", "--test", "serve", name]
    runs = [g36.cargo_tests("killed", cmd) for _ in range(5)]
    return all(r["ok"] and r["tests"] == 1 for r in runs), {"runs": runs}


def check_backup38(quick):
    runs = [check_backup(quick) for _ in range(1 if quick else 3)]
    top = [(r.get("backup_ms") or {}).get("max") for _, r in runs]
    ok = all(good for good, _ in runs) and all(t is not None and t < BACKUP_MAX_MS for t in top)
    return ok, {"backup_max_ms": top, "limit_ms": BACKUP_MAX_MS, "runs": [r for _, r in runs]}


if __name__ == "__main__":
    g36.check_backup30 = check_backup38  # the stricter check in its place
    g36.main(slow=(("vm_systemd", g36.check_vm_systemd), ("first_user", check_first_user_all)),
             more=(("key_handover_oci", g37.check_key_handover_oci), ("tls_load", check_tls_load),
                   ("killed", check_killed)))
