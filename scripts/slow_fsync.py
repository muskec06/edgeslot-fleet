#!/usr/bin/env python3
"""A disk whose every fsync takes 200 ms under the server (faz-40/02).

A library loaded before libc makes fsync and fdatasync sleep first; the
real server binary (glibc build). Meanwhile 200 devices send a heartbeat a
second each, and the longest one is what counts: no change may keep the
fleet waiting for the disk.

  singles  one after another: a device's labels, an enrollment token, a
           configuration revision, a device deleted, a rule made
  enroll   devices enroll
  offline  a few hundred devices go silent: an alert for each
  rollout  a rollout to --devices targets runs, its record changes every
           second; some of the targets report

After each part the server is killed (SIGKILL) and must have everything it
confirmed. Usage: python3 scripts/slow_fsync.py [--devices 10000] [--ms 200]
[--limit 50] [--server BIN] [--no-build] [--out FILE]. Needs cc. x86;
board: not measured.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import many_records as M  # noqa: E402
from disk_full import World  # noqa: E402

SHIM = r"""
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdlib.h>
#include <time.h>
static void slow(void) {
  const char *m = getenv("SLOW_FSYNC_MS");
  long ms = m ? atol(m) : 0;
  struct timespec t = {ms / 1000, (ms % 1000) * 1000000};
  if (ms) nanosleep(&t, 0);
}
int fsync(int fd) { slow(); return ((int (*)(int))dlsym(RTLD_NEXT, "fsync"))(fd); }
int fdatasync(int fd) { slow(); return ((int (*)(int))dlsym(RTLD_NEXT, "fdatasync"))(fd); }
"""


class Api:
    """What disk_full.World asks of a server."""

    def __init__(self, s):
        self.s = s

    def call(self, method, path, body=None):
        st, v = self.s.call(method, path.removeprefix("/api/v1/"), body)
        return st, v if isinstance(v, (dict, list)) else {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--devices", type=int, default=10_000)
    ap.add_argument("--ms", type=int, default=200)
    ap.add_argument("--limit", type=float, default=50, help="ms; the longest heartbeat allowed")
    ap.add_argument("--seconds", type=int, default=8, help="each part")
    ap.add_argument("--server", default=os.path.join(M.REL, "edgeslot-fleet"))
    ap.add_argument("--no-build", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args()
    if not a.no_build:
        subprocess.run(["cargo", "build", "-q", "--release", "-p", "edgeslot-fleet", "--bins", "--example", "fleet_load"],
                       cwd=M.ROOT, check=True)
    w = tempfile.mkdtemp(prefix="es-slow-")
    parts, wrong = {}, []
    try:
        lib = os.path.join(w, "slow.so")
        with open(os.path.join(w, "slow.c"), "w") as f:
            f.write(SHIM)
        subprocess.run(["cc", "-shared", "-fPIC", "-O2", "-o", lib, os.path.join(w, "slow.c"), "-ldl"], check=True)
        slow = os.path.join(w, "server.sh")
        with open(slow, "w") as f:
            f.write(f'#!/bin/sh\nif [ "$1" = serve ]; then export LD_PRELOAD={lib} SLOW_FSYNC_MS={a.ms}; fi\nexec {a.server} "$@"\n')
        os.chmod(slow, 0o755)
        data, log = os.path.join(w, "data"), os.path.join(w, "log")

        # The fleet, enrolled with the disk as it is.
        s = M.Server(a.server, data, log)
        world = World(Api(s))
        for _ in range(60):
            world.device()
        M.beats(s.load(200, 1, 1, 2))
        M.beats(s.load(a.devices, 10, 11, 1))
        s.stop()

        def part(name, f, seconds=a.seconds):
            """`f(end)` works until then; the heartbeats meanwhile."""
            nonlocal s
            s = M.Server(slow, data, log)
            world.s = Api(s)
            time.sleep(1)
            p = s.load(200, 1, seconds, 2)
            time.sleep(1.5)
            n = f(time.monotonic() + seconds - 1)
            parts[name] = {"done": n, **M.beats(p)}
            s.p.kill()
            s.p.wait()
            print(f"slow_fsync: {name}: {parts[name]}", file=sys.stderr, flush=True)
            s = M.Server(a.server, data, log)
            world.s = Api(s)
            wrong.extend(f"after {name}: {x}" for x in world.wrong())
            s.stop()

        def singles(end):
            n = [0]

            def one(f):
                while time.monotonic() < end:
                    f()
                    n[0] += 1
            rules = [0]

            def rule():
                rules[0] += 1
                s.call("POST", "alert-rules", {"name": f"r{rules[0]}", "kind": "plugin.problem", "minutes": 5, "targets": []})
            ts = [threading.Thread(target=one, args=(f,)) for f in (world.change, rule)]
            for t in ts:
                t.start()
            for t in ts:
                t.join()
            for _ in range(5):
                world.delete()
            return n[0]

        def enroll(end):
            n = 0
            while time.monotonic() < end:
                world.device()
                n += 1
            return n

        def offline(end):
            s.call("POST", "alert-rules", {"name": "off", "kind": "device.offline", "minutes": 0, "targets": [],
                                           "selector": {"site": "load"}})
            M.beats(s.load(400, 1, 1, 3))
            time.sleep(max(0, end - time.monotonic()))
            return len(s.call("GET", "alerts")[1]["open"])

        def rollout(end):
            st, r = s.call("POST", "rollouts", {"package": "meter", "version": "2.0.0", "canary": a.devices * 2, "timeout": 9000})
            assert st == 201, r
            # Targets that report: the rollout's record changes.
            M.beats(s.load(1000, 2, max(2, int(end - time.monotonic()) - 1), 1))
            t = s.call("GET", f"rollouts/{r['id']}")[1]["targets"]
            return len(t)
        part("singles", singles)
        part("enroll", enroll)
        part("offline", offline, a.seconds + 12)
        part("rollout", rollout, a.seconds + 6)
        said = [x[:200] for x in open(log).read().splitlines()][:5]
    finally:
        shutil.rmtree(w)
    worst = {n: p["latency_ms"]["max"] for n, p in parts.items()}
    ok = not wrong and all(v < a.limit for v in worst.values()) and not any(p["errors"] for p in parts.values())
    res = {"step": "faz-40/02-tek-kayit-kilidi", "date": time.strftime("%Y-%m-%d"), "machine": f"{os.uname().machine}, "
           f"{os.cpu_count()} CPUs; every fsync {a.ms} ms by a preloaded library; board: not measured",
           "devices": a.devices, "limit_ms": a.limit, "longest_heartbeat_ms": worst, "wrong": wrong, "passed": ok,
           "parts": parts, "server_said": said}
    text = json.dumps(res, indent=1)
    print(text)
    if a.out:
        with open(a.out, "w") as f:
            f.write(text + "\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
