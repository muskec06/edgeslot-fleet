#!/usr/bin/env python3
"""Phase 36 gate (faz-36/03): version 0.1.0 prepared (not released), a first
user's path from the docs on a fresh machine, a release key handover; and
the phase 35 gate's checks again. x86_64 container (D-049: no board).

  version          both repositories at 0.1.0 (Cargo, a dated CHANGELOG
                   section), the server pins the public commit it is built
                   from, the v0.1.0 tag in both repositories (D-244), the
                   release notes draft names install.sh in the release folder
  first_user       scripts/vm_first_user.py: the marked doc blocks in a
                   Debian 12 VM (qemu TCG, emulated timings; faz-36/01);
                   needs root and debootstrap, skipped with --quick
  key_handover     edgeslot:scripts/key_handover_check.py from the pinned public
                   source: three devices, one away, real binaries (faz-36/02);
                   the dist unit test (revoked keys neither named nor served)
  release_two_keys scripts/release_fleet_ci.sh --next-key (x86_64): every slot
                   opens with each key alone, both .pub in the folder
  vm_systemd, journal, release_ci, workflows, upgrade, docs, scope_scan,
  panel_xss, the server checks, units, size
                   the phase 35 gate's checks (scripts/gate_faz35.py)

Usage: python3 scripts/gate_faz36.py [--out results/<date>-gate-faz36.json] [--quick] [--only a,b]
x86 numbers only (the VMs' are emulated); board: not measured.
"""
import argparse
import json
import os
import platform
import re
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
from gate_faz32 import check_config_waves, check_import_changes, check_sites_report, stop_one  # noqa: E402
from gate_faz33 import check_config_diff, check_frozen_report, check_site_devices  # noqa: E402
from gate_faz34 import check_panel_xss, check_scope_scan  # noqa: E402
from gate_faz35 import (check_docs, check_journal_days, check_release_ci, check_upgrade2,  # noqa: E402
                        check_vm_systemd, check_workflows)


def public_src():
    return subprocess.run(["bash", "scripts/public_src.sh"], cwd=ROOT, capture_output=True, text=True,
                          check=True).stdout.strip()


def check_version():
    pub = public_src()
    r = {}
    ver = lambda path, pat: (re.search(pat, open(path).read(), re.M) or [None, None])[1]  # noqa: E731
    r["public_version"] = ver(os.path.join(pub, "Cargo.toml"), r'^version = "([^"]+)"')
    r["fleet_version"] = subprocess.run(["cargo", "pkgid", "-p", "edgeslot-fleet"], cwd=ROOT, capture_output=True,
                                        text=True).stdout.strip().rsplit("@", 1)[-1].rsplit("#", 1)[-1]
    heads = {}
    for name, base in (("public", pub), ("fleet", ROOT)):
        heads[name] = ver(os.path.join(base, "CHANGELOG.md"), r"^## (\d.+)$")  # not "Unreleased"
    r["changelog"] = heads
    r["pin"] = os.path.basename(pub)[:12]
    tags = {}
    for name, url in (("public", "https://github.com/muskec06/edgeslot"),
                      ("fleet", None)):
        cmd = ["git", "ls-remote", "--tags", url or "origin"]
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=120)
        tags[name] = {"rc": p.returncode, "v_tags": [x.split("refs/tags/")[1] for x in p.stdout.splitlines()
                                                     if "refs/tags/v" in x]}
    r["tags"] = tags
    notes = open(os.path.join(ROOT, "docs", "release-notes-0.1.0.md")).read()
    r["notes_install_from_release"] = '"$RELEASE/install.sh"' in notes
    ok = (r["public_version"] == r["fleet_version"] == "0.1.0"
          and all(h and re.fullmatch(r"0\.1\.0 — \d{4}-\d\d-\d\d", h) for h in heads.values())
          and all(t["rc"] == 0 and "v0.1.0" in t["v_tags"] for t in tags.values())
          and r["notes_install_from_release"])
    return bool(ok), r


def check_first_user(arch="x86_64"):
    qemu = "qemu-system-" + ("arm" if arch == "armv7" else arch)
    if os.geteuid() != 0 or not shutil.which("debootstrap") or not shutil.which(qemu):
        return False, {"skipped": f"needs root, debootstrap and {qemu}"}
    d = tempfile.mkdtemp(prefix="es-g36vm-")
    try:
        out = os.path.join(d, "vm.json")
        t0 = time.monotonic()
        p = subprocess.run([sys.executable, "scripts/vm_first_user.py", "--arch", arch, "--out", out], cwd=ROOT,
                           capture_output=True, text=True, timeout=3600,
                           env={**os.environ, "EDGESLOT_PUBLIC": public_src()})
        try:
            with open(out) as f:
                v = json.load(f)
        except (OSError, ValueError):
            return False, {"rc": p.returncode, "tail": (p.stdout + p.stderr)[-800:]}
        checks = v.get("checks", {})
        r = {"rc": p.returncode, "checks": f"{sum(map(bool, checks.values()))}/{len(checks)}",
             "failed": [k for k, x in checks.items() if not x], "blocks": v.get("blocks"),
             "emulated_ms": v.get("emulated_ms"), "seconds": v.get("seconds"),
             "wall_s": round(time.monotonic() - t0, 1), "note": "qemu TCG: emulated timings"}
        return p.returncode == 0 and v.get("passed") is True, r
    finally:
        shutil.rmtree(d, ignore_errors=True)


def check_key_handover(*extra):
    pub = public_src()
    t0 = time.monotonic()
    p = subprocess.run([sys.executable, os.path.join(pub, "scripts", "key_handover_check.py"), *extra], cwd=pub,
                       capture_output=True, text=True, timeout=1800)
    try:
        v = json.loads(p.stdout[p.stdout.index("{"):])
    except ValueError:
        return False, {"rc": p.returncode, "tail": (p.stdout + p.stderr)[-800:]}
    r = {"rc": p.returncode, "checks": v.get("checks"), "agent_messages": len(v.get("agent_messages", [])),
         "seconds": round(time.monotonic() - t0, 1)}
    r["dist_unit"] = cargo_tests("dist", ["cargo", "test", "-q", "-p", "edgeslot-fleet", "--lib", "--", "dist::"])
    return p.returncode == 0 and v.get("passed") is True and r["dist_unit"]["ok"], r


def check_release_two_keys():
    pub = public_src()
    es = os.path.join(pub, "target", "release", "edgeslotd")
    if not os.access(es, os.X_OK):
        run(["cargo", "build", "-q", "--release", "-p", "edgeslotd", "--bin", "edgeslotd"], cwd=pub)
    d = tempfile.mkdtemp(prefix="es-g36keys-")
    try:
        for k in ("old", "new"):
            run([es, "keygen", os.path.join(d, k)])
        dist = os.path.join(d, "dist")
        t0 = time.monotonic()
        p = subprocess.run(["bash", "scripts/release_fleet_ci.sh", "--out", dist, "--targets",
                            "x86_64-unknown-linux-musl", "--no-repro", "--public", pub,
                            "--key", os.path.join(d, "old.key"), "--next-key", os.path.join(d, "new.key")],
                           cwd=ROOT, capture_output=True, text=True, timeout=3600)
        r = {"rc": p.returncode, "seconds": round(time.monotonic() - t0, 1),
             "verified": [x for x in (p.stdout + p.stderr).splitlines() if "slots verified" in x]}
        if p.returncode != 0:
            r["tail"] = (p.stdout + p.stderr)[-800:]
            return False, r
        r["pubs"] = sorted(f for f in os.listdir(dist) if f.endswith(".pub"))
        ids = [open(os.path.join(d, k + ".pub")).read().split()[1][:16] for k in ("old", "new")]
        signed = {}
        for f in sorted(os.listdir(dist)):
            if f.endswith(".slot"):
                line = [x for x in run([es, "inspect", os.path.join(dist, f)]).stdout.splitlines()
                        if "signed" in x]
                signed[f] = all(i in (line[0] if line else "") for i in ids)
        r["slots_signed_by_both"] = signed
        ok = r["pubs"] == ["new.pub", "old.pub"] and signed and all(signed.values()) and r["verified"]
        return bool(ok), r
    finally:
        shutil.rmtree(d, ignore_errors=True)


SLOW = (("vm_systemd", check_vm_systemd), ("first_user", check_first_user))


def main(slow=SLOW, more=()):
    """`slow`: skipped with --quick; `more`: a later phase's own checks."""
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

    for name, f in slow:
        if want(name) and not a.quick:
            checks[name], out[name] = f()
    for name, f in (*more, ("version", check_version), ("key_handover", check_key_handover),
                    ("release_two_keys", check_release_two_keys), ("tmp", check_tmp), ("journal", check_journal_days), ("release_ci", check_release_ci),
                    ("workflows", check_workflows), ("upgrade", check_upgrade2), ("docs", check_docs),
                    ("scope_scan", check_scope_scan), ("panel_xss", check_panel_xss)):
        if want(name):
            checks[name], out[name] = f()
    w = tempfile.mkdtemp(prefix="es-gate36-")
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
