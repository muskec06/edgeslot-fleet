#!/usr/bin/env python3
"""From the released 0.1.0 to this tree and back (faz-41/00), with the real
binaries of both.

  mixed   a 0.1.0 device (edgeslotd and agent) with this server, and this
          tree's device with the 0.1.0 server: it enrolls, runs a rollout, a
          configuration and a bulk action, and its field data arrives
  server  a 0.1.0 server with 45 devices, a running rollout and changes in
          flight is killed; this one opens its folder: everything confirmed
          is there, the rollout goes on and the device stays. Killed too, its folder
          is refused by 0.1.0 with the reason, untouched; the backup taken at the
          upgrade brings 0.1.0 back as it was
  device  a device goes 0.1.0, this tree, 0.1.0 on the same folders: the same
          device, the plugin's version stays, updates arrive after each

--old DIR: the release's x86_64 edgeslot-fleet, edgeslotd and edgeslot, by
these names (default: built from the release's commit of this repository
into target/old-release, the first time a few minutes).
Usage: python3 scripts/version_change.py [--only mixed,server,device] [--old DIR]
[--out FILE] [--no-build]. x86; board: not measured.
"""
import argparse
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from disk_full import REL, ROOT, Server, World, chain, until  # noqa: E402
from net_faults import Lab, Rows, timed  # noqa: E402

OLD_COMMIT = "67594f035965"  # the server of release 0.1.0; it pins the runtime's
NAMES = ("edgeslot-fleet", "edgeslotd", "edgeslot")


def bins(d):
    f, r, t = (os.path.join(d, n) for n in NAMES)
    return SimpleNamespace(server=f, runtime=r, tool=t)


def build_old():
    target = os.path.join(ROOT, "target", "old-release")
    out = os.path.join(target, "release")
    if not all(os.path.exists(os.path.join(out, n)) for n in NAMES):
        w = tempfile.mkdtemp(prefix="es-old-")
        tree = os.path.join(w, "tree")
        try:
            subprocess.run(["git", "worktree", "add", "-q", "--detach", tree, OLD_COMMIT], cwd=ROOT, check=True)
            subprocess.run(["cargo", "build", "-q", "--release", "-p", "edgeslot-fleet", "-p", "edgeslotd", "-p",
                            "edgeslot-tool", "--bins"], cwd=tree, check=True, env={**os.environ, "CARGO_TARGET_DIR": target})
        finally:
            subprocess.run(["git", "worktree", "remove", "--force", tree], cwd=ROOT)
            shutil.rmtree(w, ignore_errors=True)
    return out


def digest(d):
    h = hashlib.sha256()
    for root, dirs, files in os.walk(d):
        dirs.sort()
        for f in sorted(files):
            p = os.path.join(root, f)
            with open(p, "rb") as x:
                h.update(os.path.relpath(p, d).encode() + x.read())
    return h.hexdigest()


def use(lab, dev, tag, check, first):
    """What an operator does with a device, start to end."""
    s = lab.s
    n = first
    lab.pack(n, 1000)
    ok, t = timed(lambda: dev.version() == f"{n}.0.0", 30)
    check(f"{tag}: an update from the repository", ok, f"{t} s")
    did = dev.row()["id"]
    st, r = s.call("POST", "/api/v1/rollouts", {"package": "meter", "version": f"{n - 1}.0.0", "canary": 1, "soak": 2})
    ok, t = timed(lambda: s.call("GET", f"/api/v1/rollouts/{r['id']}")[1].get("state") == "done", 60)
    check(f"{tag}: a rollout is done", st == 201 and ok and dev.version() == f"{n - 1}.0.0", f"{t} s, {dev.version()}")
    st, c = s.call("POST", "/api/v1/configs", {"plugin": "meter", "file": f"m{n}.toml", "selector": {}, "content": f"a = {n}\n"})

    def applied():
        v = s.call("GET", f"/api/v1/configs/{c['id']}")[1]["devices"]
        return any(x["state"] == "applied" for x in v if x.get("id", x.get("device")) == did)
    ok, t = timed(applied, 40)
    check(f"{tag}: a configuration is applied", st == 201 and ok, f"{t} s" if ok else s.call("GET", f"/api/v1/configs/{c['id']}"))
    st, x = s.call("POST", "/api/v1/actions", {"selector": {}, "plugin": "meter", "action": "restart-plugin"})
    pid = dev.pid()
    ok, t = timed(lambda: dev.pid() not in (None, pid), 30)
    check(f"{tag}: a bulk action restarts the plugin", st in (200, 201) and ok, f"{st} {t} s" if ok else x)
    prev = lambda: json.dumps(s.call("GET", f"/api/v1/devices/{did}")[1])  # noqa: E731
    check(f"{tag}: field data arrives", until(lambda: '"v"' in prev(), 20))


def mixed_part(old, new, w, check, out):
    for tag, dev, srv in (("old device, new server", old, new), ("new device, old server", new, old)):
        d = os.path.join(w, tag.split()[0])
        os.mkdir(d)
        lab = Lab(dev, d, srv.server)
        try:
            x = lab.device("gw", lab.s.url, f"http://127.0.0.1:{lab.repo_port}")
            check(f"{tag}: enrolls", until(lambda: x.beat_since(0), 20))
            use(lab, x, tag, check, 2)
        finally:
            lab.close()


def server_part(old, new, w, check, out):
    lab = Lab(old, w)
    s = lab.s
    try:
        dev = lab.device("gw", s.url, f"http://127.0.0.1:{lab.repo_port}")
        until(lambda: dev.beat_since(0), 20)
        did = dev.row()["id"]  # the list of devices comes in pages

        def beats(since, secs):
            def f():
                v = lab.s.call("GET", f"/api/v1/devices/{did}")
                return v[0] == 200 and v[1]["last_seen"] > since
            return until(f, secs)
        world = World(s)
        for _ in range(45):
            world.device()
        # To the 45 that never answer too: it stays running.
        st, r = s.call("POST", "/api/v1/rollouts", {"package": "meter", "version": "1.0.0", "canary": 100, "timeout": 9000})
        for _ in range(20):
            world.change()
        world.delete()
        pid = dev.pid()
        s.kill()
        left = len(os.listdir(os.path.join(s.data, "batches")))
        s.binary = new.server
        check("server: opens the folder 0.1.0 was killed on", s.start(), s.said()[-200:])
        said = [x for x in s.said().splitlines() if "upgraded from format" in x]
        check("server: says so, with a backup", said, (said or [""])[0][-160:])
        bad = world.wrong()
        check("server: everything confirmed is there", not bad, bad or f"{len(world.labels)} devices, {left} files in batches/")
        g = lambda: s.call("GET", f"/api/v1/rollouts/{r['id']}")[1]  # noqa: E731
        check("server: the rollout goes on", st == 201 and g()["state"] == "running" and len(g()["targets"]) == 46, g()["state"])
        t = time.time()
        check("server: the device is back, its plugin ran on", beats(t, 20) and dev.pid() == pid)
        for _ in range(20):
            world.change()
        ok, note = chain(s, new.tool, w)
        check("server: the event chain verifies across both", ok, note)
        s.kill()

        before = digest(s.data)
        p = subprocess.run([old.server, "serve", "--quiet", "--listen", "127.0.0.1:0", "--data", s.data],
                           capture_output=True, text=True, timeout=60)
        why = p.stderr.strip()
        check("back: 0.1.0 refuses the folder and says why", p.returncode != 0 and "data format 3" in why, why[-260:])
        check("back: ... and leaves it as it was", digest(s.data) == before)
        b = os.path.join(s.data, "upgrade-backups")
        f = [x for x in os.listdir(b) if x.endswith(".esfb")]
        at = os.path.join(w, "back")
        p = subprocess.run([old.server, "admin", "restore", os.path.join(b, f[0]), "--data", at], capture_output=True, text=True)
        check("back: 0.1.0 restores the upgrade's backup", p.returncode == 0, p.stderr.strip()[-160:])
        again = Server(old.server, at)
        again.port, again.url = s.port, s.url
        lab.s = again
        ok = again.start()
        rows = again.call("GET", "/api/v1/devices?limit=500")[1]["devices"] if ok else []
        check("back: it serves the devices of that time", ok and len(rows) == 45, len(rows))
        t = time.time()
        check("back: the device reports to it", beats(t, 40) and dev.pid() == pid)
        # It goes forward again.
        again.kill(signal.SIGTERM)
        again.binary = new.server
        check("again: this server opens that one", again.start())
        t = time.time()
        check("again: the device reports to it", beats(t, 40))
        s.p = again.p
    finally:
        lab.close()


def device_part(old, new, w, check, out):
    lab = Lab(old, w, new.server)
    try:
        dev = lab.device("gw", lab.s.url, f"http://127.0.0.1:{lab.repo_port}")
        until(lambda: dev.beat_since(0), 20)
        did, n = dev.row()["id"], 2
        # Without the rollout's pin the next update comes.
        for tag, b in (("0.1.0", old), ("to this version", new), ("back to 0.1.0", old)):
            if tag != "0.1.0":
                was = dev.version()
                for p in (dev.agent, dev.daemon):
                    p.terminate()
                    p.wait(30)
                lab.a = b
                t = time.time()
                dev.start()
                check(f"device {tag}: reports, not enrolled again",
                      until(lambda: dev.beat_since(t), 30) and len(lab.s.call("GET", "/api/v1/devices")[1]["devices"]) == 1
                      and dev.row()["id"] == did)
                check(f"device {tag}: the plugin runs, same version", until(dev.pid, 10) and dev.version() == was, was)
            lab.s.call("PATCH", f"/api/v1/devices/{did}", {"pins": {}})
            use(lab, dev, f"device {tag}", check, n)
            n += 1
    finally:
        lab.close()


PARTS = {"mixed": mixed_part, "server": server_part, "device": device_part}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=",".join(PARTS))
    ap.add_argument("--old")
    ap.add_argument("--out")
    ap.add_argument("--no-build", action="store_true")
    a = ap.parse_args()
    if not a.no_build:
        subprocess.run(["cargo", "build", "-q", "--release", "-p", "edgeslot-fleet", "-p", "edgeslotd", "-p", "edgeslot-tool",
                        "--bins"], cwd=ROOT, check=True)
    old, new = bins(a.old or build_old()), bins(REL)
    version = lambda b: subprocess.run([b, "--version"], capture_output=True, text=True).stdout.strip()  # noqa: E731
    rows, out = Rows(), {}
    for name in a.only.split(","):
        w = tempfile.mkdtemp(prefix="es-ver-")
        os.chmod(w, 0o755)  # the plugins' own users go through it
        try:
            PARTS[name](old, new, w, rows, out)
        except Exception as e:  # noqa: BLE001 - a broken part is a failed check
            rows(f"{name}: ran to its end", False, repr(e))
        finally:
            shutil.rmtree(w, ignore_errors=True)
    good = sum(r["ok"] for r in rows)
    res = {"step": "faz-41/00-surum-gecisi", "date": time.strftime("%Y-%m-%d"), "machine": f"{os.uname().machine}, "
           f"{os.cpu_count()} CPUs; board: not measured", "old": version(old.server), "new": version(new.server),
           "passed": good == len(rows), "count": f"{good}/{len(rows)}", "checks": rows, **out}
    text = json.dumps(res, indent=1, ensure_ascii=False)
    print(text)
    if a.out:
        with open(a.out, "w") as f:
            f.write(text + "\n")
    return 0 if good == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
