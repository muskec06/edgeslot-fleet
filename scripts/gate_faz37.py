#!/usr/bin/env python3
"""Phase 37 gate (faz-37/03): the first user's path on arm64 too and through
a TLS proxy, key lists in registries; and the phase 36 gate's checks again.
x86_64 container (D-049: no board).

  first_user         scripts/vm_first_user.py on Debian 12 x86_64 and arm64,
                     side by side (qemu TCG, emulated timings): every marked
                     doc block, the fleet part over https with nginx and an
                     own CA, an expired certificate and its renewal
                     (faz-37/00, 01); needs root, debootstrap and both qemu
                     systems, skipped with --quick
  key_handover_oci   edgeslot:scripts/key_handover_check.py --oci from the pinned
                     public source: the handover from a registry:2 namespace
                     (faz-37/02); needs a running docker
  everything else    the phase 36 gate's checks (scripts/gate_faz36.py)

Usage: python3 scripts/gate_faz37.py [--out results/<date>-gate-faz37.json] [--quick] [--only a,b]
x86 numbers only (the VMs' are emulated); board: not measured.
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate_faz36 as g36  # noqa: E402

# The number of checks in the path, so that one dropped from
# vm_first_user.py does not pass unnoticed.
PATH_CHECKS = 24


def check_first_user_both():
    with ThreadPoolExecutor(2) as pool:
        runs = {arch: pool.submit(g36.check_first_user, arch) for arch in ("x86_64", "aarch64")}
        got = {arch: f.result() for arch, f in runs.items()}
    ok = all(passed and r["checks"] == f"{PATH_CHECKS}/{PATH_CHECKS}" for passed, r in got.values())
    return ok, {arch: r for arch, (_, r) in got.items()}


def check_key_handover_oci():
    if subprocess.run(["docker", "info"], capture_output=True).returncode != 0:
        return False, {"skipped": "needs a running docker (registry:2)"}
    return g36.check_key_handover("--oci")


if __name__ == "__main__":
    g36.main(slow=(("vm_systemd", g36.check_vm_systemd), ("first_user", check_first_user_both)),
             more=(("key_handover_oci", check_key_handover_oci),))
