#!/usr/bin/env python3
"""Phase 35 gate (faz-35/04): the fleet server in its own repository, under
systemd, with a small journal and its release built the CI way; x86_64
container (D-049: no board).

  vm_systemd     scripts/vm_fleet_init.py: a Debian 12 VM (qemu TCG, so
                 emulated timings) installs the server as a service, reboots,
                 survives SIGKILL, installs a device from it, upgrades, purges
                 (faz-35/01); needs root and debootstrap, skipped with --quick
  journal        examples/device_days: a journal record for 10 000 devices
                 at most 40 KB and the same days after a reload; the history
                 and devdays unit tests (format 5, never replayed twice,
                 format 4 still read; faz-35/02)
  release_ci     scripts/release_fleet_ci.sh for x86_64, built twice and
                 compared, every slot opened with the public key alone; on
                 its output test_install_fleet.sh and the pinned
                 install.sh --fleet (faz-35/03)
  workflows      scripts/workflow_check.py: workflows parse and publish nothing
  upgrade        scripts/upgrade_check.py from the phase 30 server (data
                 format 0) and from the last one before the split (format 1)
  docs           scripts/doc_check.py --refs-only: paths and routes exist
  scope_scan, panel_xss and the phase 33..24 checks
                 the earlier gates' own checks, again
  units          cargo test of this workspace (the agent test drives the
                 pinned runtime's `edgeslot`)
  size           edgeslot-fleet binary (x86_64 musl), panel assets (review)

Usage: python3 scripts/gate_faz35.py [--out results/<date>-gate-faz35.json] [--quick] [--only a,b]
x86 numbers only (the VM's are emulated); board: not measured.
"""
import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gate_faz21 import run  # noqa: E402
from gate_faz23 import ROOT, cargo_tests  # noqa: E402
from gate_faz24 import check_journal, check_lockout, check_qr  # noqa: E402
from gate_faz26 import REL, check_approval, check_chain, check_idle  # noqa: E402
from gate_faz27 import check_anchor, check_config_approval, check_tmp  # noqa: E402
from gate_faz28 import check_approval_notify, check_audit_visibility, check_bulk, check_rss  # noqa: E402
from gate_faz29 import check_lock, check_report, check_scoped  # noqa: E402
from gate_faz30 import (check_audit_scan, check_backup30, check_bulk30, check_history,  # noqa: E402
                        check_oidc, check_tokens)
from gate_faz31 import check_bulk_events, check_config_fill, check_sessions, check_sites  # noqa: E402
from gate_faz32 import check_config_waves, check_import_changes, check_sites_report, json_tail, stop_one  # noqa: E402
from gate_faz33 import check_config_diff, check_frozen_report, check_site_devices  # noqa: E402
from gate_faz34 import check_panel_xss, check_scope_scan, script  # noqa: E402

FAZ34_LAST = "9f6c42c"  # the public repository's last commit with the server (faz-35/00a)


def check_vm_systemd():
    if os.geteuid() != 0 or not shutil.which("debootstrap") or not shutil.which("qemu-system-x86_64"):
        return False, {"skipped": "needs root, debootstrap and qemu-system-x86_64"}
    d = tempfile.mkdtemp(prefix="es-g35vm-")
    try:
        out = os.path.join(d, "vm.json")
        t0 = time.monotonic()
        p = subprocess.run([sys.executable, "scripts/vm_fleet_init.py", "--out", out], cwd=ROOT,
                           capture_output=True, text=True, timeout=3600)
        try:
            with open(out) as f:
                v = json.load(f)
        except (OSError, ValueError):
            return False, {"rc": p.returncode, "tail": (p.stdout + p.stderr)[-800:]}
        checks = v.get("checks", {})
        r = {"rc": p.returncode, "passed": v.get("passed"), "checks": f"{sum(map(bool, checks.values()))}/{len(checks)}",
             "failed": [k for k, x in checks.items() if not x], "seconds": v.get("seconds"),
             "emulated_ms": v.get("emulated_ms"), "rss_kb_server_after_reboot": v.get("rss_kb_server_after_reboot"),
             "wall_s": round(time.monotonic() - t0, 1), "note": "qemu TCG: emulated timings"}
        return p.returncode == 0 and v.get("passed") is True, r
    finally:
        shutil.rmtree(d, ignore_errors=True)


def check_journal_days():
    p = subprocess.run(["cargo", "run", "-q", "-p", "edgeslot-fleet", "--release", "--example", "device_days"],
                       cwd=ROOT, capture_output=True, text=True, timeout=1800)
    try:
        v = json_tail(p.stdout)
    except ValueError:
        return False, {"tail": (p.stdout + p.stderr)[-600:]}
    r = {k: v.get(k) for k in ("devices", "days", "journal_bytes", "journal_ms", "read_ms", "same_after_reload")}
    r["before_bytes"] = 310_080
    r["target_bytes"] = 40_000
    r["units"] = cargo_tests("history", ["cargo", "test", "-q", "-p", "edgeslot-fleet", "--lib", "--", "history",
                                         "devdays"])
    ok = p.returncode == 0 and v.get("same_after_reload") is True and 0 < v.get("journal_bytes", 1 << 30) <= 40_000 \
        and r["units"]["ok"]
    return bool(ok), r


def check_release_ci():
    d = tempfile.mkdtemp(prefix="es-g35rel-")
    r = {}
    try:
        pub = subprocess.run(["bash", "scripts/public_src.sh"], cwd=ROOT, capture_output=True, text=True,
                             check=True).stdout.strip()
        r["public_commit"] = os.path.basename(pub)[:12]
        dist = os.path.join(d, "dist")
        t0 = time.monotonic()
        p = subprocess.run(["bash", "scripts/release_fleet_ci.sh", "--out", dist, "--targets",
                            "x86_64-unknown-linux-musl", "--public", pub], cwd=ROOT, capture_output=True, text=True,
                           timeout=3600)
        r["release_s"] = round(time.monotonic() - t0, 1)
        log = p.stdout + p.stderr
        r["release"] = p.returncode
        r["repro_lines"] = [x for x in log.splitlines() if "reproducibility" in x]
        r["verified"] = [x for x in log.splitlines() if "slots verified" in x]
        if p.returncode != 0:
            r["tail"] = log[-800:]
            return False, r
        r["files"] = len(os.listdir(dist))
        q = subprocess.run(["sh", "scripts/test_install_fleet.sh", dist], cwd=ROOT, capture_output=True, text=True,
                           timeout=900)
        lines = q.stdout.splitlines()
        r["install_fleet"] = {"rc": q.returncode, "pass": sum(x.startswith("PASS ") for x in lines),
                              "fail": [x[5:] for x in lines if x.startswith("FAIL ")]}
        fleet = os.path.join(ROOT, "target", "dist-build", "x86_64-unknown-linux-musl", "release", "edgeslot-fleet")
        q = subprocess.run(["sh", os.path.join(pub, "scripts", "test_install_sh.sh"), dist,
                            "crates/edgeslot-fleet/dist/install.sh"], cwd=ROOT, capture_output=True, text=True,
                           timeout=900, env={**os.environ, "FLEET_BIN": fleet})
        lines = q.stdout.splitlines()
        r["install_sh"] = {"rc": q.returncode, "pass": sum(x.startswith("PASS ") for x in lines),
                           "fleet": [x[5:] for x in lines if x.startswith("PASS fleet")],
                           "fail": [x[5:] for x in lines if x.startswith("FAIL ")]}
    finally:
        shutil.rmtree(d, ignore_errors=True)
    ok = (r.get("release") == 0 and r["repro_lines"] and all(" 0 differing" in x for x in r["repro_lines"])
          and len(r["repro_lines"]) == 2 and r["verified"]
          and r["install_fleet"]["rc"] == 0 and not r["install_fleet"]["fail"] and r["install_fleet"]["pass"] >= 18
          and r["install_sh"]["rc"] == 0 and not r["install_sh"]["fail"] and len(r["install_sh"]["fleet"]) >= 5)
    return bool(ok), r


def check_workflows():
    p = subprocess.run([sys.executable, "scripts/workflow_check.py"], cwd=ROOT, capture_output=True, text=True)
    return p.returncode == 0, {"summary": p.stdout.strip()[-300:]}


def check_upgrade2():
    r, ok = {}, True
    for name, old in (("from_faz30", None), ("from_faz34", FAZ34_LAST)):
        rc, v = script(["scripts/upgrade_check.py"] + (["--old", old] if old else []))
        r[name] = {k: v.get(k) for k in ("old_commit", "old_format", "upgrade_line", "same", "history", "once",
                                         "unchanged", "ok", "tail")}
        ok = ok and rc == 0 and v.get("ok") is True
    return ok, r


def check_docs():
    p = subprocess.run([sys.executable, "scripts/doc_check.py", "--refs-only", "README.md", "docs/FLEET.md",
                        "docs/SECURITY.md"], cwd=ROOT, capture_output=True, text=True, timeout=600)
    last = (p.stdout.strip().splitlines() or [""])[-1]
    return p.returncode == 0 and "0 broken" in last, {"summary": last}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    ap.add_argument("--quick", action="store_true", help="fewer devices and runs; no VM, no long cargo checks")
    ap.add_argument("--only", help="comma-separated checks (development)")
    a = ap.parse_args()
    run(["cargo", "build", "-q", "--release", "-p", "edgeslot-fleet", "--bin", "edgeslot-fleet",
         "--example", "fleet_load", "--example", "history_size", "--example", "history_groups",
         "--example", "audit_scan", "--example", "daily_size", "--example", "device_days"], cwd=ROOT)
    run(["cargo", "build", "-q", "--release", "-p", "edgeslot-tool"], cwd=ROOT)
    fleet = os.path.join(REL, "edgeslot-fleet")
    checks, out = {}, {"machine": f"{platform.machine()} container, {os.cpu_count()} CPUs (x86; board: not measured)"}
    only = set(a.only.split(",")) if a.only else None

    def want(name):
        return only is None or name in only

    if want("vm_systemd") and not a.quick:
        checks["vm_systemd"], out["vm_systemd"] = check_vm_systemd()
    for name, f in (("tmp", check_tmp), ("journal", check_journal_days), ("release_ci", check_release_ci),
                    ("workflows", check_workflows), ("upgrade", check_upgrade2), ("docs", check_docs),
                    ("scope_scan", check_scope_scan), ("panel_xss", check_panel_xss)):
        if want(name):
            checks[name], out[name] = f()
    w = tempfile.mkdtemp(prefix="es-gate35-")
    procs = []
    server_checks = (("config_diff", check_config_diff), ("frozen_report", check_frozen_report),
                     ("site_devices", check_site_devices),
                     ("sites_report", check_sites_report), ("import_changes", check_import_changes),
                     ("sites", check_sites), ("sessions", check_sessions), ("bulk_events", check_bulk_events),
                     ("history", check_history), ("bulk", check_bulk30), ("tokens", check_tokens),
                     ("oidc", check_oidc), ("scoped", check_scoped), ("report", check_report),
                     ("bulk28", check_bulk), ("approval_notify", check_approval_notify),
                     ("audit_visibility", check_audit_visibility), ("config_approval", check_config_approval),
                     ("anchor", check_anchor), ("approval", check_approval), ("chain", check_chain),
                     ("lockout", check_lockout))
    try:
        for name, f in server_checks:
            if want(name):
                checks[name], out[name] = f(fleet, w, procs)
        if want("idle"):
            checks["idle"], out["idle"] = check_idle(w, procs)
    finally:
        for p in procs:
            stop_one(p)
        shutil.rmtree(w, ignore_errors=True)
    if want("config_waves"):
        checks["config_waves"], out["config_waves"] = check_config_waves(w)
    if want("config_fill"):
        checks["config_fill"], out["config_fill"] = check_config_fill(w)
    if want("qr"):
        checks["qr"], out["qr"] = check_qr()
    if want("history_journal"):
        checks["history_journal"], out["history_journal"] = check_journal(1000 if a.quick else 10_000)
    if want("audit_scan"):
        checks["audit_scan"], out["audit_scan"] = check_audit_scan(a.quick)
    if want("lock"):
        checks["lock"], out["lock"] = check_lock(a.quick)
    if want("backup"):
        checks["backup"], out["backup"] = check_backup30(a.quick)
    if want("rss"):
        checks["rss"], out["rss"] = check_rss(a.quick)

    if a.quick or only:
        print(json.dumps({"checks": checks, **out}, indent=2))
        sys.exit(0 if all(checks.values()) else 1)

    t = {"workspace": cargo_tests("workspace", ["cargo", "test", "-q"])}
    checks["units"] = all(v["ok"] for v in t.values())
    out["units"] = t

    run(["cargo", "build", "-q", "--release", "-p", "edgeslot-fleet", "--target", "x86_64-unknown-linux-musl"],
        cwd=ROOT)
    musl = os.path.join(ROOT, "target", "x86_64-unknown-linux-musl", "release", "edgeslot-fleet")
    web = os.path.join(ROOT, "crates", "edgeslot-fleet", "web")
    out["size"] = {"edgeslot_fleet_x86_64_musl_bytes": os.path.getsize(musl),
                   "panel_assets_bytes": sum(os.path.getsize(os.path.join(web, f)) for f in os.listdir(web))}

    out["checks"] = checks
    out["pass"] = sum(bool(v) for v in checks.values())
    out["total"] = len(checks)
    text = json.dumps(out, indent=2, ensure_ascii=False)
    print(text)
    if a.out:
        with open(a.out, "w") as f:
            f.write(text + "\n")
    sys.exit(0 if all(checks.values()) else 1)


if __name__ == "__main__":
    main()
