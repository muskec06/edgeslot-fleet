#!/usr/bin/env python3
"""Power cuts: the server and the device runtime on a disk that loses what
was not flushed (faz-39/00).

SIGKILL leaves the kernel's buffers alone; pulling the plug does not. A
small VM (Debian's kernel, busybox, the shipped musl binaries) keeps the
server's data folder and a slots folder on an ext4 disk served by this
script over NBD. The disk has a volatile write cache like a real one:
a write is safe only once the guest has flushed (or asked for FUA). A cut
kills qemu and drops the unflushed writes: all of them, or, as a disk that
reorders them, all but a random half. Then the VM boots on what is left.

While it runs, operators change (one or all at once), revoke and delete devices, make enrollment
tokens and configuration revisions; simulated devices send heartbeats; the
guest installs package versions in turn beside a running edgeslotd.
The cut comes right after an answer, right after an install, or at random.

After every boot:
  server    starts; every change it confirmed is there; the event log's
            chain verifies and holds an event for each change; the history
            opens
  device    `current` names the last version whose install ended (or the one
            under way), its files are those packed, and it runs
  control   a file written without fsync and announced just before the cut
            was lost at least once: the cuts do lose data

Usage: python3 scripts/power_cut.py [--cuts 24] [--jobs 2] [--seed N] [--out FILE]
         [--server BIN --runtime BIN] [--no-build]
Needs qemu-system-x86_64, mke2fs, dpkg-deb, apt (busybox-static is
downloaded and unpacked, not installed) and the x86_64 root file system
scripts/vm_first_user.py builds (its kernel). x86, emulated; not a board.
"""
import argparse
import glob
import hashlib
import http.client
import json
import os
import random
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUBLIC = os.path.abspath(os.environ.get("EDGESLOT_PUBLIC", os.path.join(ROOT, "..", "edgeslot")))
MUSL = "x86_64-unknown-linux-musl"
DEBIAN = os.path.join(tempfile.gettempdir(), "edgeslot-vm-debian-first", "rootfs")
CACHE = os.path.join(tempfile.gettempdir(), "edgeslot-power-cut")
MB = 1 << 20
VERSIONS = 6
MODULES = ("virtio_pci", "virtio_blk", "virtio_net", "crc32c_generic", "ext4")

INIT = r"""#!/bin/busybox sh
/bin/busybox --install -s /bin
export PATH=/bin
mount -t proc proc /proc; mount -t sysfs sys /sys; mount -t devtmpfs dev /dev
mkdir -p /dev/pts /dev/shm; mount -t devpts devpts /dev/pts; mount -t tmpfs shm /dev/shm
mount -t tmpfs tmp /tmp; mount -t tmpfs run /run
say() { echo "@@ $*" > /dev/ttyS0; }
for m in $(cat /modules); do insmod $m; done
i=0; while [ ! -b /dev/vda ] && [ $i -lt 100 ]; do sleep 0.05; i=$((i + 1)); done
mount -t ext4 /dev/vda /data || { say "mount failed"; dmesg | tail -n 5 > /dev/ttyS0; poweroff -f; }
ip link set lo up; ip link set eth0 up; ip addr add 10.0.2.15/24 dev eth0; ip route add default via 10.0.2.2
say "ctl nosync=$(cat /data/ctl/* 2>/dev/null | tr '\n' ',')"; rm -f /data/ctl/*
fleet() { edgeslot-fleet serve --quiet --listen 0.0.0.0:8640 --data /data/fleet --history-every 2 --history-by n 2>&1 | while IFS= read -r l; do say "fleet: $l"; done; say "fleetgone"; }
fleet &
S=/data/slots; mkdir -p $S /data/state /data/ctl
cur() { readlink $S/meter/current 2>/dev/null; }
v=$(cur)
say "dev current=${v:-none} data=$(sha256sum $S/meter/current/data.bin 2>/dev/null | cut -d' ' -f1) exec=$(sha256sum $S/meter/current/meter 2>/dev/null | cut -d' ' -f1) left=$(ls -A $S/meter 2>/dev/null | tr '\n' ',')"
edgeslotd run $S --state-dir /data/state --runtime-root /run/es > /tmp/run.log 2>&1 &
i=0; up=no
while [ -n "$v" ] && [ $up = no ] && [ $i -lt 100 ]; do
    for e in /proc/[0-9]*/comm; do [ "$(cat $e 2>/dev/null)" = meter ] && up=yes; done
    sleep 0.1; i=$((i + 1))
done
[ $up = yes ] || [ -z "$v" ] || sed 's/^/@@ runlog: /' /tmp/run.log > /dev/ttyS0
say "run up=$up"
n=${v%%.*}; n=${n:-0}; k=0
while :; do
    k=$((k + 1)); i=$(cat /boot-id)-$k; rm -f /data/ctl/*
    echo $i > /data/ctl/$i; say "wrote $i" # a new file: ext4 flushes one it overwrites
    n=$((n % @VERSIONS@ + 1))
    # Neither current nor previous: installed again from the package.
    [ "$(cur)" = $n.0.0 ] || [ "$(readlink $S/meter/previous)" = $n.0.0 ] || rm -rf $S/meter/$n.0.0
    if edgeslotd install /pkg/$n.slot --root $S --trust /pkg/trust > /tmp/inst.log 2>&1; then say "installed $n.0.0"
    else say "installfail $n $(tr '\n' ' ' < /tmp/inst.log)"; fi
    # Even boots are quiet: each install flushes the file system's journal,
    # which would hide what the server itself does not flush.
    if [ $(($(cat /boot-id) % 2)) = 0 ]; then sleep 3; else sleep 0.$((k % 9)); fi
done
"""


class Disk:
    """An NBD export whose unflushed writes are lost with the power."""

    def __init__(self, image, sock):
        self.safe = bytearray(image)
        self.cur = bytearray(image)
        self.pending = []
        self.lock = threading.Lock()
        self.dead = False
        self.flushes = 0
        self.listener = socket.socket(socket.AF_UNIX)
        self.listener.bind(sock)
        self.listener.listen(4)
        threading.Thread(target=self.accept, daemon=True).start()

    def accept(self):
        while True:
            try:
                c, _ = self.listener.accept()
            except OSError:
                return
            threading.Thread(target=self.serve, args=(c,), daemon=True).start()

    @staticmethod
    def read(c, n):
        b = bytearray()
        while len(b) < n:
            got = c.recv(n - len(b))
            if not got:
                raise EOFError
            b += got
        return bytes(b)

    def serve(self, c):
        # Has flags, flush, FUA.
        size, flags = len(self.cur), 1 | 4 | 8
        try:
            c.sendall(b"NBDMAGIC" + b"IHAVEOPT" + struct.pack(">H", 3))
            client = struct.unpack(">I", self.read(c, 4))[0]
            while True:
                magic, opt, n = struct.unpack(">8sII", self.read(c, 16))
                self.read(c, n)
                if opt == 1:  # EXPORT_NAME
                    c.sendall(struct.pack(">QH", size, flags) + (b"" if client & 2 else b"\0" * 124))
                    break
                if opt in (6, 7):  # INFO, GO
                    info = struct.pack(">HQH", 0, size, flags)
                    c.sendall(struct.pack(">QIII", 0x3e889045565a9, opt, 3, len(info)) + info)
                    c.sendall(struct.pack(">QIII", 0x3e889045565a9, opt, 1, 0))
                    if opt == 7:
                        break
                    continue
                c.sendall(struct.pack(">QIII", 0x3e889045565a9, opt, 0x80000001, 0))
            while True:
                _, fl, cmd, handle, off, n = struct.unpack(">IHHQQI", self.read(c, 28))
                data = self.read(c, n) if cmd == 1 else None
                if cmd == 2:
                    return
                out, err = b"", 0
                with self.lock:
                    if self.dead:
                        break  # no answer, not an error: the guest is gone too
                    if cmd == 0:
                        out = bytes(self.cur[off:off + n])
                    elif cmd == 1:
                        self.cur[off:off + n] = data
                        if fl & 1:
                            self.safe[off:off + n] = data
                        self.pending.append((off, data))
                    elif cmd == 3:
                        for o, d in self.pending:
                            self.safe[o:o + len(d)] = d
                        self.pending.clear()
                        self.flushes += 1
                    else:
                        err = 22
                c.sendall(struct.pack(">IIQ", 0x67446698, err, handle) + out)
            c.recv(1)  # until qemu is killed
        except (EOFError, OSError):
            pass
        finally:
            c.close()

    def cut(self, rng, keep):
        """The power goes: what a disk holds after it."""
        with self.lock:
            self.dead = True
            lost = kept = 0
            for o, d in self.pending:
                for i in range(0, len(d), 4096):
                    if keep and rng.random() < 0.5:
                        self.safe[o + i:o + min(i + 4096, len(d))] = d[i:i + 4096]
                        kept += 1
                    else:
                        lost += 1
            # shutdown wakes accept(), which would keep this disk in memory.
            self.listener.shutdown(socket.SHUT_RDWR)
            self.listener.close()
            image, self.safe, self.cur, self.pending = self.safe, None, None, []
            return image, {"blocks_lost": lost, "blocks_kept": kept, "flushes": self.flushes}


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, **({"capture_output": True, "text": True} | kw))


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def prepare(w, server, runtime, testee):
    """The kernel, an initramfs without its boot id, the first disk."""
    bb = os.path.join(CACHE, "usr", "bin", "busybox")
    if not os.path.exists(bb):
        os.makedirs(CACHE, exist_ok=True)
        run(["apt-get", "download", "-q", "busybox-static"], cwd=CACHE)
        run(["dpkg-deb", "-x", glob.glob(os.path.join(CACHE, "busybox-static_*.deb"))[0], CACHE])
    kernel = sorted(glob.glob(os.path.join(DEBIAN, "boot", "vmlinuz-*")))
    if not kernel:
        sys.exit("power_cut: no Debian root file system: run scripts/vm_first_user.py first")
    root = os.path.join(w, "root")
    for d in ("bin", "proc", "sys", "dev", "tmp", "run", "data", "pkg/trust", "etc", "mod"):
        os.makedirs(os.path.join(root, d))
    for src, name in ((bb, "busybox"), (server, "edgeslot-fleet"), (runtime, "edgeslotd")):
        shutil.copy(src, os.path.join(root, "bin", name))
        os.chmod(os.path.join(root, "bin", name), 0o755)
    with open(os.path.join(root, "etc", "passwd"), "w") as f:
        f.write("root:x:0:0::/:/bin/sh\nnobody:x:65534:65534::/:/bin/false\n")
    mods = os.path.join(DEBIAN, "lib", "modules", os.path.basename(kernel[-1])[len("vmlinuz-"):])
    deps = {}
    for ln in open(os.path.join(mods, "modules.dep")):
        m, d = ln.split(":")
        deps[os.path.basename(m)[:-3].replace("-", "_")] = (m, d.split())
    order = []
    for name in MODULES:
        m, d = deps[name]
        order += [x for x in (*reversed(d), m) if x not in order]
    for m in order:
        shutil.copy(os.path.join(mods, m), os.path.join(root, "mod"))
    with open(os.path.join(root, "modules"), "w") as f:
        f.write("".join(f"/mod/{os.path.basename(m)}\n" for m in order))
    with open(os.path.join(root, "init"), "w") as f:
        f.write(INIT.replace("@VERSIONS@", str(VERSIONS)))
    os.chmod(os.path.join(root, "init"), 0o755)
    # The packages.
    key = os.path.join(w, "release")
    run([runtime, "keygen", key])
    shutil.copy(key + ".pub", os.path.join(root, "pkg", "trust"))
    sums = {"exec": sha(testee)}
    for n in range(1, VERSIONS + 1):
        src = os.path.join(w, f"meter-{n}")
        os.makedirs(src)
        with open(os.path.join(src, "slot.toml"), "w") as f:
            f.write(f'name = "meter"\nversion = "{n}.0.0"\nexec = "meter"\nargs = ["sleep"]\n')
        with open(os.path.join(src, "data.bin"), "wb") as f:
            f.write(os.urandom(700_000))
        sums[f"{n}.0.0"] = sha(os.path.join(src, "data.bin"))
        run([runtime, "pack", src, "-o", os.path.join(root, "pkg", f"{n}.slot"), "--bin", testee, "--sign", key + ".key"])
    # The first disk: the server's folder with an admin token.
    seed = os.path.join(w, "disk")
    os.makedirs(os.path.join(seed, "ctl"))
    token = run([server, "admin", "token", "--data", os.path.join(seed, "fleet"), "--name", "ops",
                 "--role", "admin"]).stdout.strip()
    img = os.path.join(w, "disk.img")
    run(["mke2fs", "-q", "-t", "ext4", "-d", seed, img, "192M"])
    with open(img, "rb") as f:
        image = f.read()
    return {"kernel": kernel[-1], "root": root, "sums": sums, "token": token, "image": image}


class Expect:
    """What the server has confirmed."""

    def __init__(self):
        self.labels, self.revoked, self.deleted, self.tokens = {}, set(), set(), set()
        self.channels = {}
        self.configs = {}
        self.ops = 0          # confirmed, one event each
        self.open = None      # sent, not answered: (kind, id, value)


class Cutter:
    def __init__(self, p, w, name, seed, tool):
        self.p, self.w, self.name, self.tool = p, w, name, tool
        self.rng = random.Random(seed)
        self.image, self.e = p["image"], Expect()
        self.rounds, self.problems, self.n = [], [], 0
        self.wrote, self.ctl = None, {"lost": 0, "kept": 0}
        self.installed, self.installing = None, None

    def call(self, method, path, body=None, raw=False):
        req = urllib.request.Request(self.url + path, method=method,
                                     data=None if body is None else json.dumps(body).encode(),
                                     headers={"Authorization": f"Bearer {self.p['token']}",
                                              "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as r:
            b = r.read().decode()
            return b if raw else (json.loads(b) if b else {})

    def bad(self, text):
        self.problems.append(f"{self.name} boot {self.n}: {text}")

    def op(self):
        """One change; recorded before it is sent and after it is confirmed."""
        e, r = self.e, self.rng
        live = [d for d in e.labels if d not in e.deleted]
        kind = r.choices(("label", "bulk", "enroll", "revoke", "delete", "token", "config"), (10, 6, 2, 1, 1, 2, 3))[0]
        if len(live) < 3:
            kind = "enroll"
        if kind == "enroll":
            from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
            pub = Ed25519PrivateKey.generate().public_key().public_bytes_raw().hex()
            v = self.call("POST", "/api/v1/enroll", {"token": self.enroll, "public_key": pub,
                                                     "name": f"gw-{len(e.labels)}", "arch": "x86_64", "version": "1"})
            e.labels[v["device"]] = None
            e.channels[v["device"]] = "stable"
            return
        if kind == "token":
            v = self.call("POST", "/api/v1/enroll-tokens", {"name": f"t{e.ops}"})
            e.tokens.add(v["id"])
        elif kind == "bulk":  # one change to every device (faz-39/02)
            to = [d for d in live if d not in e.revoked]
            e.open = ("bulk", to, f"c{e.ops + 1}")
            self.call("POST", "/api/v1/devices/bulk", {"selector": {}, "channel": f"c{e.ops + 1}"})
            e.channels.update(dict.fromkeys(to, f"c{e.ops + 1}"))
        elif kind == "config":
            if not e.configs:
                v = self.call("POST", "/api/v1/configs", {"name": "c", "selector": {}, "plugin": "meter", "file": "c.toml",
                                                          "content": "a = 0\n"})
                e.configs[v["id"]] = 1
            else:
                c = next(iter(e.configs))
                e.open = ("config", c, e.configs[c] + 1)
                self.call("POST", f"/api/v1/configs/{c}/revisions", {"content": f"a = {e.ops + 1}\n", "note": ""})
                e.configs[c] += 1
        else:
            d = r.choice(live)
            e.open = (kind, d, str(e.ops + 1))
            if kind == "label":
                self.call("PATCH", f"/api/v1/devices/{d}", {"labels": {"n": str(e.ops + 1)}})
                e.labels[d] = str(e.ops + 1)
            elif kind == "revoke":
                self.call("POST", f"/api/v1/devices/{d}/revoke")
                e.revoked.add(d)
            else:
                self.call("DELETE", f"/api/v1/devices/{d}")
                e.deleted.add(d)
        e.open = None
        e.ops += 1

    def check(self):
        e, late = self.e, self.e.open or (None, None, None)
        lost, bulk = [], set()
        for d, n in e.labels.items():
            try:
                v = self.call("GET", f"/api/v1/devices/{d}")
            except urllib.error.HTTPError as x:
                if x.code == 404 and (d in e.deleted or late[:2] == ("delete", d)):
                    e.deleted.add(d)
                    continue
                self.bad(f"device {d}: {x.code}, confirmed as enrolled")
                lost.append(d)
                continue
            if d in e.deleted:
                self.bad(f"device {d} is back after its confirmed removal")
                continue
            got = v["labels"].get("n")
            if got != n and late != ("label", d, got):
                self.bad(f"device {d}: label {got}, confirmed {n}")
            if d in e.revoked and not v.get("revoked"):
                self.bad(f"device {d} is no longer revoked")
            e.labels[d] = got
            if late[0] == "bulk" and d in late[1]:
                bulk.add(v["channel"])
                if v["channel"] == late[2]:
                    e.channels[d] = late[2]
            if v["channel"] != e.channels[d]:
                self.bad(f"device {d}: channel {v['channel']}, confirmed {e.channels[d]}")
            e.channels[d] = v["channel"]
            if v.get("revoked"):
                e.revoked.add(d)
        if late[0] == "bulk" and late[2] in bulk and len(bulk) > 1:
            self.bad(f"a change to every device is on some of them only: {sorted(bulk)}")
        for gone in lost + [d for d in e.deleted if d in e.labels]:
            del e.labels[gone]
        have = {t["id"] for t in self.call("GET", "/api/v1/enroll-tokens")["enroll_tokens"]}
        for t in e.tokens - have:
            self.bad(f"enrollment token {t} is gone")
        e.tokens &= have
        for c, n in e.configs.items():
            try:
                got = self.call("GET", f"/api/v1/configs/{c}")["revisions"][0]["rev"]
            except urllib.error.HTTPError as x:
                got = f"http {x.code}"
            if got != n and late != ("config", c, got):
                self.bad(f"configuration {c}: revision {got}, confirmed {n}")
            e.configs[c] = got if isinstance(got, int) else 0
        e.configs = {c: n for c, n in e.configs.items() if n}
        path = os.path.join(self.w, f"{self.name}-export.jsonl")
        text = self.call("GET", "/api/v1/events/export", raw=True)
        with open(path, "w") as f:
            f.write(text)
        p = subprocess.run([self.tool, "verify-events", path], capture_output=True, text=True)
        if p.returncode:
            self.bad(f"event log: {(p.stdout + p.stderr).strip()[-200:]}")
        seen = 0
        for ln in text.splitlines():
            try:
                seen += json.loads(ln).get("actor") == "ops"
            except ValueError:
                pass
        if seen < e.ops:
            self.bad(f"event log: {seen} operator events, {e.ops} confirmed changes")
        e.ops, e.open = seen, None

    def console(self, qemu, ready):
        for ln in qemu.stdout:
            ln = ln.strip().replace("\r", "")
            if "@@ " not in ln:
                if "panic" in ln or "EXT4-fs error" in ln:
                    self.bad(ln[:200])
                continue
            word, _, rest = ln[ln.index("@@ ") + 3:].partition(" ")
            with self.con:
                if word == "ctl":
                    got = rest.partition("=")[2]
                    if self.wrote:
                        self.ctl["kept" if self.wrote in got.split(",") else "lost"] += 1
                elif word == "wrote":
                    self.wrote = rest
                elif word == "dev":
                    self.device(dict(x.split("=", 1) for x in rest.split()))
                elif word == "run":
                    if rest != "up=yes" and self.installed:
                        self.bad("the plugin does not run")
                    ready.set()
                elif word == "installed":
                    self.installed, self.done = rest, self.done + 1
                    self.event.set()
                elif word == "fleetgone":
                    self.gone = True
                    self.bad(f"the server ended: {self.said}")
                elif word in ("installfail", "mount", "runlog:"):
                    self.bad(f"{word} {rest}"[:300])
                elif word == "fleet:" and rest.startswith("edgeslot-fleet: ") and not self.up:
                    self.said = rest[:200]
                elif word == "fleet:" and rest.startswith("edgeslot-fleet: ") and (
                        "error" in rest or "damaged" in rest or "starting without" in rest or "is off" in rest):
                    self.notes.append(rest[:200])

    def device(self, v):
        cur, last = v["current"], self.installed
        if last is None:
            return
        nxt = f"{int(last.split('.')[0]) % VERSIONS + 1}.0.0"
        if cur not in (last, nxt):
            self.bad(f"slot: current is {cur}, {last} was installed")
        elif v["data"] != self.p["sums"][cur] or v["exec"] != self.p["sums"]["exec"]:
            self.bad(f"slot {cur}: its files are not those of the package")
        self.installed = cur if cur in self.p["sums"] else last

    def boot(self):
        """One boot, its checks, work, and the cut."""
        self.n += 1
        d = tempfile.mkdtemp(prefix=f"{self.name}-", dir=self.w)
        with open(os.path.join(d, "boot-id"), "w") as f:
            f.write(str(self.n))
        # The initramfs is the shared one and a second archive with the id.
        initrd = os.path.join(d, "initrd")
        extra = run(["cpio", "-o", "-H", "newc", "--quiet"], cwd=d, input=b"boot-id\n", text=False).stdout
        with open(initrd, "wb") as f, open(self.p["cpio"], "rb") as base:
            shutil.copyfileobj(base, f)
            f.write(extra)
        disk = Disk(self.image, os.path.join(d, "nbd"))
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        self.url, self.con, self.event = f"http://127.0.0.1:{port}", threading.Lock(), threading.Event()
        self.done, self.notes, self.up, self.said, self.gone = 0, [], False, "", False
        t0 = time.monotonic()
        qemu = subprocess.Popen(
            ["qemu-system-x86_64", "-accel", "tcg", "-cpu", "max", "-smp", "1", "-m", "512", "-nographic",
             "-no-reboot", "-kernel", self.p["kernel"], "-initrd", initrd,
             "-append", "console=ttyS0 quiet panic=-1",
             "-drive", f"file=nbd:unix:{d}/nbd,format=raw,if=virtio",
             "-netdev", f"user,id=n0,hostfwd=tcp:127.0.0.1:{port}-:8640", "-device", "virtio-net-pci,netdev=n0"],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True, errors="replace")
        ready, load = threading.Event(), None
        reader = threading.Thread(target=self.console, args=(qemu, ready), daemon=True)
        reader.start()
        r = {"boot": self.n}
        try:
            while True:
                try:
                    urllib.request.urlopen(self.url + "/healthz", timeout=2).read()
                    break
                except OSError:
                    if time.monotonic() - t0 > 90 or qemu.poll() is not None or self.gone:
                        self.bad(f"the server does not answer: {self.said}")
                        return
                    time.sleep(0.1)
            self.up = True
            r["up_s"] = round(time.monotonic() - t0, 1)
            if not ready.wait(60):
                self.bad("the guest's checks did not end")
            try:
                self.check()
                self.enroll = self.call("POST", "/api/v1/enroll-tokens", {"name": "boot"})["token"]
                self.e.ops += 1
            except (OSError, ValueError, KeyError) as x:
                self.bad(f"checking: {x!r}")
                self.enroll = None
            if self.enroll and self.n % 2:
                load = subprocess.Popen([self.p["load"], "--url", self.url, "--token", self.p["token"], "--devices", "20",
                                         "--every", "2", "--seconds", "60", "--seed", str(self.n),
                                         "--panel-every", "0"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            how = self.rng.choice(("answer", "answer", "install", "random"))
            end = time.monotonic() + self.rng.uniform(1.0, 5.0)
            changes = 0
            while self.enroll and time.monotonic() < end:
                self.op()
                changes += 1
                if self.rng.random() < 0.3:
                    time.sleep(self.rng.uniform(0, 0.8))
            if how == "install":
                self.event.clear()
                self.event.wait(20)
            elif how == "random":
                t = threading.Timer(self.rng.uniform(0, 0.4), lambda: self.power_off(disk, qemu))
                t.start()
                try:
                    while self.enroll:
                        self.op()
                        changes += 1
                except (OSError, ValueError, http.client.HTTPException):  # an answer cut short
                    pass
                t.join()
            self.power_off(disk, qemu)
            r |= {"cut_after": how, "changes": changes, "installs": self.done} | self.cut_info
        finally:
            if load:
                load.kill()
                load.wait()
            if qemu.poll() is None:
                qemu.kill()
            qemu.wait()
            reader.join(10)
            shutil.rmtree(d, ignore_errors=True)
        if self.notes:
            r["notes"] = self.notes
        self.rounds.append(r)
        print(f"power_cut: {self.name} {json.dumps(r)}", file=sys.stderr, flush=True)

    def power_off(self, disk, qemu):
        with self.con:
            if not disk.dead:
                keep = self.rng.random() < 0.5
                self.image, self.cut_info = disk.cut(self.rng, keep)
                self.cut_info["reordered"] = keep
                qemu.kill()

    def work(self, cuts):
        for _ in range(cuts + 1):  # the last boot checks what the last cut left
            self.boot()
            if not self.up:
                break
        return self


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cuts", type=int, default=24)
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--seed", type=int, default=int(time.time()))
    ap.add_argument("--out")
    ap.add_argument("--server", default=os.path.join(ROOT, "target", MUSL, "release", "edgeslot-fleet"))
    ap.add_argument("--runtime", default=os.path.join(ROOT, "target", MUSL, "release", "edgeslotd"))
    ap.add_argument("--no-build", action="store_true")
    a = ap.parse_args()
    if not a.no_build:
        run(["cargo", "build", "-q", "--release", "-p", "edgeslot-fleet", "--example", "fleet_load"], cwd=ROOT)
        run(["cargo", "build", "-q", "--release", "-p", "edgeslot-tool"], cwd=ROOT)
        run(["cargo", "build", "-q", "--release", "--target", MUSL, "-p", "edgeslot-fleet", "-p", "edgeslotd",
             "--bin", "edgeslot-fleet", "--bin", "edgeslotd", "--bin", "edgeslot-testee"], cwd=ROOT)
    w = tempfile.mkdtemp(prefix="es-cut-")
    try:
        p = prepare(w, a.server, a.runtime, os.path.join(ROOT, "target", MUSL, "release", "edgeslot-testee"))
        p["load"] = os.path.join(ROOT, "target", "release", "examples", "fleet_load")
        p["cpio"] = os.path.join(w, "base.cpio")
        with open(p["cpio"], "wb") as f:
            names = run(["find", "."], cwd=p["root"]).stdout.encode()
            f.write(run(["cpio", "-o", "-H", "newc", "--quiet"], cwd=p["root"], input=names, text=False).stdout)
        tool = os.path.join(ROOT, "target", "release", "edgeslot")
        each = [a.cuts // a.jobs + (i < a.cuts % a.jobs) for i in range(a.jobs)]
        with ThreadPoolExecutor(a.jobs) as pool:
            vms = list(pool.map(lambda i: Cutter(p, w, f"vm{i}", a.seed * 100 + i, tool).work(each[i]), range(a.jobs)))
    finally:
        shutil.rmtree(w, ignore_errors=True)  # our own mkdtemp folder
    rounds = [r | {"vm": v.name} for v in vms for r in v.rounds]
    problems = [x for v in vms for x in v.problems]
    lost = sum(v.ctl["lost"] for v in vms)
    res = {"step": "faz-39/00-elektrik-kesintisi", "date": time.strftime("%Y-%m-%d"), "cuts": a.cuts, "seed": a.seed,
           "machine": "qemu-system-x86_64 TCG (emulated, no KVM), ext4 on a disk with a volatile write cache; "
                      "board: not measured",
           "changes": sum(r.get("changes", 0) for r in rounds), "installs": sum(r.get("installs", 0) for r in rounds),
           "control_lost": f"{lost}/{lost + sum(v.ctl['kept'] for v in vms)}",
           "problems": problems, "passed": not problems and lost > 0, "rounds": rounds}
    text = json.dumps(res, indent=2, ensure_ascii=False)
    print(text)
    if a.out:
        with open(a.out, "w") as f:
            f.write(text + "\n")
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
