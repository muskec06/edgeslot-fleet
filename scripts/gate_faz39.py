#!/usr/bin/env python3
"""Phase 39 gate (faz-39/04): what goes wrong in the field - a power cut, a
full disk, one change to the whole fleet, months of running; and the phase
38 gate's checks again. x86_64 container (D-049: no board).

  power_cut     scripts/power_cut.py: cuts right after an answer, an install or
                at random; nothing confirmed is lost, the event chain
                verifies, the control file is lost at least once (faz-39/00);
                skipped with --quick
  disk_full     scripts/disk_full.py: server and device on real full disks (01)
  many_records  scripts/many_records.py: 10 000 devices changed as one, three
                runs, the longest heartbeat under 100 ms (02)
  long_run      results/*-long-run.json: 80 minutes with every ring and list in memory
                full after the warm-up, no memory, open files or threads
                that keep growing, months frozen; and
                scripts/long_run.py again for four minutes, which shows that
                all of it still works together, not that memory is level:
                a server's day of samples is still filling (03)
  beside        admin commands beside a running server go through it, a
                sign-in undoes nobody's change, a removed device stays
                removed (03)
  everything else  the phase 38 gate's checks (scripts/gate_faz38.py)

Usage: python3 scripts/gate_faz39.py [--out results/<date>-gate-faz39.json] [--quick] [--only a,b]
Needs what gate_faz38.py needs, root, loop devices and libfaketime.
x86 numbers only (the VMs' are emulated); board: not measured.
"""
import glob
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate_faz36 as g36  # noqa: E402
import gate_faz37 as g37  # noqa: E402
import gate_faz38 as g38  # noqa: E402

QUICK = "--quick" in sys.argv


def script(name, *args, timeout=2400):
    """Runs a measuring script: its exit code and what it wrote to --out."""
    with tempfile.TemporaryDirectory(prefix="es-g39-") as d:
        out = os.path.join(d, "out.json")
        p = subprocess.run([sys.executable, f"scripts/{name}.py", *args, "--out", out], cwd=g36.ROOT,
                           capture_output=True, text=True, timeout=timeout)
        try:
            with open(out) as f:
                return p.returncode, json.load(f)
        except (OSError, ValueError):
            return p.returncode, {"tail": (p.stdout + p.stderr)[-800:]}


def check_power_cut():
    rc, v = script("power_cut", "--cuts", "12", "--jobs", "2", "--seed", "394")
    r = {k: v.get(k) for k in ("cuts", "changes", "installs", "control_lost", "problems", "tail") if k in v}
    return rc == 0 and v.get("passed") is True, {"rc": rc, **r}


def check_disk_full():
    rc, v = script("disk_full")
    checks = v.get("checks") or []
    return rc == 0 and bool(checks), {"rc": rc, "passed": v.get("passed"), "tail": v.get("tail")}


def check_many_records():
    rc, v = script("many_records", *(("--devices", "1000", "--runs", "1") if QUICK else ()))
    return rc == 0 and v.get("passed") is True, {
        "rc": rc, **{k: v.get(k) for k in ("devices", "limit_ms", "longest_heartbeat_ms", "tail") if k in v}}


def check_long_run():
    files = sorted(glob.glob(os.path.join(g36.ROOT, "results", "*-long-run.json")))
    r, full = {}, {}
    if files:
        with open(files[-1]) as f:
            full = json.load(f)
        r["long"] = {"file": os.path.basename(files[-1]),
                     **{k: full.get(k) for k in ("seconds", "warmup_s", "calendar_days", "passed")},
                     "months_frozen": len(full.get("months_frozen", []))}
    # Memory still fills in so short a run: only the files, threads and work.
    rc, v = script("long_run", "--seconds", "240", "--warmup", "60", "--sample", "5", "--growth", "400")
    r["short"] = {"rc": rc, "failed": [k for k, x in (v.get("checks") or {}).items() if not x],
                  **{k: v.get(k) for k in ("seconds", "plugins_killed", "updates", "heartbeats", "refused", "tail")
                     if k in v}}
    ok = rc == 0 and v.get("passed") is True
    return ok and full.get("passed") is True and full.get("seconds", 0) >= 4800, r


def check_beside():
    serve = ["cargo", "test", "-q", "-p", "edgeslot-fleet", "--test", "serve", "admin_commands_beside"]
    r = {"serve": g36.cargo_tests("beside", serve)}
    for name in ("the_server_makes_what_a_command_left", "a_sign_in_never_undoes", "a_removed_device_does_not"):
        r[name] = g36.cargo_tests(name, ["cargo", "test", "-q", "-p", "edgeslot-fleet", "--lib", name])
    return all(x["ok"] and x["tests"] == 1 for x in r.values()), r


if __name__ == "__main__":
    g36.check_backup30 = g38.check_backup38  # the stricter check in its place
    g36.main(slow=(("vm_systemd", g36.check_vm_systemd), ("first_user", g38.check_first_user_all),
                   ("power_cut", check_power_cut)),
             more=(("disk_full", check_disk_full), ("many_records", check_many_records),
                   ("long_run", check_long_run), ("beside", check_beside),
                   ("key_handover_oci", g37.check_key_handover_oci), ("tls_load", g38.check_tls_load),
                   ("killed", g38.check_killed)))
