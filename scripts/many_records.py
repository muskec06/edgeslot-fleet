#!/usr/bin/env python3
"""The longest heartbeat while one change touches a whole fleet (faz-39/02).

A release server with N devices (enrolled and heard once); 200 more send a
signed heartbeat each second over real HTTP while, one after another:

  labels    an operator sets a label on every device (POST devices/bulk)
  csv       the same with a row a device (the panel's import)
  wave      a rollout whose first wave is the whole fleet pins every device
  rollback  ... and takes every pin back
  actions   a bulk restart of a plugin queues one action a device
  offline   the N devices fall silent: each goes offline and an alert opens

For each: how long the change took to be answered and the heartbeats'
p50/p99/max. The load generator shares the machine with the server. x86
numbers only; board: not measured.

python3 scripts/many_records.py --out results/<date>-many-records.json
python3 scripts/many_records.py --devices 1000 --runs 1          # quick
"""
import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REL = os.path.join(ROOT, "target", "release")
LOAD = os.path.join(REL, "examples", "fleet_load")


class Server:
    def __init__(self, binary, data, log):
        self.token, self.admin = (subprocess.run(
            [binary, "admin", "token", "--data", data, "--name", r, "--role", r],
            check=True, capture_output=True, text=True).stdout.strip() for r in ("operator", "admin"))
        self.p = subprocess.Popen([binary, "serve", "--quiet", "--listen", "127.0.0.1:0", "--data", data],
                                  stdout=subprocess.PIPE, stderr=open(log, "a"), text=True)
        self.url = self.p.stdout.readline().strip().rsplit(" ", 1)[-1]

    def call(self, method, path, body=None, timeout=300):
        req = urllib.request.Request(self.url + "/api/v1/" + path, method=method,
                                     data=None if body is None else json.dumps(body).encode(),
                                     headers={"Authorization": "Bearer " + self.admin,
                                              "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            return e.code, e.read()[:300].decode()

    def load(self, devices, every, seconds, seed, says=30):
        return subprocess.Popen([LOAD, "--url", self.url, "--token", self.token, "--devices", str(devices),
                                 "--every", str(every), "--says-every", str(says), "--seconds", str(seconds),
                                 "--seed", str(seed), "--panel-every", "0"], stdout=subprocess.PIPE, text=True)

    def metric(self, name):
        req = urllib.request.Request(self.url + "/metrics", headers={"Authorization": "Bearer " + self.admin})
        for ln in urllib.request.urlopen(req, timeout=60).read().decode().splitlines():
            if ln.startswith(f"edgeslot_fleet_{name} "):
                return float(ln.split()[1])

    def stop(self):
        t = time.monotonic()
        self.p.terminate()
        self.p.wait(timeout=300)
        return round(time.monotonic() - t, 2)


def beats(p):
    r = json.loads(p.communicate(timeout=900)[0])
    return {"latency_ms": r["latency_ms"], "errors": r["errors"], "heartbeats": r.get("heartbeats")}


def one(binary, n, w, k, a):
    data = os.path.join(w, f"run{k}")
    log = os.path.join(w, f"run{k}.log")
    s, out = Server(binary, data, log), {}
    try:
        beats(s.load(200, 1, 1, 2))
        beats(s.load(n, 10, 11, 1))
        ids = [d["id"] for d in s.call("GET", "devices")[1]["devices"]]
        assert len(ids) == n + 200, len(ids)
        rollout = {}

        def wave():
            r = s.call("POST", "rollouts", {"package": "meter", "version": "2.0.0", "canary": 20000, "timeout": 9000})
            rollout["id"] = r[1]["id"] if r[0] == 201 else None
            return r
        changes = {
            "labels": lambda: s.call("POST", "devices/bulk", {"selector": {}, "labels": {"batch": "one"}}),
            "csv": lambda: s.call("POST", "devices/bulk", {
                "rows": [{"device": d, "labels": {"shelf": str(i)}} for i, d in enumerate(ids[:10000])]}),
            "wave": wave,
            "rollback": lambda: s.call("POST", f"rollouts/{rollout['id']}/rollback", {}),
            "actions": lambda: s.call("POST", "actions", {"action": "restart-plugin", "plugin": "meter", "selector": {"site": "load"}}),
        }
        quiet = beats(s.load(200, 1, 4, 2))
        out["quiet"] = quiet
        for name, f in changes.items():
            p = s.load(200, 1, a.seconds, 2)
            time.sleep(1.5)
            t = time.monotonic()
            status, body = f()
            took = time.monotonic() - t
            out[name] = {"status": status, "answer_ms": round(took * 1000, 1), **beats(p)}
            if status not in (200, 201):
                out[name]["body"] = str(body)[:300]
            t = time.monotonic()
            while (s.metric("records_waiting") or 0) > 200 and time.monotonic() - t < 120:
                time.sleep(0.2)
        out["stop_s"] = s.stop()

        # Everyone but the 200 falls silent at once.
        s = Server(binary, data, log)
        r = s.call("POST", "alert-rules", {"name": "off", "kind": "device.offline", "minutes": 0, "targets": []})
        beats(s.load(n, 5, 6, 1, says=4))
        p = s.load(200, 1, a.offline, 2)
        out["offline"] = beats(p)
        st, al = s.call("GET", "alerts")
        out["offline"]["alerts_open"] = len(al["open"]) if st == 200 else al
        out["offline"]["rule"] = r[0]
    finally:
        s.stop()
    out["server_said"] = [x[:200] for x in open(log).read().splitlines()[:5]]
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--devices", type=int, default=10_000)
    p.add_argument("--runs", type=int, default=3)
    p.add_argument("--seconds", type=int, default=4, help="heartbeats around each change")
    p.add_argument("--offline", type=int, default=22, help="... around the outage")
    p.add_argument("--limit", type=float, default=100, help="ms; the longest heartbeat allowed")
    p.add_argument("--server", default=os.path.join(REL, "edgeslot-fleet"))
    p.add_argument("--no-build", action="store_true")
    p.add_argument("--out")
    a = p.parse_args()
    if not a.no_build:
        subprocess.run(["cargo", "build", "-q", "--release", "-p", "edgeslot-fleet", "--bins", "--example",
                        "fleet_load"], cwd=ROOT, check=True)
    w = tempfile.mkdtemp(prefix="es-many-")
    try:
        runs = [one(a.server, a.devices, w, k, a) for k in range(a.runs)]
    finally:
        shutil.rmtree(w)
    names = [n for n in runs[0] if isinstance(runs[0][n], dict)]
    worst = {n: max(r[n]["latency_ms"]["max"] for r in runs) for n in names}
    ok = all(v < a.limit for v in worst.values()) and not any(r[n]["errors"] for r in runs for n in names) \
        and all(r[n].get("status", 200) < 300 for r in runs for n in names)
    res = {"step": "faz-39/02-toplu-degisiklik-kilidi", "machine": platform.machine(), "cpus": os.cpu_count(),
           "board": "not measured", "devices": a.devices, "limit_ms": a.limit, "longest_heartbeat_ms": worst,
           "passed": ok, "runs": runs}
    text = json.dumps(res, indent=1)
    print(text)
    if a.out:
        with open(a.out, "w") as f:
            f.write(text + "\n")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
