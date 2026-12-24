#!/usr/bin/env python3
"""A device goes from release 0.1.0 to this tree's release files, the way a
field does it (faz-41/02): installed with 0.1.0's own install.sh, the
runtime and the agent started from their slots by a loop that starts them
again, as systemd does.

  install  the new install.sh over a running 0.1.0, and 0.1.0's over that
  channel  both new slots put in the repository's channel: the agent and the
           runtime update themselves; the fleet server sees the new versions
  rollout  the same from the fleet server, one package after the other; a
           runtime that dies when it starts and an agent that never reaches
           the server roll back by themselves and fail their rollouts; then
           back to 0.1.0

--old DIR, --new DIR: release folders holding x86_64 files. Default: built
unsigned (a throwaway key) from the public repository, 0.1.0's commit into
target/old-dist (kept) and the pinned one into target/new-dist (built again
when the pin moved). Two folders signed with two keys are fine: the device
trusts both, which a real one would not need.
Usage: python3 scripts/release_update.py [--only install,channel,rollout]
[--old DIR] [--new DIR] [--out FILE]. As root. x86; board: not measured.
"""
import argparse
import glob
import http.server
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from disk_full import REL, ROOT, Server, run, until  # noqa: E402
from net_faults import Rows, timed  # noqa: E402

PUBLIC = "https://github.com/muskec06/edgeslot"
OLD_COMMIT = "3f60c68ab86c3c219df23d043f7a0868c5358ec4"  # release 0.1.0
TARGET = "x86_64-unknown-linux-musl"
BAD = "0.9.0"  # newer than both, and broken


def release(src, out):
    run(["bash", os.path.join(src, "scripts/release_ci.sh"), "--no-repro", "--targets", TARGET, "--out", out], cwd=src)


def old_dist():
    out = os.path.join(ROOT, "target", "old-dist")
    if not os.path.exists(os.path.join(out, "SHA256SUMS")):
        src = tempfile.mkdtemp(prefix="es-old-")
        try:
            run(["git", "init", "-q", src])
            run(["git", "fetch", "-q", "--depth", "1", PUBLIC, OLD_COMMIT], cwd=src)
            run(["git", "checkout", "-q", "FETCH_HEAD"], cwd=src)
            release(src, out)
        finally:
            shutil.rmtree(src, ignore_errors=True)
    return out


def new_dist():
    out, src = os.path.join(ROOT, "target", "new-dist"), run(["bash", "scripts/public_src.sh"], cwd=ROOT)
    mark = os.path.join(ROOT, "target", "new-dist.commit")
    have = open(mark).read() if os.path.exists(mark) else ""
    if have != os.path.basename(src) or not os.path.exists(os.path.join(out, "SHA256SUMS")):
        release(src, out)
        with open(mark, "w") as f:
            f.write(os.path.basename(src))
    return out


class Release:
    def __init__(self, d):
        self.dir = os.path.abspath(d)
        self.pub = glob.glob(os.path.join(d, "*.pub"))[0]
        self.version = os.path.basename(glob.glob(os.path.join(d, "edgeslotd-*.slot"))[0])[len("edgeslotd-"):-len(".slot")]

    def slot(self, name):
        return os.path.join(self.dir, f"{name}-{self.version}.slot")


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Field:
    """A fleet server, a repository and one device installed from `old`."""

    def __init__(self, old, new, w):
        self.old, self.new, self.w, self.loops = old, new, w, []
        self.tool, self.es = (os.path.join(REL, x) for x in ("edgeslot", "edgeslotd"))
        self.s = Server(os.path.join(REL, "edgeslot-fleet"), os.path.join(w, "fleet"))
        self.s.start()
        self.repo, self.key, self.log = (os.path.join(w, x) for x in ("repo", "rel", "device.log"))
        run([self.es, "keygen", self.key])
        self.pack("meter", "1.0.0", "#!/bin/sh\nexec sleep 100000\n")
        self.add(self.old.slot("edgeslotd"), self.old.slot("edgeslot"), os.path.join(w, "meter-1.0.0.slot"))
        self.web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), lambda *x: Quiet(*x, directory=self.repo))
        threading.Thread(target=self.web.serve_forever, daemon=True).start()
        self.prefix = os.path.join(w, "root")
        self.install(old)
        self.lib = os.path.join(self.prefix, "var/lib/edgeslot")
        self.rt, self.slots = os.path.join(self.lib, "runtime"), os.path.join(self.lib, "slots")
        self.trust = os.path.join(self.prefix, "etc/edgeslot/trusted")
        for p in (new.pub, self.key + ".pub"):
            shutil.copy(p, self.trust)
        os.makedirs(self.slots, exist_ok=True)
        run([self.es, "install", os.path.join(w, "meter-1.0.0.slot"), "--root", self.slots, "--trust", self.trust])
        enroll = self.s.call("POST", "/api/v1/enroll-tokens", {"name": "d"})[1]["token"]
        state = os.path.join(w, "state")
        self.daemon = self.service(self.rt + "/edgeslotd/current/edgeslotd", "run", self.slots, "--state-dir", state,
                                   "--runtime-root", self.rt)
        self.agent = self.service(
            self.rt + "/edgeslot/current/edgeslot", "agent", "--repo", f"http://127.0.0.1:{self.web.server_address[1]}", "--every",
            "2", "--trust", self.trust, "--cache", os.path.join(w, "cache"), "--root", self.slots, "--runtime-root", self.rt,
            "--fleet", self.s.url, "--enroll-token", enroll, "--device", "gw", "--device-key", os.path.join(w, "device.key"),
            "--state-dir", state)

    def pack(self, name, version, text, toml=""):
        src = os.path.join(self.w, f"{name}-{version}")
        os.makedirs(src)
        with open(os.path.join(src, "slot.toml"), "w") as f:
            f.write(f'name = "{name}"\nversion = "{version}"\nexec = "run.sh"\n{toml}')
        with open(os.path.join(src, "run.sh"), "w") as f:
            f.write(text)
        os.chmod(os.path.join(src, "run.sh"), 0o755)
        slot = os.path.join(self.w, f"{name}-{version}.slot")
        run([self.es, "pack", src, "-o", slot, "--sign", self.key + ".key"])
        return slot

    def add(self, *slots, channel="stable"):
        run([self.tool, "repo", "add", self.repo, *slots, "--sign", self.key + ".key", "--channel", channel])

    def install(self, r):
        p = subprocess.run(["sh", os.path.join(r.dir, "install.sh"), "--from", r.dir, "--key", r.pub, "--prefix", self.prefix],
                           capture_output=True, text=True)
        return p.returncode == 0, (p.stdout + p.stderr)[-300:]

    def service(self, *cmd):
        """Restart=always, RestartSec=1; the pid of what runs is in the file."""
        pidfile = os.path.join(self.w, f"pid-{len(self.loops)}")
        out = open(self.log, "a")
        self.loops.append((subprocess.Popen(
            ["sh", "-c", 'f=$1; shift; while :; do "$@" & echo $! >"$f"; wait $!; echo "service: $1 ended $?"; sleep 1; done', "sh",
             pidfile, *cmd], stdout=out, stderr=out), pidfile))
        return lambda: int(open(pidfile).read())

    def current(self, name):
        root = self.slots if name == "meter" else self.rt
        return os.path.basename(os.readlink(os.path.join(root, name, "current")))

    def plugin(self):
        with open(os.path.join(self.slots, "meter", "run.json")) as f:
            pid = json.load(f)["pid"]
        os.kill(pid, 0)
        return pid

    def runs(self, name):
        """The version of the binary the service's process really runs."""
        pid = (self.daemon if name == "edgeslotd" else self.agent)()
        return os.readlink(f"/proc/{pid}/exe").split("/")[-2]

    def row(self):
        return next((d for d in self.s.call("GET", "/api/v1/devices")[1]["devices"] if d["name"] == "gw"), None)

    def status(self):
        d = self.s.call("GET", f"/api/v1/devices/{self.row()['id']}")[1]
        return d.get("status") or d["device"]["status"]

    def kept(self, name, version):
        """The device kept that version: its trial is over."""
        r = self.status()["runtime"][name]
        return r["version"] == version and r["update"] == "ok"

    def beats(self, secs=20):
        t = time.time()
        return bool(until(lambda: self.row()["last_seen"] > t, secs))

    def rollout(self, name, version, secs=90):
        st, r = self.s.call("POST", "/api/v1/rollouts", {"package": name, "version": version, "canary": 1, "soak": 2})
        if st != 201:
            return str(r), 0
        see = lambda: self.s.call("GET", f"/api/v1/rollouts/{r['id']}")[1]  # noqa: E731
        _, t = timed(lambda: see()["state"] not in ("running", "paused", "rolling_back"), secs)
        return see()["state"], t

    def said(self):
        with open(self.log) as f:
            return f.read()

    def close(self):
        for p, f in self.loops:
            p.kill()
            p.wait()
            try:
                os.kill(int(open(f).read()), signal.SIGTERM)
            except (OSError, ValueError):
                pass
        time.sleep(1)
        self.web.shutdown()
        self.s.kill()


def start(f, check, tag):
    ok = until(lambda: f.row() and f.plugin(), 20)
    check(f"{tag}: 0.1.0 installed from its files, enrolled, the plugin runs",
          ok and f.runs("edgeslotd") == f.runs("edgeslot") == f.old.version, f.said()[-300:] if not ok else "")


def install_part(f, check, out):
    start(f, check, "install")
    for tag, r in (("install.sh over it", f.new), ("0.1.0's install.sh over that", f.old)):
        pids = f.daemon(), f.agent()
        ok, said = f.install(r)
        check(f"install: {tag}", ok, "" if ok else said)
        ok, t = timed(lambda: f.runs("edgeslotd") == f.runs("edgeslot") == r.version, 30)
        check(f"install: {tag}: runtime and agent run {r.version}, same processes", ok and pids == (f.daemon(), f.agent()), f"{t} s")
        check(f"install: {tag}: plugin and device stay", until(f.plugin, 15) and f.current("meter") == "1.0.0" and f.beats())
        # An install during the trial of the one before is another matter.
        until(lambda: f.kept("edgeslotd", r.version) and f.kept("edgeslot", r.version), 60)


def channel_part(f, check, out):
    start(f, check, "channel")
    pids = f.daemon(), f.agent()
    f.add(f.new.slot("edgeslotd"), f.new.slot("edgeslot"))
    ok, t = timed(lambda: f.runs("edgeslotd") == f.runs("edgeslot") == f.new.version, 40)
    check("channel: runtime and agent update themselves, same processes", ok and pids == (f.daemon(), f.agent()), f"{t} s")
    ok, t = timed(lambda: f.kept("edgeslotd", f.new.version) and f.kept("edgeslot", f.new.version), 60)
    check("channel: both are kept after their trial", ok, f"{t} s" if ok else f.status().get("runtime"))
    check("channel: the server shows the new version", until(lambda: f.status()["version"] == f.new.version, 10))
    check("channel: plugin and device stay", until(f.plugin, 15) and f.current("meter") == "1.0.0" and f.beats())


def rollout_part(f, check, out):
    start(f, check, "rollout")
    f.add(f.new.slot("edgeslotd"), f.new.slot("edgeslot"), channel="next")
    plugin = f.plugin()
    state, t = f.rollout("edgeslot", f.new.version)
    check("rollout: the agent", state == "done" and f.runs("edgeslot") == f.new.version, f"{state}, {t} s")
    check("rollout: the plugin did not notice", f.plugin() == plugin)
    state, t = f.rollout("edgeslotd", f.new.version)
    check("rollout: the runtime", state == "done" and f.runs("edgeslotd") == f.new.version, f"{state}, {t} s")

    health = "\n[health]\nstable_seconds = 5\n"
    f.add(f.pack("edgeslotd", BAD, '#!/bin/sh\n[ "$1" = --version ] && echo "edgeslotd 0.9.0" && exit\nexit 3\n', health),
          f.pack("edgeslot", BAD, '#!/bin/sh\n[ "$1" = --version ] && echo "edgeslot 0.9.0" && exit\nexit 3\n', health),
          channel="next")
    for name in ("edgeslotd", "edgeslot"):
        state, t = f.rollout(name, BAD)
        ok = until(lambda: f.runs(name) == f.current(name) == f.new.version, 20)
        check(f"rollout: a broken {name} rolls back by itself and its rollout is rolled back", ok and state == "rolled_back",
              f"{state}, {t} s, runs {f.current(name)}")
        check(f"rollout: after the broken {name} plugin and device go on", until(f.plugin, 15) and f.beats())
    for name in ("edgeslotd", "edgeslot"):
        state, t = f.rollout(name, f.old.version)
        check(f"rollout: {name} back to 0.1.0", state == "done" and f.runs(name) == f.old.version, f"{state}, {t} s")
    check("rollout: plugin and device stay", until(f.plugin, 15) and f.current("meter") == "1.0.0" and f.beats())


PARTS = {"install": install_part, "channel": channel_part, "rollout": rollout_part}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=",".join(PARTS))
    ap.add_argument("--old")
    ap.add_argument("--new")
    ap.add_argument("--out")
    ap.add_argument("--no-build", action="store_true", help="target/release is there")
    a = ap.parse_args()
    if not a.no_build:
        subprocess.run(["cargo", "build", "-q", "--release", "-p", "edgeslot-fleet", "-p", "edgeslotd", "-p", "edgeslot-tool",
                        "--bins"], cwd=ROOT, check=True)
    old, new = Release(a.old or old_dist()), Release(a.new or new_dist())
    t0, rows, out = time.monotonic(), Rows(), {}

    def part(name):
        w, f = tempfile.mkdtemp(prefix="es-rel-"), None
        os.chmod(w, 0o755)  # the plugins' own users go through it
        try:
            f = Field(old, new, w)
            PARTS[name](f, rows, out)
        except Exception as e:  # noqa: BLE001 - a broken part is a failed check
            rows(f"{name}: ran to its end", False, repr(e))
        finally:
            if f:
                f.close()
                if any(not r["ok"] and r["check"].startswith(name) for r in rows):
                    print(f.said()[-3000:], file=sys.stderr)
            shutil.rmtree(w, ignore_errors=True)
    with ThreadPoolExecutor() as pool:
        list(pool.map(part, a.only.split(",")))
    rows.sort(key=lambda r: list(PARTS).index(r["check"].split(":")[0]))
    good = sum(r["ok"] for r in rows)
    res = {"step": "faz-41/02-surum-hazirligi", "date": time.strftime("%Y-%m-%d"), "machine": f"{os.uname().machine}, "
           f"{os.cpu_count()} CPUs; board: not measured", "old": old.version, "new": new.version,
           "passed": good == len(rows), "count": f"{good}/{len(rows)}", "checks": rows, **out}
    if a.out:
        with open(a.out, "w") as f:
            f.write(json.dumps(res, indent=1, ensure_ascii=False) + "\n")
    print(f"release_update: {good}/{len(rows)}, {old.version} -> {new.version}, {time.monotonic() - t0:.0f} s")
    return 0 if good == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
