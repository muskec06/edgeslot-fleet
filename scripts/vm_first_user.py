#!/usr/bin/env python3
"""A first user's path on a fresh machine, from the docs only (faz-36/01).

A Debian 12 VM (systemd, an ordinary user with sudo) runs the shell blocks
the docs mark with `<!-- vm-check NAME -->`, taken from the files rather
than copied by hand:

  install       edgeslot:README.md   install.sh from a release URL, --with-examples
  example       edgeslot:README.md   simulator + MQTT broker: three readings arrive
  fleet-server  docs/FLEET.md        install_fleet.sh from a release URL
  fleet-ca, fleet-cert, fleet-tls, fleet-device-ca
                docs/FLEET.md        nginx with a certificate of an own CA (faz-37/01)
  fleet-device  docs/FLEET.md        a device joins with the panel's command, over https

Only the variable lines of a block are changed (RELEASE=, FLEET=, REPO=,
NAME=, TOKEN=, SERVER_KEY=): the release URLs point at release folders the host
builds and serves (release.sh and release_fleet.sh with a throwaway key
named edgeslot-release), the fleet server is the one installed in the same
VM (https://fleet.example, a name in its /etc/hosts), and the enrollment token and server key come from the API call behind
the panel's Enrollment page. Between the standalone install and the fleet
part the VM runs `install.sh --uninstall --purge`.

The VM has no internet: the packages the blocks install with apt
(mosquitto, mosquitto-clients, nginx) are in the root file system already, so
`apt-get install` only finds them installed. The VM is x86_64 or, with
--arch aarch64 or armv7, Debian arm64 or armhf on qemu's `virt` machine
(faz-37/00, 38/00); all are
qemu TCG without KVM: timings are emulated, not board numbers.

Usage: python3 scripts/vm_first_user.py [--arch x86_64|aarch64|armv7] [--out results/<file>.json] [--keep]
Needs: root, qemu-system-<arch>, mke2fs, debootstrap and deb.debian.org (the
first run builds and caches a root file system; for ARM its programs
run under a static qemu-user, see binfmt; about half an hour).
"""
import argparse
import functools
import glob
import http.server
import json
import os
import re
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

ARCHS = {
    "x86_64": {"target": "x86_64-unknown-linux-musl", "deb": "amd64", "console": "ttyS0",
               "cache": "edgeslot-vm-debian-first",
               "qemu": ["qemu-system-x86_64", "-accel", "tcg,thread=multi", "-cpu", "max"]},
    "aarch64": {"target": "aarch64-unknown-linux-musl", "deb": "arm64", "console": "ttyAMA0",
                "cache": "edgeslot-vm-debian-first-arm64",
                "qemu": ["qemu-system-aarch64", "-M", "virt", "-accel", "tcg,thread=multi", "-cpu", "cortex-a53"],
                # ELF class and machine (little endian), for binfmt_misc.
                "elf": (2, 0xb7)},
    # 32 bit: Debian's armhf, the multiplatform kernel, a core of the BeagleBone's
    # generation; without LPAE the kernel sees no devices above 4 GB.
    "armv7": {"target": "armv7-unknown-linux-musleabihf", "deb": "armhf", "console": "ttyAMA0",
              "kernel": "armmp", "cache": "edgeslot-vm-debian-first-armhf",
              "qemu": ["qemu-system-arm", "-M", "virt,highmem=off", "-accel", "tcg,thread=multi",
                       "-cpu", "cortex-a7"],
              "elf": (1, 0x28)},
}
NAME = "fleet.example"
FLEET = f"https://{NAME}"
MARK = re.compile(r"^<!-- vm-check ([a-z-]+) -->$")
VARS = re.compile(r"^(RELEASE|FLEET|REPO|NAME|TOKEN|SERVER_KEY)=")
BLOCKS = {"install": "README.md", "example": "README.md",
          "fleet-server": "docs/FLEET.md", "fleet-ca": "docs/FLEET.md", "fleet-cert": "docs/FLEET.md",
          "fleet-tls": "docs/FLEET.md", "fleet-device-ca": "docs/FLEET.md", "fleet-device": "docs/FLEET.md"}

GUEST = r"""#!/bin/sh
# Runs once at boot (edgeslot-gate.service) as root; the blocks run as `edge`.
say() { echo "@@ $*" > /dev/ttyS0; }
running() { grep -qx "$1" /proc/[0-9]*/comm 2>/dev/null; }
ms() { awk '{ printf "%d", $1 * 1000 }' /proc/uptime; }
log() { sed 's/es[ef]_[0-9a-f]*/es?_.../g; s/^/@@ log: /' "$1" > /dev/ttyS0; }
block() {  # name, timeout: run /gate/<name>.sh as edge in its home
    t0=$(ms)
    timeout "$2" su - edge -c "cd ~ && sh -e /gate/$1.sh" > /gate/$1.log 2>&1
    rc=$?
    echo "$rc $(( $(ms) - t0 ))"
}
say "boot pid1=$(cat /proc/1/comm) kernel=$(uname -r)"
useradd -m -s /bin/sh edge
cp /gate/repo.pub /home/edge/repo.pub && chown edge /home/edge/repo.pub
i=0; while ! curl -fsS @HOST@/ >/dev/null 2>&1 && [ $i -lt 120 ]; do sleep 0.5; i=$((i + 1)); done
say "net host=$(curl -fsS @HOST@/ >/dev/null 2>&1 && echo yes || echo no) sudo=$(su - edge -c 'sudo -n true' >/dev/null 2>&1 && echo yes || echo no) mosquitto=$(systemctl is-active mosquitto)"

set -- $(block install 900); say "install rc=$1 ms=$2"; log /gate/install.log
i=0; while ! { running modbus-reader && running mqtt-bridge; } && [ $i -lt 60 ]; do sleep 1; i=$((i + 1)); done
say "installed edgeslotd=$(systemctl is-active edgeslotd) enabled=$(systemctl is-enabled edgeslotd) meter=$(running modbus-reader && echo yes || echo no) uplink=$(running mqtt-bridge && echo yes || echo no) sim=$([ -x /usr/local/bin/modbus-sim ] && echo yes || echo no)"

set -- $(block example 300); say "example rc=$1 ms=$2 readings=$(grep -c '^{.*"value"' /gate/example.log)"
log /gate/example.log
pkill -x modbus-sim

sh /home/edge/install.sh --uninstall --purge > /gate/uninstall.log 2>&1
say "uninstall rc=$? edgeslotd=$(systemctl is-active edgeslotd) lib=$([ -e /var/lib/edgeslot ] && echo left || echo gone)"

set -- $(block fleet-server 900); say "server rc=$1 ms=$2 active=$(systemctl is-active edgeslot-fleet) tokens=$(grep -c '^first admin token' /gate/fleet-server.log)"
log /gate/fleet-server.log
admin=$(sed -n 's/^first admin token (shown once; keep it): //p' /gate/fleet-server.log)

# TLS in front: own CA, certificate, nginx, and the CA on the "device".
served() { echo | openssl s_client -connect @NAME@:443 -servername @NAME@ 2>/dev/null | openssl x509 -noout -serial 2>/dev/null; }
for b in fleet-ca fleet-cert fleet-tls; do set -- $(block $b 300); say "$b rc=$1 ms=$2"; log /gate/$b.log; done
i=0; while [ -z "$(served)" ] && [ $i -lt 60 ]; do sleep 0.5; i=$((i + 1)); done
curl -sS @FLEET@/healthz >/gate/untrusted.log 2>&1; before=$?
set -- $(block fleet-device-ca 300); say "fleet-device-ca rc=$1 ms=$2 curl_before=$before"; log /gate/fleet-device-ca.log
i=0; while ! curl -fsS @FLEET@/healthz >/dev/null 2>&1 && [ $i -lt 120 ]; do sleep 0.5; i=$((i + 1)); done
api() { curl -fsS -H "Authorization: Bearer $admin" -H 'Content-Type: application/json' "$@"; }
say "panel healthz=$(curl -fsS @FLEET@/healthz >/dev/null && echo yes || echo no) signin=$(api @FLEET@/api/v1/info >/dev/null && echo yes || echo no)"

say "tls redirect=$(curl -s -o /dev/null -w '%{http_code}:%{redirect_url}' http://@NAME@/healthz) cookie=$(curl -sS -D - -o /dev/null -H 'Content-Type: application/json' -d "{\"token\":\"$admin\"}" @FLEET@/api/v1/session | grep -i '^set-cookie:' | grep -q '; Secure' && echo secure || echo plain) direct=$(curl -s -m 5 -o /dev/null http://@NAME@:8640/healthz && echo open || echo closed)"

# What the Enrollment page does when the user adds a token.
answer=$(api -d '{"name":"first","labels":{}}' @FLEET@/api/v1/enroll-tokens)
token=$(echo "$answer" | sed -n 's/.*"token":"\(ese_[0-9a-f]*\)".*/\1/p')
key=$(echo "$answer" | sed -n 's/.*"server_key":"\([0-9a-f]*\)".*/\1/p')
say "enroll token=$([ -n "$token" ] && echo yes || echo no) server_key=$([ -n "$key" ] && echo yes || echo no)"
sed -i "s|^TOKEN=.*|TOKEN=$token|; s|^SERVER_KEY=.*|SERVER_KEY=$key|" /gate/fleet-device.sh

set -- $(block fleet-device 900); say "device rc=$1 ms=$2"; log /gate/fleet-device.log
say "devicestate edgeslotd=$(systemctl is-active edgeslotd) agent=$(systemctl is-active edgeslot-agent) listed=$(api @FLEET@/api/v1/devices | grep -q '"name":"gw-01"' && echo yes || echo no)"
say "agentlog url=$(grep -q -- '--fleet @FLEET@' /etc/systemd/system/edgeslot-agent.service && echo https || echo other) plain_http=$( (journalctl -u edgeslot-agent --no-pager; cat /gate/fleet-device.log) | grep -c 'is plain http')"

# The certificate runs out (the block's files signed again for 0 days), then
# is renewed with the block and a reload; nobody touches the device then. It
# comes back at its next round: every 30 s here rather than 300 s, to wait less.
sed -i 's/--every 300/--every 30/' /etc/systemd/system/edgeslot-agent.service; systemctl daemon-reload
seen() { curl -fsSk -H "Authorization: Bearer $admin" @FLEET@/api/v1/devices | sed -n 's/.*"last_seen":\([0-9]*\).*/\1/p'; }
swap() {  # reload nginx and wait until it serves another certificate
    old=$(served); "$@"; rc=$?; systemctl reload nginx
    i=0; while [ "$(served)" = "$old" ] && [ $i -lt 60 ]; do sleep 0.5; i=$((i + 1)); done
    [ "$(served)" != "$old" ]
}
expire() {
    (cd /home/edge && openssl x509 -req -in fleet.csr -CA fleet-ca.crt -CAkey fleet-ca.key -CAcreateserial \
        -days 0 -extfile fleet.ext -out /etc/nginx/tls/fleet.crt) >/dev/null 2>&1
}
renew() { set -- $(block fleet-cert 300); return "$1"; }
# The server's own watch of it (faz-38/01): restarted, because it reads a good
# certificate once a day; an expired one every minute, so the renewal needs nothing.
direct() { curl -fsS -H "Authorization: Bearer $admin" "http://127.0.0.1:8640$1"; }
stage() { direct /api/v1/info | sed -n 's/.*"tls":{[^}]*"stage":\([0-9]\).*/\1/p'; }
firing() { direct /metrics | sed -n 's/^edgeslot_fleet_alerts_open //p'; }
i=0; while [ -z "$(stage)" ] && [ $i -lt 30 ]; do sleep 1; i=$((i + 1)); done
end=$(direct /metrics | sed -n 's/^edgeslot_fleet_tls_certificate_expiry_seconds //p')
say "watch stage=$(stage) alerts=$(firing) days=$(( (${end:-0} - $(date +%s)) / 86400 ))"
swap expire; systemctl restart edgeslot-fleet; sleep 3; curl -sS @FLEET@/healthz >/gate/expired.log 2>&1; code=$?
systemctl restart edgeslot-agent; sleep 20
say "expired every=$(grep -o -- '--every [0-9]*' /etc/systemd/system/edgeslot-agent.service | cut -d' ' -f2) curl=$code named=$(grep -q 'expired' /gate/expired.log && echo yes || echo no) edgeslotd=$(systemctl is-active edgeslotd) agent=$(systemctl is-active edgeslot-agent) quiet_s=$(( $(date +%s) - $(seen) ))"
i=0; while [ "$(firing)" != 1 ] && [ $i -lt 60 ]; do sleep 1; i=$((i + 1)); done
say "alarm stage=$(stage) alerts=$(firing) kind=$(direct /api/v1/alerts | grep -o '"kind":"tls.expiring"' | head -1 | cut -d'"' -f4)"
swap renew && changed=yes || changed=no
t=$(date +%s); t0=$(ms)
i=0; while [ "$(seen)" -lt "$t" ] 2>/dev/null && [ $i -lt 180 ]; do sleep 1; i=$((i + 1)); done
s=$(seen)
say "renew rc=$rc changed=$changed reported=$([ "${s:-0}" -ge "$t" ] && echo yes || echo no) back_ms=$(( $(ms) - t0 ))"
i=0; while [ "$(firing)" != 0 ] && [ $i -lt 120 ]; do sleep 1; i=$((i + 1)); done
say "calm stage=$(stage) alerts=$(firing) after_ms=$(( $(ms) - t0 ))"
journalctl -u edgeslot-agent --no-pager > /gate/agent.log; log /gate/agent.log
say "DONE"
systemctl poweroff
"""


def blocks():
    """The marked shell blocks: {name: [lines]}; each name exactly once."""
    out = {}
    for name, rel in BLOCKS.items():
        base = PUBLIC if rel == "README.md" else ROOT
        lines = open(os.path.join(base, rel), encoding="utf-8").read().splitlines()
        found = []
        for i, ln in enumerate(lines):
            m = MARK.match(ln.strip())
            if m and m.group(1) == name:
                if not lines[i + 1].startswith("```"):
                    sys.exit(f"vm_first_user: {rel}: no code block after the {name} mark")
                end = lines.index("```", i + 2)
                found.append(lines[i + 2:end])
        if len(found) != 1:
            sys.exit(f"vm_first_user: {rel}: {len(found)} blocks marked {name}, want 1")
        out[name] = found[0]
    return out


def fill(lines, values):
    """Change the variable lines only; nothing else may point outside the VM."""
    got = []
    for ln in lines:
        m = VARS.match(ln)
        if m:
            if m.group(1) not in values:
                sys.exit(f"vm_first_user: no value for {m.group(1)}")
            ln = f"{m.group(1)}={values[m.group(1)]}"
        got.append(ln)
    text = "\n".join(got) + "\n"
    for ln in got:
        # The server's own loopback address and the shell's or nginx's variables are inside.
        if not VARS.match(ln) and re.search(r"https?://(?!127\.0\.0\.1:|\\?\$)", ln):
            sys.exit(f"vm_first_user: a block line names a URL of its own: {ln}")
    return text


def binfmt(name, arch, d):
    """debootstrap runs the root's ARM programs: a static qemu-user,
    registered with F (the kernel keeps it open, so it works in a chroot).
    The package is downloaded by apt and unpacked in the cache, not
    installed. Returns the entry: ours only while the root is built."""
    bf = "/proc/sys/fs/binfmt_misc"
    if not os.path.exists(f"{bf}/register"):
        V.run(["mount", "-t", "binfmt_misc", "binfmt_misc", bf])
    entry = f"{bf}/edgeslot-{name}"
    if os.path.exists(entry):
        with open(entry, "w") as f:
            f.write("-1")
    qemu = os.path.join(d, "qemu", f"usr/bin/qemu-{'arm' if name == 'armv7' else name}-static")
    if not os.path.exists(qemu):
        V.run(["apt-get", "download", "-q", "qemu-user-static"], cwd=d)
        V.run(["dpkg-deb", "-x", glob.glob(os.path.join(d, "qemu-user-static_*.deb"))[0], os.path.join(d, "qemu")])
    bits, machine = arch["elf"]
    magic = rf"\x7fELF\x0{bits}\x01\x01" + r"\x00" * 9 + rf"\x02\x00\x{machine:02x}\x00"
    mask = r"\xff" * 7 + r"\x00" + r"\xff" * 8 + r"\xfe\xff\xff\xff"
    with open(f"{bf}/register", "w") as f:
        f.write(f":edgeslot-{name}:M::{magic}:{mask}:{qemu}:F")
    return entry


def rootfs(name, arch):
    """Debian 12 minbase with systemd, a kernel, sudo and what the blocks install (cached)."""
    d = os.path.join(tempfile.gettempdir(), arch["cache"])
    base = os.path.join(d, "rootfs")
    # A root cached before nginx was in the list is built again.
    if not glob.glob(os.path.join(base, "boot", "initrd.img-*")) or not os.path.exists(f"{base}/usr/sbin/nginx"):
        os.makedirs(d, exist_ok=True)
        if any(ln.split()[1].startswith(base + "/") for ln in open("/proc/mounts")):
            sys.exit(f"vm_first_user: an interrupted debootstrap left mounts under {base}; unmount them first")
        shutil.rmtree(base, ignore_errors=True)  # fixed name under the cache folder
        print("vm_first_user: building the Debian root file system (debootstrap)", file=sys.stderr)
        include = ("--include=systemd,systemd-sysv,udev,linux-image-" + arch.get("kernel", arch["deb"])
                   + ",iproute2,ca-certificates,curl,passwd,sudo,procps,mosquitto,mosquitto-clients,openssl,nginx")
        entry = binfmt(name, arch, d) if "elf" in arch else None
        try:
            V.run(["debootstrap", f"--arch={arch['deb']}", "--variant=minbase", include,
                   "bookworm", base, "https://deb.debian.org/debian"])
        finally:
            if entry:
                with open(entry, "w") as f:
                    f.write("-1")
    return base


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arch", choices=sorted(ARCHS), default="x86_64")
    ap.add_argument("--out")
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    marked = blocks()
    arch = ARCHS[a.arch]
    target, console = arch["target"], arch["console"]
    V.run(["cargo", "build", "-q", "--release", "-p", "edgeslotd", "-p", "edgeslot-tool",
           "--bin", "edgeslotd", "--bin", "edgeslot"], cwd=ROOT)
    V.run(["cargo", "build", "-q", "--release", "--target", target, "-p", "edgeslotd",
           "--bin", "edgeslot-testee"], cwd=ROOT)
    es, tool = (os.path.join(ROOT, "target/release", b) for b in ("edgeslotd", "edgeslot"))
    testee = os.path.join(ROOT, "target", target, "release/edgeslot-testee")
    base = rootfs(a.arch, arch)
    w = tempfile.mkdtemp(prefix="es-vmfirst-")
    lines, qemu, total, boot_seen = [], None, 0.0, None
    try:
        keys = os.path.join(w, "keys")
        os.makedirs(keys)
        V.run([es, "keygen", os.path.join(keys, "edgeslot-release")])
        V.run([es, "keygen", os.path.join(keys, "repo")])
        key = os.path.join(keys, "edgeslot-release.key")
        web = os.path.join(w, "web")
        rel, fleet, repo = (os.path.join(web, n) for n in ("rel", "fleet", "repo"))
        V.run(["bash", "scripts/release.sh", "--key", key, "--out", rel, "--targets", target], cwd=PUBLIC)
        V.run(["bash", "scripts/release_fleet.sh", "--key", key, "--out", fleet, "--targets", target,
               "--runtime-dist", rel], cwd=ROOT)
        V.run([tool, "repo", "add", repo, V.meter(w, es, testee, os.path.join(keys, "repo.key"), "1.0.0"),
               "--sign", os.path.join(keys, "repo.key")])
        srv = http.server.ThreadingHTTPServer(("0.0.0.0", 0), functools.partial(V.Quiet, directory=web))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        host = f"http://10.0.2.2:{srv.server_address[1]}"

        guest = os.path.join(w, "root")
        V.run(["cp", "-al", base, guest])
        V.write(guest, "/etc/hostname", "edgeslot-first-vm\n")
        # As the Debian installer writes it (debootstrap leaves none): `localhost`
        # is what mosquitto_sub connects to by default.
        V.write(guest, "/etc/hosts", "127.0.0.1\tlocalhost\n127.0.1.1\tedgeslot-first-vm\n"
                "::1\tlocalhost ip6-localhost ip6-loopback\n"
                f"10.0.2.15\t{NAME}\n")  # the VM's own address on qemu's user network
        V.write(guest, "/etc/systemd/network/10-wired.network", "[Match]\nName=en* eth*\n\n[Network]\nDHCP=yes\n")
        wants = "/etc/systemd/system/multi-user.target.wants"
        V.link(guest, f"{wants}/systemd-networkd.service", "/lib/systemd/system/systemd-networkd.service")
        V.link(guest, "/etc/systemd/system/network-online.target.wants/systemd-networkd-wait-online.service",
               "/lib/systemd/system/systemd-networkd-wait-online.service")
        V.write(guest, "/etc/systemd/system/edgeslot-gate.service",
                V.UNIT.replace("scripts/vm_init.py", "scripts/vm_first_user.py"))
        V.link(guest, f"{wants}/edgeslot-gate.service", "/etc/systemd/system/edgeslot-gate.service")
        V.write(guest, "/etc/sudoers.d/edge", "edge ALL=(ALL) NOPASSWD: ALL\n", 0o440)
        V.write(guest, "/gate/guest.sh", GUEST.replace("@HOST@", host).replace("@FLEET@", FLEET)
                .replace("@NAME@", NAME)
                .replace("/dev/ttyS0", f"/dev/{console}"), 0o755)
        values = {"install": {"RELEASE": f"{host}/rel"}, "example": {},
                  "fleet-server": {"RELEASE": f"{host}/fleet", "FLEET": FLEET, "REPO": f"{host}/repo/"},
                  "fleet-ca": {}, "fleet-cert": {"NAME": NAME}, "fleet-tls": {"NAME": NAME}, "fleet-device-ca": {},
                  "fleet-device": {"FLEET": FLEET, "TOKEN": "", "SERVER_KEY": ""}}
        for name, body in marked.items():
            V.write(guest, f"/gate/{name}.sh", fill(body, values[name]), 0o644)
        shutil.copy(os.path.join(keys, "repo.pub"), os.path.join(guest, "gate", "repo.pub"))
        img = os.path.join(w, "disk.img")
        V.run(["mke2fs", "-q", "-t", "ext4", "-d", guest, img, "3G"])
        kernel = sorted(glob.glob(os.path.join(base, "boot", "vmlinuz-*")))[-1]
        initrd = sorted(glob.glob(os.path.join(base, "boot", "initrd.img-*")))[-1]

        t0 = time.monotonic()
        qemu = subprocess.Popen(
            [*arch["qemu"], "-smp", "2", "-m", "1024",
             "-nographic", "-kernel", kernel, "-initrd", initrd,
             "-append", f"root=/dev/vda rw console={console} quiet",
             "-drive", f"file={img},format=raw,if=virtio",
             "-netdev", "user,id=n0", "-device", "virtio-net-pci,netdev=n0"],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True, errors="replace")
        for ln in qemu.stdout:
            ln = ln.strip().replace("\r", "")
            if "@@ " in ln:
                ln = ln[ln.index("@@ "):]
                lines.append(ln)
                print(ln, file=sys.stderr)
                if ln.startswith("@@ boot") and boot_seen is None:
                    boot_seen = time.monotonic() - t0
            if time.monotonic() - t0 > 3000:
                print("vm_first_user: timed out", file=sys.stderr)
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
            print(f"vm_first_user: kept {w}", file=sys.stderr)
        else:
            shutil.rmtree(w, ignore_errors=True)  # our own mkdtemp folder
    at = V.parse(lines)

    def g(k, f, d=None):
        return at.get(k, {}).get(f, d)

    checks = {
        "pid1_is_systemd": g("boot", "pid1") == "systemd",
        "user_has_sudo_and_host": g("net", "sudo") == "yes" and g("net", "host") == "yes",
        "install_block_ok": g("install", "rc") == "0",
        "runtime_service_running": g("installed", "edgeslotd") == "active" and g("installed", "enabled") == "enabled",
        "examples_running": all(g("installed", k) == "yes" for k in ("meter", "uplink", "sim")),
        "example_block_three_readings": g("example", "rc") == "0" and g("example", "readings") == "3",
        "uninstall_clean": g("uninstall", "rc") == "0" and g("uninstall", "lib") == "gone",
        "fleet_server_block_ok": g("server", "rc") == "0" and g("server", "active") == "active"
        and g("server", "tokens") == "1",
        "panel_answers_admin_token": g("panel", "healthz") == "yes" and g("panel", "signin") == "yes",
        "tls_blocks_ok": all(g(b, "rc") == "0" for b in ("fleet-ca", "fleet-cert", "fleet-tls", "fleet-device-ca")),
        "unknown_ca_refused": g("fleet-device-ca", "curl_before") == "60",
        "http_redirects_to_https": g("tls", "redirect") == f"301:{FLEET}/healthz",
        "session_cookie_secure": g("tls", "cookie") == "secure",
        "server_only_behind_proxy": g("tls", "direct") == "closed",
        "enrollment_token_and_key": g("enroll", "token") == "yes" and g("enroll", "server_key") == "yes",
        "fleet_device_block_ok": g("device", "rc") == "0",
        "device_enrolled": g("devicestate", "listed") == "yes" and g("devicestate", "edgeslotd") == "active"
        and g("devicestate", "agent") == "active",
        "agent_on_https_without_warning": g("agentlog", "url") == "https" and g("agentlog", "plain_http") == "0",
        "expired_refused_device_keeps_running": g("expired", "curl") == "60" and g("expired", "named") == "yes"
        and g("expired", "edgeslotd") == "active" and g("expired", "agent") == "active"
        and g("expired", "every") == "30" and int(g("expired", "quiet_s", 0)) >= 20,
        "renewed_certificate_device_reports": g("renew", "rc") == "0" and g("renew", "changed") == "yes"
        and g("renew", "reported") == "yes",
        "good_certificate_watched_quietly": g("watch", "stage") == "0" and g("watch", "alerts") == "0"
        and g("watch", "days") in ("89", "90"),
        "expired_certificate_opens_an_alert": g("alarm", "stage") == "3" and g("alarm", "alerts") == "1"
        and g("alarm", "kind") == "tls.expiring",
        "renewal_closes_the_alert": g("calm", "stage") == "0" and g("calm", "alerts") == "0",
        "done": "DONE" in at,
    }
    res = {"step": "faz-38/01-sertifika-suresi-uyarisi",
           "distro": "Debian 12 (systemd), user `edge` with sudo, no internet in the VM",
           "arch": a.arch,
           "machine": f"{arch['qemu'][0]} TCG (emulated, no KVM) on an x86_64 container; board: ölçülmedi",
           "kernel": g("boot", "kernel"),
           "blocks": {n: {"file": f"edgeslot:{BLOCKS[n]}" if BLOCKS[n] == "README.md" else BLOCKS[n],
                          "lines": len(b)} for n, b in marked.items()},
           "seconds": {"to_boot_script": round(boot_seen, 1) if boot_seen else None, "total": round(total, 1)},
           "emulated_ms": {k: int(g(k, "ms", 0) or 0) for k in ("install", "example", "server", "fleet-ca", "fleet-cert",
                                                               "fleet-tls", "fleet-device-ca", "device")},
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
