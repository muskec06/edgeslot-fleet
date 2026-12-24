#!/usr/bin/env python3
"""Phase 40 gate (faz-40/03): connections and clocks go wrong, a device runs
out of disk or memory, the server's disk stalls; and the phase 39 gate's
checks again. x86_64 container (D-049: no board).

  net_faults    scripts/net_faults.py: the real agent and server with a slow, cut
                or silent network and wrong clocks; the fleet back at once (faz-40/00)
  bad_disk      scripts/bad_disk.py: no inodes, gone read-only, on both sides (01)
  device_alerts rules for a device's disk and memory open and close (01)
  slow_fsync    scripts/slow_fsync.py: every fsync takes 200 ms, 10 000 devices:
                the longest heartbeat under 50 ms, nothing confirmed lost (02)
  journal_units a change is found again after a crash at any moment; a worker
                that waits for the disk is replaced (02)
  everything else  the phase 39 gate's checks (scripts/gate_faz39.py)

Usage: python3 scripts/gate_faz40.py [--out results/<date>-gate-faz40.json] [--quick] [--only a,b]
Needs what gate_faz39.py needs, root and libfaketime.
x86 numbers only (the VMs' are emulated); board: not measured.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate_faz36 as g36  # noqa: E402
import gate_faz37 as g37  # noqa: E402
import gate_faz38 as g38  # noqa: E402
import gate_faz39 as g39  # noqa: E402


def measured(name, *args, keys=()):
    rc, v = g39.script(name, *args)
    r = {"rc": rc, "passed": v.get("passed"), **{k: v[k] for k in (*keys, "tail") if k in v}}
    return rc == 0 and bool(v.get("passed")), r


def check_net_faults():
    return measured("net_faults")


def check_bad_disk():
    return measured("bad_disk")


def check_slow_fsync():
    args = ("--devices", "1000", "--seconds", "4") if g39.QUICK else ()
    return measured("slow_fsync", *args, keys=("devices", "limit_ms", "longest_heartbeat_ms", "wrong"))


def units(*names):
    r = {n: g36.cargo_tests(n, ["cargo", "test", "-q", "-p", "edgeslot-fleet", "--lib", n]) for n in names}
    return all(x["ok"] and x["tests"] >= 1 for x in r.values()), r


def check_device_alerts():
    return units("alerts::")


def check_journal_units():
    return units("the_journal_has_what", "a_change_to_many_is_whole", "a_reload_keeps_what",
                 "a_worker_waiting_for_the_disk", "a_change_is_settled")


if __name__ == "__main__":
    g36.check_backup30 = g38.check_backup38  # the stricter check in its place
    g36.main(slow=(("vm_systemd", g36.check_vm_systemd), ("first_user", g38.check_first_user_all),
                   ("power_cut", g39.check_power_cut)),
             more=(("net_faults", check_net_faults), ("bad_disk", check_bad_disk),
                   ("slow_fsync", check_slow_fsync), ("device_alerts", check_device_alerts),
                   ("journal_units", check_journal_units),
                   ("disk_full", g39.check_disk_full), ("many_records", g39.check_many_records),
                   ("long_run", g39.check_long_run), ("beside", g39.check_beside),
                   ("key_handover_oci", g37.check_key_handover_oci), ("tls_load", g38.check_tls_load),
                   ("killed", g38.check_killed)))
