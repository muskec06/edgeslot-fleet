#!/usr/bin/env python3
"""A full disk under the server and under a device (faz-39/01).

Small ext4 disks (loop devices, the real binaries, no VM) are filled to the
last block by another program while everything works, and emptied again.

  server  heartbeats are answered all the time; a change the server could
          not write is refused, one it confirmed is there after a SIGKILL;
          it starts on the full disk; the log's chain verifies; the free
          space is a metric and an alert; once there is space everything
          works again with nobody's help
  device  the running plugin keeps running (and starts, when edgeslotd is
          killed meanwhile); an update that does not fit is not made, nor
          counted as a bad version, and does not take the last free space;
          update, configuration and the plugin's log go on after it

Usage: python3 scripts/disk_full.py [--only server|device] [--out FILE] [--no-build]
         [--server BIN --runtime BIN --tool BIN]
Needs root (loop mounts), mke2fs. x86; board: not measured.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REL = os.path.join(ROOT, "target", "release")


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, capture_output=True, text=True, **kw).stdout.strip()


def until(f, secs=20):
    """The first true answer of `f` within `secs`, else its last."""
    end = time.monotonic() + secs
    while True:
        try:
            v = f()
        except (OSError, ValueError, KeyError, IndexError, TypeError):
            v = None
        if v or time.monotonic() > end:
            return v
        time.sleep(0.2)


class Disk:
    opts = ()

    def __init__(self, w, name, mb):
        self.img, self.dir = os.path.join(w, name + ".img"), os.path.join(w, name)
        with open(self.img, "wb") as f:
            f.truncate(mb << 20)
        run(["mke2fs", "-q", "-t", "ext4", "-m", "0", *self.opts, self.img])
        os.mkdir(self.dir)
        self.mount()
        os.chmod(self.dir, 0o755)
        self.fillers = 0

    def mount(self):
        run(["mount", "-o", "loop,errors=remount-ro", self.img, self.dir])

    def free(self):
        s = os.statvfs(self.dir)
        return s.f_bavail * s.f_frsize

    def fill(self, leave=0):
        """Another program takes what is left (but for `leave` bytes)."""
        self.fillers += 1
        with open(os.path.join(self.dir, f"other-program-{self.fillers}"), "wb", buffering=0) as f:
            for n in (1 << 20, 4096):
                try:
                    while self.free() > leave + (n if leave else 0):
                        f.write(b"x" * n)
                except OSError:
                    pass

    def empty(self):
        for i in range(1, self.fillers + 1):
            try:
                os.remove(os.path.join(self.dir, f"other-program-{i}"))
            except FileNotFoundError:
                pass

    def close(self):
        subprocess.run(["umount", self.dir], capture_output=True)


class Checks:
    def __init__(self, part):
        self.part, self.rows = part, []

    def __call__(self, name, ok, note=""):
        self.rows.append({"part": self.part, "check": name, "ok": bool(ok)} | ({"note": str(note)[:300]} if note != "" else {}))
        print(f"{os.path.basename(sys.argv[0])[:-3]}: {'ok  ' if ok else 'FAIL'} {self.part}: {name}{'' if ok else f' ({note})'}", file=sys.stderr, flush=True)


class Server:
    def __init__(self, binary, data, args=()):
        self.binary, self.data, self.args = binary, data, args
        self.token = run([binary, "admin", "token", "--data", data, "--name", "ops", "--role", "admin"])
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.url = f"http://127.0.0.1:{self.port}"
        self.log = tempfile.TemporaryFile("w+")

    def start(self):
        self.p = subprocess.Popen([self.binary, "serve", "--quiet", "--listen", f"127.0.0.1:{self.port}", "--data", self.data,
                                   *self.args], stdout=self.log, stderr=self.log)
        return until(lambda: self.p.poll() is None and self.call("GET", "/api/v1/info")[0] == 200, 10)

    def kill(self, sig=signal.SIGKILL):
        self.p.send_signal(sig)
        self.p.wait(20)

    def call(self, method, path, body=None):
        """(status, answer)"""
        req = urllib.request.Request(self.url + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                     headers={"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                s, b = r.status, r.read()
        except urllib.error.HTTPError as e:
            s, b = e.code, e.read()
        try:
            return s, json.loads(b)
        except ValueError:
            return s, b.decode(errors="replace")

    def said(self):
        self.log.seek(0)
        return self.log.read()


class World:
    """What the server confirmed, and what it refused."""

    def __init__(self, s):
        self.s, self.labels, self.gone, self.tokens, self.config, self.n = s, {}, set(), set(), None, 0
        self.answers = {}

    def device(self):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        _, t = self.s.call("POST", "/api/v1/enroll-tokens", {"name": "d"})
        pub = Ed25519PrivateKey.generate().public_key().public_bytes_raw().hex()
        _, v = self.s.call("POST", "/api/v1/enroll", {"token": t["token"], "public_key": pub, "name": "gw", "arch": "x86_64",
                                                      "version": "1"})
        self.labels[v["device"]] = None

    def note(self, what, status):
        self.answers[f"{what} {status}"] = self.answers.get(f"{what} {status}", 0) + 1
        return status < 300

    def change(self):
        self.n += 1
        n, live = str(self.n), [d for d in self.labels if d not in self.gone]
        d = live[self.n % len(live)]
        if self.note("label", self.s.call("PATCH", f"/api/v1/devices/{d}", {"labels": {"n": n}})[0]):
            self.labels[d] = n
        s, v = self.s.call("POST", "/api/v1/enroll-tokens", {"name": "t" + n})
        if self.note("token", s):
            self.tokens.add(v["id"])
        if self.config is None:
            s, v = self.s.call("POST", "/api/v1/configs", {"name": "c", "selector": {}, "plugin": "m", "file": "c.toml",
                                                           "content": "a = 0\n"})
            if self.note("config", s):
                self.config = [v["id"], 1]
        elif self.note("config", self.s.call("POST", f"/api/v1/configs/{self.config[0]}/revisions",
                                             {"content": f"a = {n}\n", "note": ""})[0]):
            self.config[1] += 1

    def delete(self):
        d = [d for d in self.labels if d not in self.gone][-1]
        if self.note("delete", self.s.call("DELETE", f"/api/v1/devices/{d}")[0]):
            self.gone.add(d)
        else:
            del self.labels[d]  # said to be unsure: either is right

    def wrong(self):
        """What differs from what was confirmed. A refused change must not
        be there either."""
        out = []
        for d, n in self.labels.items():
            s, v = self.s.call("GET", f"/api/v1/devices/{d}")
            if d in self.gone:
                if s != 404:
                    out.append(f"deleted {d} is back")
            elif s != 200 or v["labels"].get("n") != n:
                out.append(f"{d}: {s} {v.get('labels')}, confirmed {n}")
        have = {t["id"] for t in self.s.call("GET", "/api/v1/enroll-tokens")[1]["enroll_tokens"]}
        out += [f"token {t} is gone" for t in self.tokens - have]
        if self.config:
            got = self.s.call("GET", f"/api/v1/configs/{self.config[0]}")[1]["revisions"][0]["rev"]
            if got != self.config[1]:
                out.append(f"config revision {got}, confirmed {self.config[1]}")
        return out


def chain(s, tool, w):
    st, text = s.call("GET", "/api/v1/events/export")
    if st != 200:
        return False, f"export: {st} {text}"
    if not isinstance(text, str):
        text = json.dumps(text)
    f = os.path.join(w, "export.jsonl")
    with open(f, "w") as h:
        h.write(text)
    p = subprocess.run([tool, "verify-events", f], capture_output=True, text=True)
    return p.returncode == 0, (p.stdout + p.stderr).strip()[-200:]


def person(s):
    req = urllib.request.Request(s.url + "/api/v1/session", method="POST", headers={"Content-Type": "application/json"},
                                 data=json.dumps({"user": "ada", "password": "correct horse 1"}).encode())
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status == 200
    except urllib.error.HTTPError as e:
        print("disk_full: sign in:", e.code, e.read()[:200], file=sys.stderr)
        return False


def server_part(a, w, check):
    disk = Disk(w, "server", 60)
    s = Server(a.server, os.path.join(disk.dir, "data"), ("--history-every", "2"))
    load = None
    subprocess.run([a.server, "admin", "user", "ada", "--data", s.data, "--role", "admin"], check=True, capture_output=True,
                   text=True, input="correct horse 1\n")
    try:
        check("the server starts", s.start())
        world = World(s)
        for _ in range(45):
            world.device()
        load = subprocess.Popen([os.path.join(REL, "examples", "fleet_load"), "--url", s.url, "--token", s.token,
                                 "--devices", "20", "--every", "1", "--seconds", "16", "--panel-every", "0"],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        time.sleep(3)
        world.change()
        check("changes are confirmed", all(k.endswith(("200", "201")) for k in world.answers), world.answers)

        disk.fill()
        t0, world.answers = time.monotonic(), {}
        while time.monotonic() - t0 < 5:
            world.change()
            if disk.free():
                disk.fill()
            time.sleep(0.2)
        world.delete()
        disk.fill()
        # Events without a record: signing in. Enough for the log to need
        # new blocks.
        signed = [s.call("POST", "/api/v1/session", {"token": s.token})[0] for _ in range(60)]
        waits = re.search(r"^edgeslot_fleet_unwritten (\d+)", str(s.call("GET", "/metrics")[1]), re.M)
        check("full: events wait in memory", waits and int(waits[1]) > 5, waits and waits[1])
        check("full: operators can sign in", set(signed) == {200}, sorted(set(signed)))
        check("full: a person can sign in", person(s))
        check("full: changes that cannot be written are refused", any(k.split()[1][0] == "5" for k in world.answers),
              world.answers)
        full = dict(world.answers)
        check("full: what is confirmed holds, what is refused is not there", not world.wrong(), world.wrong())
        check("full: devices are listed", s.call("GET", "/api/v1/devices")[0] == 200)
        m = s.call("GET", "/metrics")[1]
        free = re.search(r"^edgeslot_fleet_disk_free_bytes (\d+)", str(m), re.M)
        check("full: the free space is a metric", free and int(free[1]) < 1 << 20, free and free[1])
        alerts = lambda: [x for x in s.call("GET", "/api/v1/alerts")[1]["open"]  # noqa: E731
                          if x["kind"] == "disk.low"]
        check("full: an alert is open", until(alerts, 5))
        out, err = load.communicate(timeout=60)
        v = json.loads(out)
        check("heartbeats were answered all the time", v["heartbeats"] > 200 and not v["errors"],
              f"{v['heartbeats']} {v['errors']} {err[-200:]}")
        s.kill()
        disk.fill()
        check("full: the server starts after a SIGKILL", s.start(), s.said()[-300:])
        check("full: what was confirmed survived", not world.wrong(), world.wrong())

        world.change()
        disk.empty()
        world.answers = {}
        ok = until(lambda: s.call("GET", "/readyz")[0] == 200, 5)
        world.change()
        check("space again: changes are confirmed at once", ok and all(k.split()[1][0] == "2" for k in world.answers),
              world.answers)
        check("space again: the alert closes", until(lambda: not alerts(), 90))
        ok, note = chain(s, a.tool, w)
        check("space again: the event log verifies", ok, note)
        time.sleep(3)  # a history write or two
        s.kill()
        check("the server starts again", s.start())
        check("everything confirmed is there", not world.wrong(), world.wrong())
        ok, note = chain(s, a.tool, w)
        check("the event log verifies after a restart", ok, note)
        left = [f for d, _, fs in os.walk(s.data) for f in fs if f.endswith(".tmp")]
        check("no temporary files are left", not left, left)
        s.kill(signal.SIGTERM)
        check("nothing was lost of the history", "damaged" not in s.said() and "starting without" not in s.said(),
              [x for x in s.said().splitlines() if "damaged" in x or "without" in x])
        return {"answers_while_full": full, "heartbeats": v["heartbeats"], "latency_ms": v.get("latency_ms"),
                "server_said": sorted(set(re.sub(r"[0-9a-f]{8,}|\d+", "N", x)[:160] for x in s.said().splitlines()))[:20]}
    finally:
        for p in (load, getattr(s, "p", None)):
            if p and p.poll() is None:
                p.kill()
                p.wait()
        disk.close()


def device_part(a, w, check):
    disk = Disk(w, "device", 24)
    s = Server(a.server, os.path.join(w, "fleet"))
    slots, state, cache = (os.path.join(disk.dir, x) for x in ("slots", "state", "cache"))
    repo, trust, key = os.path.join(w, "repo"), os.path.join(w, "trust"), os.path.join(w, "rel")
    log = open(os.path.join(w, "device.log"), "w+")
    procs = {}
    try:
        s.start()
        run([a.runtime, "keygen", key])
        os.mkdir(trust)
        shutil.copy(key + ".pub", trust)
        sums = {}

        def pack(n, size):
            src = os.path.join(w, f"meter-{n}")
            os.makedirs(src)
            with open(os.path.join(src, "slot.toml"), "w") as f:
                f.write(f'name = "meter"\nversion = "{n}.0.0"\nexec = "run.sh"\n')
            with open(os.path.join(src, "run.sh"), "w") as f:
                f.write(f"#!/bin/sh\ni=0\nwhile :; do i=$((i + 1)); echo \"v{n} $$ $i {"x" * 200}\"; sleep 0.05; done\n")
            os.chmod(os.path.join(src, "run.sh"), 0o755)
            with open(os.path.join(src, "data.bin"), "wb") as f:
                f.write(os.urandom(size))
            with open(os.path.join(src, "data.bin"), "rb") as f:
                sums[f"{n}.0.0"] = hashlib.sha256(f.read()).hexdigest()
            slot = os.path.join(w, f"{n}.slot")
            run([a.runtime, "pack", src, "-o", slot, "--sign", key + ".key"])
            run([a.tool, "repo", "add", repo, slot, "--sign", key + ".key"])
            return slot

        meter = os.path.join(slots, "meter")
        plog = os.path.join(state, "meter", "plugin.log")
        run([a.runtime, "install", pack(1, 100_000), "--root", slots, "--trust", trust])
        enroll = s.call("POST", "/api/v1/enroll-tokens", {"name": "d"})[1]["token"]

        def daemon():
            procs["edgeslotd"] = subprocess.Popen([a.runtime, "run", slots, "--state-dir", state, "--runtime-root",
                                                   os.path.join(w, "run")], stdout=log, stderr=log)

        def agent():
            procs["agent"] = subprocess.Popen(
                [a.tool, "agent", "--repo", repo, "--every", "1", "--trust", trust, "--cache", cache, "--root", slots,
                 "--runtime-root", os.path.join(w, "run"), "--fleet", s.url, "--enroll-token", enroll, "--device-key",
                 os.path.join(disk.dir, "device.key"), "--state-dir", state], stdout=log, stderr=log)

        def last():
            """(version, pid, count) of the last whole log line."""
            with open(plog) as f:
                return f.read().splitlines()[-2].split()

        def version():
            return os.path.basename(os.readlink(os.path.join(meter, "current")))

        def plugin():
            r = json.loads(open(os.path.join(meter, "run.json")).read())
            return r.get("pid")

        def alive(pid):
            try:
                return "run.sh" in open(f"/proc/{pid}/cmdline").read()
            except OSError:
                return False

        def whole():
            with open(os.path.join(meter, "current", "data.bin"), "rb") as f:
                return hashlib.sha256(f.read()).hexdigest() == sums[version()]

        daemon()
        agent()
        dev = lambda: s.call("GET", "/api/v1/devices")[1]["devices"][0]  # noqa: E731
        check("the plugin runs and the device reports", until(lambda: last()[0] == "v1" and dev()["online"]))
        did = dev()["id"]
        detail = lambda: s.call("GET", f"/api/v1/devices/{did}")[1]  # noqa: E731
        pid = until(plugin)
        # An update that does not fit: 8 MB with 3 MB free.
        disk.fill(leave=3 << 20)
        pack(2, 8 << 20)
        time.sleep(4)
        check("an update that does not fit leaves the last free space", disk.free() > 1 << 20, disk.free())
        check("the device says why", "space" in (log.seek(0) or log.read()), "")
        # Now full to the last block, with a configuration on its way.
        disk.fill()
        s.call("POST", "/api/v1/configs", {"name": "c", "selector": {}, "plugin": "meter", "file": "c.toml", "content": "a = 1\n"})
        for _ in range(12):
            if disk.free():
                disk.fill()
            time.sleep(0.5)
        check("full: the plugin was not restarted", alive(pid), pid)
        check("full: the old version is active and whole", version() == "1.0.0" and whole(), version())
        check("full: the device keeps reporting", dev()["online"] and procs["agent"].poll() is None)
        st = detail()["status"]
        check("full: its free space reaches the server", isinstance(st.get("disk_free_kb"), int) and st["disk_free_kb"] < 1024,
              st.get("disk_free_kb"))
        for p in ("edgeslotd", "agent"):
            procs[p].kill()
            procs[p].wait()
        disk.fill()
        daemon()
        agent()

        def shells():
            return [p for p in os.listdir("/proc") if p.isdigit() and alive(p) and int(p) != pid]

        check("full: after a SIGKILL edgeslotd starts the plugin", until(shells, 15))
        check("full: the agent starts", until(lambda: procs["agent"].poll() is None and dev()["online"], 5))
        disk.empty()
        check("space again: the update is made", until(lambda: version() == "2.0.0" and whole(), 20), version())
        check("space again: the new version runs", until(lambda: last()[0] == "v2", 30), until(last, 1))
        check("space again: the configuration is applied",
              until(lambda: os.path.exists(os.path.join(meter, "config", "c.toml")) or
                    any(f == "c.toml" for _, _, fs in os.walk(meter) for f in fs), 20))
        # The log of a plugin that ran through it all.
        p1 = until(lambda: int(last()[2]), 5)
        disk.fill()
        time.sleep(2)
        disk.empty()
        mark = os.path.getsize(plog)
        check("space again: the log of a running plugin goes on", until(lambda: os.path.getsize(plog) > mark + 50, 10),
              f"{p1}, {os.path.getsize(plog)} bytes")
        check("no version was given up", not detail()["status"].get("failed"), detail()["status"].get("failed"))
        return {}
    finally:
        for p in (*procs.values(), getattr(s, "p", None)):
            if p and p.poll() is None:
                p.terminate()
                try:
                    p.wait(10)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()
        log.seek(0)
        with open(os.path.join(tempfile.gettempdir(), "edgeslot-disk-full-device.log"), "w") as f:
            f.write(log.read())
        disk.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=("server", "device"))
    ap.add_argument("--out")
    ap.add_argument("--server", default=os.path.join(REL, "edgeslot-fleet"))
    ap.add_argument("--runtime", default=os.path.join(REL, "edgeslotd"))
    ap.add_argument("--tool", default=os.path.join(REL, "edgeslot"))
    ap.add_argument("--no-build", action="store_true")
    a = ap.parse_args()
    if os.geteuid():
        sys.exit("disk_full: needs root (loop mounts)")
    if not a.no_build:
        run(["cargo", "build", "-q", "--release", "-p", "edgeslot-fleet", "-p", "edgeslotd", "-p", "edgeslot-tool",
             "--bins", "--example", "fleet_load"], cwd=ROOT)
    rows, extra = [], {}
    for name, part in (("server", server_part), ("device", device_part)):
        if a.only in (None, name):
            w = tempfile.mkdtemp(prefix="es-full-")
            os.chmod(w, 0o755)
            check = Checks(name)
            try:
                extra[name] = part(a, w, check)
            except Exception as e:  # noqa: BLE001 (a part that broke is a failed check)
                check("the part ran to its end", False, repr(e))
            rows += check.rows
            if not os.path.ismount(os.path.join(w, name)):
                shutil.rmtree(w, ignore_errors=True)  # our own mkdtemp folder
    passed = sum(r["ok"] for r in rows)
    res = {"step": "faz-39/01-dolu-disk", "date": time.strftime("%Y-%m-%d"),
           "machine": "x86_64 cloud VM, ext4 on loop devices (40 MB, 24 MB); board: not measured",
           "passed": f"{passed}/{len(rows)}", "checks": rows} | extra
    text = json.dumps(res, indent=1, ensure_ascii=False)
    print(text)
    if a.out:
        with open(a.out, "w") as f:
            f.write(text + "\n")
    return 0 if passed == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
