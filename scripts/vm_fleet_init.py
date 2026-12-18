#!/usr/bin/env python3
"""The fleet server under a real systemd, in a full-system VM (faz-35/01).

check.sh tests install_fleet.sh only with --prefix (the container has no
init). Here a Debian 12 VM boots twice:

  boot 1  install_fleet.sh from the release files (the public runtime
          release merged with this repository's, release_fleet.sh
          --runtime-dist): the service is enabled and running, the first
          admin token is printed once
  boot 2  after a reboot the service is active and enabled; the panel,
          /healthz and /api/v1/info (with the build's commit) answer;
          SIGKILL of the server and systemd restarts it; a device installs
          in the same VM with the one command the server serves
          (`curl <server>/install.sh | sh -s -- --fleet ...`), enrolls and
          runs the plugin it is told to; the data-format marker is removed
          and install_fleet.sh run again: the upgrade keeps the data and
          the token, backs the old folder up and marks it again;
          `--uninstall --purge` removes the server, its data and its user

The VM is x86_64 (qemu TCG, no KVM). Timings are emulated, not board or
server numbers. The VM helpers come from the public repository's
scripts/vm_init.py (EDGESLOT_PUBLIC, default ../edgeslot).

Usage: python3 scripts/vm_fleet_init.py [--out results/<file>.json] [--keep]
Needs: root, qemu-system-x86_64, mke2fs, debootstrap and deb.debian.org (the
first run builds and caches a root file system with curl).
"""
import argparse
import functools
import glob
import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUBLIC = os.path.abspath(os.environ.get("EDGESLOT_PUBLIC", os.path.join(ROOT, "..", "edgeslot")))
sys.path.insert(0, os.path.join(PUBLIC, "scripts"))
import vm_init as V  # noqa: E402  (public repository: write, link, run, parse, Quiet, UNIT)

TARGET = "x86_64-unknown-linux-musl"
URL = "http://127.0.0.1:8640"

GUEST = r"""#!/bin/sh
# Runs at every boot (edgeslot-gate.service); the stage survives the reboot.
say() { echo "@@ $*" > /dev/ttyS0; }
running() { grep -qx "$1" /proc/[0-9]*/comm 2>/dev/null; }
pid_of() { for p in /proc/[0-9]*; do [ "$(cat $p/comm 2>/dev/null)" = "$1" ] && { echo ${p#/proc/}; return; }; done; echo 0; }
ms() { awk '{ printf "%d", $1 * 1000 }' /proc/uptime; }
up() { i=0; while ! curl -fsS @URL@/healthz >/dev/null 2>&1 && [ $i -lt 120 ]; do sleep 0.5; i=$((i + 1)); done; }
api() { curl -fsS -H "Authorization: Bearer $(cat /gate/token)" -H 'Content-Type: application/json' "$@"; }
lib=/var/lib/edgeslot-fleet
stage=$(cat /gate/stage 2>/dev/null || echo 1)
if [ "$stage" = 1 ]; then
    say "boot1 pid1=$(cat /proc/1/comm) kernel=$(uname -r)"
    t0=$(ms)
    sh /gate/install_fleet.sh --from /gate/dist --key /gate/rel.pub --public-url @URL@ \
        --repo @REPO@ --repo-key /gate/rel.pub > /gate/install.log 2>&1
    say "install rc=$? ms=$(( $(ms) - t0 )) tokens=$(grep -c '^first admin token' /gate/install.log)"
    sed -n 's/^first admin token (shown once; keep it): //p' /gate/install.log > /gate/token
    sed 's/esf_[0-9a-f]*/esf_.../; s/^/@@ log: /' /gate/install.log > /dev/ttyS0
    say "service1 $(systemctl is-active edgeslot-fleet) $(systemctl is-enabled edgeslot-fleet) user=$(id -u edgeslot-fleet >/dev/null 2>&1 && echo yes || echo no) mode=$(stat -c %a $lib)"
    echo 2 > /gate/stage
    sync
    systemctl reboot
    exit 0
fi
say "boot2 uptime=$(cut -d' ' -f1 /proc/uptime)"
up
say "service2 $(systemctl is-active edgeslot-fleet) $(systemctl is-enabled edgeslot-fleet)"
commit=$(/usr/local/bin/edgeslot-fleet --version | sed -n 's/.*(commit \(.*\))$/\1/p')
say "answers healthz=$(curl -fsS @URL@/healthz >/dev/null && echo yes || echo no) panel=$(curl -fsS @URL@/ | grep -qi '<html' && echo yes || echo no) info=$(api @URL@/api/v1/info | grep -q "\"commit\":\"$commit\"" && echo yes || echo no) commit=$commit"
set -- $(grep VmRSS /proc/$(pid_of edgeslot-fleet)/status); say "rss server=$2"
old=$(pid_of edgeslot-fleet)
kill -9 "$old"
t0=$(ms); i=0
while { new=$(pid_of edgeslot-fleet); [ "$new" = "$old" ] || [ "$new" = 0 ]; } && [ $i -lt 120 ]; do sleep 0.5; i=$((i + 1)); done
up
say "restart old=$old new=$new $(systemctl is-active edgeslot-fleet) ms=$(( $(ms) - t0 )) healthz=$(curl -fsS @URL@/healthz >/dev/null && echo yes || echo no)"

tok=$(api -d '{"name":"vm","labels":{"site":"lab"}}' @URL@/api/v1/enroll-tokens | sed -n 's/.*"token":"\(ese_[0-9a-f]*\)".*/\1/p')
t0=$(ms)
curl -fsSL @URL@/install.sh | sh -s -- --fleet @URL@ --enroll-token "$tok" --name gw-vm --want meter > /gate/device.log 2>&1
say "device rc=$? ms=$(( $(ms) - t0 ))"
sed 's/ese_[0-9a-f]*/ese_.../g; s/^/@@ log: /' /gate/device.log > /dev/ttyS0
i=0; while ! running meter && [ $i -lt 120 ]; do sleep 1; i=$((i + 1)); done
say "devicestate edgeslotd=$(systemctl is-active edgeslotd) agent=$(systemctl is-active edgeslot-agent) meter=$(running meter && echo yes || echo no) listed=$(api @URL@/api/v1/devices | grep -q '"name":"gw-vm"' && echo yes || echo no)"

rm $lib/data-format.json
t0=$(ms)
sh /gate/install_fleet.sh --from /gate/dist --key /gate/rel.pub > /gate/upgrade.log 2>&1
rc=$?
up
say "upgrade rc=$rc ms=$(( $(ms) - t0 )) tokens=$(grep -c '^first admin token' /gate/upgrade.log) $(systemctl is-active edgeslot-fleet) backups=$(ls $lib/upgrade-backups 2>/dev/null | tr '\n' ',') marked=$([ -f $lib/data-format.json ] && echo yes || echo no) token=$(api @URL@/api/v1/info >/dev/null && echo yes || echo no) device=$(api @URL@/api/v1/devices | grep -q '"name":"gw-vm"' && echo yes || echo no) repo=$(grep -c -- '--repo @REPO@' /etc/systemd/system/edgeslot-fleet.service)"
sed 's/^/@@ log: /' /gate/upgrade.log > /dev/ttyS0

sh /gate/install.sh --uninstall --purge > /gate/devuninstall.log 2>&1
sh /gate/install_fleet.sh --uninstall --purge > /gate/uninstall.log 2>&1
say "uninstall rc=$?"
sed 's/^/@@ log: /' /gate/uninstall.log > /dev/ttyS0
say "after $(systemctl is-active edgeslot-fleet) lib=$([ -e $lib ] && echo left || echo gone) unit=$([ -e /etc/systemd/system/edgeslot-fleet.service ] && echo left || echo gone) bin=$([ -e /usr/local/bin/edgeslot-fleet ] && echo left || echo gone) user=$(id -u edgeslot-fleet >/dev/null 2>&1 && echo left || echo gone) server=$(running edgeslot-fleet && echo left || echo gone)"
say "DONE"
systemctl poweroff
"""


def rootfs():
    """Debian 12 minbase with systemd, a kernel and curl (cached)."""
    d = os.path.join(tempfile.gettempdir(), "edgeslot-vm-debian-fleet")
    base = os.path.join(d, "rootfs")
    if not glob.glob(os.path.join(base, "boot", "vmlinuz-*")):
        os.makedirs(d, exist_ok=True)
        shutil.rmtree(base, ignore_errors=True)  # fixed name under the cache folder
        print("vm_fleet_init: building the Debian root file system (debootstrap)", file=sys.stderr)
        V.run(["debootstrap", "--variant=minbase",
               "--include=systemd,systemd-sysv,udev,linux-image-amd64,iproute2,ca-certificates,curl,passwd",
               "bookworm", base, "https://deb.debian.org/debian"])
    return base


def meter(w, es, testee, key, version):
    src = os.path.join(w, f"meter-{version}")
    os.makedirs(src)
    with open(os.path.join(src, "slot.toml"), "w") as f:
        f.write(f'name = "meter"\nversion = "{version}"\nexec = "meter"\nargs = ["sleep"]\n\n'
                '[health]\nstable_seconds = 2\n')
    out = src + ".slot"
    V.run([es, "pack", src, "-o", out, "--bin", testee, "--sign", key])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    # Host tools and the test plugin from the pinned runtime.
    V.run(["cargo", "build", "-q", "--release", "-p", "edgeslotd", "-p", "edgeslot-tool",
           "--bin", "edgeslotd", "--bin", "edgeslot"], cwd=ROOT)
    V.run(["cargo", "build", "-q", "--release", "--target", TARGET, "-p", "edgeslotd",
           "--bin", "edgeslot-testee"], cwd=ROOT)
    es, tool = (os.path.join(ROOT, "target/release", b) for b in ("edgeslotd", "edgeslot"))
    testee = os.path.join(ROOT, "target", TARGET, "release/edgeslot-testee")
    base = rootfs()
    w = tempfile.mkdtemp(prefix="es-vmfleet-")
    lines, qemu, total, boot1_seen = [], None, 0.0, None
    try:
        V.run([es, "keygen", os.path.join(w, "rel")])
        key = os.path.join(w, "rel.key")
        rt, dist = os.path.join(w, "rt"), os.path.join(w, "dist")
        V.run(["bash", "scripts/release.sh", "--key", key, "--out", rt, "--targets", TARGET], cwd=PUBLIC)
        V.run(["bash", "scripts/release_fleet.sh", "--key", key, "--out", dist, "--targets", TARGET,
               "--runtime-dist", rt], cwd=ROOT)
        repo = os.path.join(w, "repo")
        V.run([tool, "repo", "add", repo, meter(w, es, testee, key, "1.0.0"), "--sign", key])
        srv = http.server.ThreadingHTTPServer(("0.0.0.0", 0), functools.partial(V.Quiet, directory=repo))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        port = srv.server_address[1]

        guest = os.path.join(w, "root")
        V.run(["cp", "-al", base, guest])
        V.write(guest, "/etc/hostname", "edgeslot-fleet-vm\n")
        V.write(guest, "/etc/systemd/network/10-wired.network", "[Match]\nName=en* eth*\n\n[Network]\nDHCP=yes\n")
        wants = "/etc/systemd/system/multi-user.target.wants"
        V.link(guest, f"{wants}/systemd-networkd.service", "/lib/systemd/system/systemd-networkd.service")
        V.link(guest, "/etc/systemd/system/network-online.target.wants/systemd-networkd-wait-online.service",
               "/lib/systemd/system/systemd-networkd-wait-online.service")
        V.write(guest, "/etc/systemd/system/edgeslot-gate.service",
                V.UNIT.replace("scripts/vm_init.py", "scripts/vm_fleet_init.py"))
        V.link(guest, f"{wants}/edgeslot-gate.service", "/etc/systemd/system/edgeslot-gate.service")
        V.write(guest, "/gate/guest.sh",
                GUEST.replace("@URL@", URL).replace("@REPO@", f"http://10.0.2.2:{port}"), 0o755)
        shutil.copytree(dist, os.path.join(guest, "gate", "dist"))
        shutil.copy(os.path.join(ROOT, "scripts", "install_fleet.sh"), os.path.join(guest, "gate", "install_fleet.sh"))
        shutil.copy(os.path.join(PUBLIC, "scripts", "install.sh"), os.path.join(guest, "gate", "install.sh"))
        shutil.copy(os.path.join(w, "rel.pub"), os.path.join(guest, "gate", "rel.pub"))
        img = os.path.join(w, "disk.img")
        V.run(["mke2fs", "-q", "-t", "ext4", "-d", guest, img, "2G"])
        kernel = sorted(glob.glob(os.path.join(base, "boot", "vmlinuz-*")))[-1]
        initrd = sorted(glob.glob(os.path.join(base, "boot", "initrd.img-*")))[-1]

        t0 = time.monotonic()
        qemu = subprocess.Popen(
            ["qemu-system-x86_64", "-accel", "tcg,thread=multi", "-cpu", "max", "-smp", "2", "-m", "1024",
             "-nographic", "-kernel", kernel, "-initrd", initrd,
             "-append", "root=/dev/vda rw console=ttyS0 quiet",
             "-drive", f"file={img},format=raw,if=virtio",
             "-netdev", "user,id=n0", "-device", "virtio-net-pci,netdev=n0"],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True, errors="replace")
        for ln in qemu.stdout:
            ln = ln.strip().replace("\r", "")
            if "@@ " in ln:
                ln = ln[ln.index("@@ "):]
                lines.append(ln)
                print(ln, file=sys.stderr)
                if ln.startswith("@@ boot1") and boot1_seen is None:
                    boot1_seen = time.monotonic() - t0
            if time.monotonic() - t0 > 2400:
                print("vm_fleet_init: timed out", file=sys.stderr)
                break
        if qemu.poll() is None:
            qemu.kill()
        qemu.wait(60)
        total = time.monotonic() - t0
        srv.shutdown()
    finally:
        if qemu and qemu.poll() is None:
            qemu.kill()
        if a.keep:
            print(f"vm_fleet_init: kept {w}", file=sys.stderr)
        else:
            shutil.rmtree(w, ignore_errors=True)  # our own mkdtemp folder
    at = V.parse(lines)

    def g(k, f, d=None):
        return at.get(k, {}).get(f, d)

    s1, s2 = at.get("service1", {}), at.get("service2", {})
    checks = {
        "pid1_is_systemd": g("boot1", "pid1") == "systemd",
        "install_ok": g("install", "rc") == "0",
        "first_token_once": g("install", "tokens") == "1",
        "service_running_after_install": s1.get("active") is True and s1.get("enabled") is True,
        "system_user_and_private_data": g("service1", "user") == "yes" and g("service1", "mode") == "700",
        "service_after_reboot": s2.get("active") is True and s2.get("enabled") is True,
        "panel_healthz_info_answer": all(g("answers", k) == "yes" for k in ("healthz", "panel", "info")),
        "systemd_restarts_after_sigkill": g("restart", "active") is True and g("restart", "healthz") == "yes"
        and g("restart", "old") not in (None, g("restart", "new")) and g("restart", "new") != "0",
        "device_installs_from_server": g("device", "rc") == "0",
        "device_enrolled_and_running": g("devicestate", "listed") == "yes" and g("devicestate", "meter") == "yes"
        and g("devicestate", "edgeslotd") == "active" and g("devicestate", "agent") == "active",
        "upgrade_keeps_data_and_token": g("upgrade", "rc") == "0" and g("upgrade", "tokens") == "0"
        and g("upgrade", "token") == "yes" and g("upgrade", "device") == "yes" and g("upgrade", "active") is True,
        "upgrade_backs_up_unmarked_folder": sum(n.endswith(".esfb") for n in str(g("upgrade", "backups", "")).split(",")) == 1 and g("upgrade", "marked") == "yes",
        "upgrade_keeps_unit_settings": g("upgrade", "repo") == "1",
        "uninstall_purge_clean": g("uninstall", "rc") == "0" and all(
            g("after", k) == "gone" for k in ("lib", "unit", "bin", "user", "server")),
        "done": "DONE" in at,
    }
    res = {"step": "faz-35/01-systemd-ile-sunucu",
           "distro": "Debian 12 (systemd)",
           "machine": "qemu-system-x86_64 TCG (emulated, no KVM) on an x86_64 container; board: ölçülmedi",
           "kernel": g("boot1", "kernel"),
           "commit": g("answers", "commit"),
           "seconds": {"to_first_boot_script": round(boot1_seen, 1) if boot1_seen else None, "total": round(total, 1)},
           "emulated_ms": {k: int(g(k, "ms", 0) or 0) for k in ("install", "restart", "device", "upgrade")},
           "rss_kb_server_after_reboot": g("rss", "server"),
           "upgrade_backups": [n for n in str(g("upgrade", "backups", "")).split(",") if n],
           "checks": checks, "passed": all(checks.values()),
           "console": [ln for ln in lines if not ln.startswith("@@ log:")]}
    text = json.dumps(res, indent=2, ensure_ascii=False)
    print(text)
    if a.out:
        with open(a.out, "w") as f:
            f.write(text + "\n")
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
