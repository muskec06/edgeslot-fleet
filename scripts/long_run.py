#!/usr/bin/env python3
"""Hours of work: does anything grow? (faz-39/03)

Three parts side by side, real release binaries (copied first, so a build
meanwhile does not matter):

  fleet     a server on a clock 30 times as fast (libfaketime) with 1000
            devices, each heard every 60 s of that clock, 300 of them waiting
            at the server, a panel polling, and an operator who every second
            labels a device, enrolls and deletes one, makes and deletes a
            token, signs in, and now and then labels all, writes a
            configuration, rolls a plugin out, restarts it everywhere, exports
            the event log and takes a backup. The server keeps a day of
            samples a device, so its memory is full after 48 minutes: within
            the warm-up.
  device    edgeslotd and the agent with a server of their own, on the real
            clock: two plugins killed at random, a third updated by rollouts,
            its configuration changed
  calendar  a server whose clock jumps 6 hours a second: months end (frozen
            site reports), every device goes offline and comes back, alerts
            open and close; its history (2880 samples, one a jump) and the
            400 days kept are full after 48 minutes too

Every --sample seconds: RSS, open files and threads of the servers, edgeslotd
and the agent, and the size of their folders. After --warmup the slope (least
squares) and the growth from the first to the last tenth decide; for open
files and threads the medians of the first and last third, since a sample
may catch a burst of connections while a leak lifts them all.

x86 numbers only; board: not measured (there: edgeslot scripts/board_run.sh soak).

python3 scripts/long_run.py --out results/<date>-long-run.json
python3 scripts/long_run.py --seconds 240 --warmup 60 --sample 5     # the gate
Needs libfaketime (apt).
"""
import argparse
import ctypes
import fcntl
import glob
import json
import os
import platform
import random
import shutil
import signal
import socket
import statistics
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REL = os.path.join(ROOT, "target", "release")
PASSWORD = "correct horse 1"


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, capture_output=True, text=True, **kw)


class Server:
    def __init__(self, w, name, binary, extra=(), env=None):
        self.data, self.log, self.binary = os.path.join(w, name), os.path.join(w, name + ".log"), binary
        # libfaketime needs a glibc build; the shipped one is musl's. One
        # arena, so that memory each worker thread's arena keeps for itself
        # does not look like the server's growth.
        self.env = {**os.environ, "GLIBC_TUNABLES": "glibc.malloc.arena_max=1", **(env or {})}
        self.token = run([binary, "admin", "token", "--data", self.data, "--name", "run", "--role", "admin"],
                         env=self.env).stdout.strip()
        run([binary, "admin", "user", "ada", "--data", self.data, "--role", "admin"], input=PASSWORD + "\n", env=self.env)
        self.p = subprocess.Popen([binary, "serve", "--listen", "127.0.0.1:0", "--data", self.data,
                                   "--quiet", "--history-by", "site", *extra], stdout=subprocess.PIPE, env=self.env,
                                  stderr=open(self.log, "a"), text=True)
        self.url = self.p.stdout.readline().strip().rsplit(" ", 1)[-1]
        self.bad, self.done = {}, {}

    def call(self, what, method, path, body=None, ok=(200, 201, 204)):
        req = urllib.request.Request(self.url + path, method=method,
                                     data=None if body is None else json.dumps(body).encode(),
                                     headers={"Authorization": "Bearer " + self.token, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                s, b = r.status, r.read()
        except urllib.error.HTTPError as e:
            s, b = e.code, e.read()
        except OSError as e:
            s, b = 0, str(e).encode()
        self.done[what] = self.done.get(what, 0) + 1
        if s not in ok:
            k = f"{what}: {s} {b[:120].decode(errors='replace')}"
            self.bad[k] = self.bad.get(k, 0) + 1
        try:
            return s, json.loads(b)
        except ValueError:
            return s, b


def load(binary, s, devices, every, seconds, seed, waiters=0, says=0, env=None):
    return subprocess.Popen([binary, "--url", s.url, "--token", s.token, "--devices", str(devices), "--every", str(every),
                             "--says-every", str(says or every), "--seconds", str(seconds), "--seed", str(seed),
                             "--panel-every", "5", "--preview", "8", "--threads", "32", "--waiters", str(waiters)],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env={**os.environ, **(env or {})})


def new_key():
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    return Ed25519PrivateKey.generate().public_key().public_bytes_raw().hex()


def operator(s, stop, rng, enroll):
    """The fleet's operator."""
    n, conf = 0, None
    s.call("alert rule", "POST", "/api/v1/alert-rules", {"name": "off", "kind": "device.offline", "minutes": 0, "targets": []})
    s.call("alert rule", "POST", "/api/v1/alert-rules", {"name": "bad", "kind": "rollout.halted", "minutes": 0, "targets": []})
    while not stop.wait(rng.uniform(0.5, 1.5)):
        n += 1
        ids = s.call("list", "GET", "/api/v1/devices?sort=status&offset=0&limit=100")[1]
        ids = [d["id"] for d in ids["devices"]] if isinstance(ids, dict) else []
        if ids:
            d = rng.choice(ids)
            s.call("device page", "GET", f"/api/v1/devices/{d}")
            s.call("label", "PATCH", f"/api/v1/devices/{d}", {"labels": {"site": rng.choice("abc"), "n": str(n)}}, (200, 404))
        # A device that comes and goes.
        st, v = s.call("enroll", "POST", "/api/v1/enroll", {"token": enroll, "public_key": new_key(), "name": f"tmp-{n}",
                                                            "arch": "x86_64", "version": "1"})
        if st in (200, 201):
            s.call("delete", "DELETE", f"/api/v1/devices/{v['device']}")
        st, v = s.call("token", "POST", "/api/v1/enroll-tokens", {"name": f"t{n}"})
        if st == 201:
            s.call("token", "DELETE", f"/api/v1/enroll-tokens/{v['id']}")
        s.call("sign in", "POST", "/api/v1/session", {"user": "ada", "password": PASSWORD} if n % 10 == 0 else {"token": s.token})
        if n % 5 == 0:
            s.call("bulk label", "POST", "/api/v1/devices/bulk", {"selector": {}, "labels": {"batch": str(n)}})
        if n % 20 == 0:
            conf = configure(s, conf, n, {})
        # The newest 100 rollouts and 200 bulk actions are kept: these fill
        # them within the warm-up.
        if n % 25 == 0:
            # Its devices never update: it times out and goes back.
            s.call("rollout", "POST", "/api/v1/rollouts", {"package": "meter", "version": "2.0.0", "selector": {}, "canary": 100,
                                                           "soak": 5, "timeout": 120}, (201, 409))
        if n % 14 == 0:
            s.call("restart all", "POST", "/api/v1/actions", {"action": "restart-plugin", "plugin": "meter", "selector": {}})
        if n % 300 == 0:
            s.call("export", "GET", "/api/v1/events/export")
            s.call("backup", "GET", "/api/v1/backup")
            s.call("report", "GET", "/api/v1/sites/report?month=" + time.strftime("%Y-%m"), ok=(200, 404))


def configure(s, conf, n, selector):
    body = {"content": f"n = {n}\n", "note": f"run {n}"}
    if conf:
        s.call("config", "POST", f"/api/v1/configs/{conf}/revisions", body)
        return conf
    st, v = s.call("config", "POST", "/api/v1/configs", {"plugin": "meter", "file": "meter.toml", "selector": selector, **body})
    return v["id"] if st == 201 else None


def updater(s, stop, rng):
    """Updates, configures and restarts the real device's `meter`."""
    n, conf, version = 0, None, "2.0.0"
    while not stop.wait(rng.uniform(15, 25)):
        n += 1
        if n % 3 == 0:
            r = s.call("rollout", "POST", "/api/v1/rollouts", {"package": "meter", "version": version, "selector": {},
                                                               "soak": 5, "timeout": 60, "max_restarts": 9}, (201, 409))
            if r[0] == 201:
                version = {"1.0.0": "2.0.0", "2.0.0": "1.0.0"}[version]
        elif n % 3 == 1:
            conf = configure(s, conf, n, {})
        else:
            s.call("restart", "POST", "/api/v1/actions", {"action": "restart-plugin", "plugin": "meter", "selector": {}},
                   (201, 404))


def children(pid):
    try:
        return [int(x) for t in os.listdir(f"/proc/{pid}/task")
                for x in open(f"/proc/{pid}/task/{t}/children").read().split()]
    except OSError:
        return []


def cmdline(pid):
    try:
        return open(f"/proc/{pid}/cmdline").read().replace("\0", " ")
    except OSError:
        return ""


def killer(daemon, stop, rng, count):
    """Kills `noisy` and `quiet`, never the one the rollouts update."""
    while not stop.wait(rng.uniform(5, 25)):
        pids = [p for p in children(daemon.pid) if "/meter/" not in os.path.realpath(f"/proc/{p}/exe")]
        if pids:
            try:
                os.kill(rng.choice(pids), signal.SIGKILL)
                count[0] += 1
            except OSError:
                pass


def package(w, es, testee, name, version, args):
    src = os.path.join(w, f"{name}-{version}")
    os.makedirs(src)
    shutil.copy(testee, os.path.join(src, name))
    with open(os.path.join(src, "slot.toml"), "w") as f:
        f.write(f'name = "{name}"\nversion = "{version}"\nexec = "{name}"\nargs = {json.dumps(args)}\n')
    run([es, "pack", src, "-o", src + ".slot", "--sign", "release.key"], cwd=w)
    return src + ".slot"


def sample(pid, folder):
    try:
        st = {k: int(v.split()[0]) for k, v in (ln.split(":", 1) for ln in open(f"/proc/{pid}/status"))
              if k in ("VmRSS", "Threads")}
        fds = len(os.listdir(f"/proc/{pid}/fd"))
    except (OSError, KeyError):
        return None
    size = 0
    for base, _, files in os.walk(folder):
        for f in files:
            try:
                size += os.lstat(os.path.join(base, f)).st_size
            except OSError:
                pass
    return {"rss_kb": st["VmRSS"], "threads": st["Threads"], "fds": fds, "disk_kb": size // 1024,
            "zombies": sum(1 for c in children(pid) if ") Z " in open(f"/proc/{c}/stat").read()) if children(pid) else 0}


def own_network():
    """A network namespace with a loopback of its own (root): the counter
    below is then this run's, not every program's on the machine."""
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.unshare(0x40000000) != 0:  # CLONE_NEWNET
        return False
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        fcntl.ioctl(s, 0x8914, struct.pack("16sH14x", b"lo", 0x1 | 0x40))  # SIOCSIFFLAGS: up, running
    return True


def dropped():
    """Connections the kernel dropped because an accept queue was full."""
    a, b = [ln.split() for ln in open("/proc/net/netstat") if ln.startswith("TcpExt:")]
    return int(dict(zip(a, b))["ListenOverflows"])


def slope(points):
    """Least squares, per hour."""
    n = len(points)
    if n < 3:
        return 0.0
    mx, my = sum(p[0] for p in points) / n, sum(p[1] for p in points) / n
    d = sum((x - mx) ** 2 for x, _ in points)
    return sum((x - mx) * (y - my) for x, y in points) / d * 3600 if d else 0.0


def verdict(series, warmup):
    out = {}
    for who, rows in series.items():
        late = [r for r in rows if r["t"] >= warmup]
        if not late:
            continue
        k = max(1, len(late) // 10)
        o = {}
        for key in ("rss_kb", "fds", "threads", "disk_kb", "zombies"):
            v = [r[key] for r in late]
            third = max(1, len(v) // 3)
            o[key] = {"first": round(sum(v[:k]) / k), "last": round(sum(v[-k:]) / k),
                      "first_median": statistics.median(v[:third]), "last_median": statistics.median(v[-third:]), "min": min(v), "max": max(v),
                      "per_hour": round(slope([(r["t"], r[key]) for r in late]), 1)}
        out[who] = o
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seconds", type=int, default=4800)
    p.add_argument("--warmup", type=int, default=3300)
    p.add_argument("--sample", type=int, default=60)
    p.add_argument("--devices", type=int, default=1000)
    p.add_argument("--fast", type=int, default=30, help="the fleet's clock")
    p.add_argument("--jump", type=int, default=6 * 3600, help="s; the calendar's clock, every --jump-every s")
    p.add_argument("--jump-every", type=int, default=1)
    p.add_argument("--only", choices=("calendar",))
    p.add_argument("--growth", type=float, default=5.0, help="percent of RSS after the warm-up")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--no-build", action="store_true")
    p.add_argument("--out")
    p.add_argument("--rows", help="every sample, a JSON line each, as it is taken")
    a = p.parse_args()
    if not a.no_build:
        run(["cargo", "build", "-q", "--release", "-p", "edgeslotd", "-p", "edgeslot-tool", "-p", "edgeslot-fleet",
             "--bins", "--example", "fleet_load"], cwd=ROOT)
    fake = glob.glob("/usr/lib/*/faketime/libfaketimeMT.so.1")
    if not fake:
        raise SystemExit("long_run: apt-get install libfaketime")
    own_net = own_network()
    w = tempfile.mkdtemp(prefix="es-long-")
    os.chmod(w, 0o755)
    b = os.path.join(w, "bin")
    os.makedirs(b)
    for f in ("edgeslotd", "edgeslot-testee", "edgeslot", "edgeslot-fleet", "examples/fleet_load"):
        shutil.copy(os.path.join(REL, f), b)
    es, testee, tool, fleet, fl = (os.path.join(b, f) for f in
                                   ("edgeslotd", "edgeslot-testee", "edgeslot", "edgeslot-fleet", "fleet_load"))
    rng, stop, procs, threads, kills = random.Random(a.seed), threading.Event(), [], [], [0]
    series, t0, jumps, errors = {}, time.monotonic(), 0, []
    rows = open(a.rows, "w") if a.rows else None
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
    try:
        run([es, "keygen", "release"], cwd=w)
        trust, repo = os.path.join(w, "trusted"), os.path.join(w, "repo")
        os.makedirs(trust)
        shutil.copy(os.path.join(w, "release.pub"), trust)
        slots = [package(w, es, testee, "meter", "1.0.0", ["sleep"]), package(w, es, testee, "meter", "2.0.0", ["sleep"]),
                 package(w, es, testee, "noisy", "1.0.0", ["crash", "45000"]), package(w, es, testee, "quiet", "1.0.0", ["sleep"])]
        for x in slots:
            run([tool, "repo", "add", repo, x, "--sign", os.path.join(w, "release.key"), "--channel", "stable"])
        def clock(name, ahead):
            path = os.path.join(w, name + ".clock")
            with open(path + ".new", "w") as f:
                f.write(f"+{ahead}\n")
            os.replace(path + ".new", path)
            return {"LD_PRELOAD": fake[0], "FAKETIME_TIMESTAMP_FILE": path, "DONT_FAKE_MONOTONIC": "1",
                    "FAKETIME_DONT_FAKE_MONOTONIC": "1"}
        fast = {**clock("fast", 0), "FAKETIME_CACHE_DURATION": "1"}
        jumping = {**clock("jumping", 0), "FAKETIME_NO_CACHE": "1"}
        packages = ["--repo", repo, "--trust", trust, "--repo-every", "30", "--history-every", "60"]
        cal = Server(w, "calendar", fleet, ["--history-every", "60"], jumping)
        procs.append(cal.p)
        servers, loads = {"calendar": cal}, {}
        watch = {"calendar server": (cal.p.pid, cal.data)}
        cal.call("alert rule", "POST", "/api/v1/alert-rules", {"name": "off", "kind": "device.offline", "minutes": 0, "targets": []})

        left = int(a.seconds)
        loads["calendar"] = load(fl, cal, 100, 2, left, 2, waiters=20, env=jumping)
        procs.append(loads["calendar"])
        if not a.only:
            s = Server(w, "fleet", fleet, packages, fast)
            procs.append(s.p)
            own = Server(w, "own", fleet, packages)
            procs.append(own.p)
            servers.update(fleet=s, own=own)
            enroll = s.call("token", "POST", "/api/v1/enroll-tokens", {"name": "tmp"})[1]["token"]
            real = own.call("token", "POST", "/api/v1/enroll-tokens", {"name": "real", "labels": {"site": "a"}})[1]["token"]

            dev = os.path.join(w, "device")
            os.makedirs(os.path.join(dev, "slots"))
            os.chmod(dev, 0o755)
            daemon = subprocess.Popen([es, "run", os.path.join(dev, "slots"), "--state-dir", os.path.join(dev, "state")],
                                      stdout=subprocess.DEVNULL, stderr=open(os.path.join(w, "edgeslotd.log"), "a"))
            agent = subprocess.Popen([tool, "agent", "--every", "3", "--want", "meter,noisy,quiet",
                                      "--device", "real-1", "--fleet", own.url, "--enroll-token", real, "--repo", repo, "--trust", trust,
                                      "--cache", os.path.join(dev, "cache"), "--root", os.path.join(dev, "slots"),
                                      "--device-key", os.path.join(dev, "key", "device.key")],
                                     stdout=subprocess.DEVNULL, stderr=open(os.path.join(w, "agent.log"), "a"))
            procs += [daemon, agent]
            loads["fleet"] = load(fl, s, a.devices, 2, left, 1, waiters=min(300, a.devices), says=2 * a.fast, env=fast)
            procs.append(loads["fleet"])
            threads += [threading.Thread(target=operator, args=(s, stop, random.Random(a.seed + 1), enroll), daemon=True),
                        threading.Thread(target=updater, args=(own, stop, random.Random(a.seed + 3)), daemon=True),
                        threading.Thread(target=killer, args=(daemon, stop, random.Random(a.seed + 2), kills), daemon=True)]
            for t in threads:
                t.start()
            watch.update({"fleet server": (s.p.pid, s.data), "device server": (own.p.pid, own.data),
                          "edgeslotd": (daemon.pid, os.path.join(dev, "state")),
                          "agent": (agent.pid, os.path.join(dev, "cache"))})
        t0, before = time.monotonic(), dropped()
        next_sample, next_jump = a.sample, 60 if a.seconds > 600 else 20
        second = 0
        while (now := time.monotonic() - t0) < a.seconds - 5:
            if int(now) != second:
                second = int(now)
                clock("fast", second * (a.fast - 1))
            if now >= next_jump:
                next_jump += a.jump_every
                jumps += 1
                clock("jumping", jumps * a.jump)
            if now >= next_sample:
                next_sample += a.sample
                for who, (pid, folder) in watch.items():
                    r = sample(pid, folder)
                    if r is None:
                        errors.append(f"{who} ended after {now:.0f} s")
                        continue
                    r = {"t": round(now), **r}
                    series.setdefault(who, []).append(r)
                    if rows:
                        rows.write(json.dumps({"who": who, **r}) + "\n")
                        rows.flush()
                if errors:
                    break
            time.sleep(0.2)
        drops = dropped() - before
        stop.set()
        for t in threads:
            t.join(90)
        beats = {}
        for k, x in loads.items():
            try:
                r = json.loads(x.communicate(timeout=120)[0])
                beats[k] = {"latency_ms": r["latency_ms"], "errors": r["errors"], "heartbeats": r.get("heartbeats")}
            except (ValueError, subprocess.TimeoutExpired) as e:
                errors.append(f"load {k}: {e!r}")
        # What the calendar's months left.
        reports = sorted(x[:-5] for x in os.listdir(os.path.join(cal.data, "reports")) if x.endswith(".json")) \
            if os.path.isdir(os.path.join(cal.data, "reports")) else []
        verify = {}
        for name, x in servers.items():
            text = x.call("export", "GET", "/api/v1/events/export")[1]
            path = os.path.join(w, name + "-export.jsonl")
            with open(path, "wb") as f:
                f.write(text if isinstance(text, bytes) else json.dumps(text).encode())
            v = subprocess.run([tool, "verify-events", path], capture_output=True, text=True)
            verify[name] = {"ok": v.returncode == 0, "said": (v.stdout + v.stderr).strip()[-160:]}
        logs = {n: open(os.path.join(w, n + ".log"), errors="replace").read().splitlines() for n in
                (*servers, *(() if a.only else ("edgeslotd", "agent")))}
        rotated = {n: sorted(os.path.basename(x) for x in glob.glob(os.path.join(d, "events*.jsonl")))
                   for n, d in ((n, x.data) for n, x in servers.items())}
        installed, state = 0, {}
        if not a.only:
            installed = sum("installed meter" in x for x in logs["agent"])
            try:
                state = json.load(open(os.path.join(dev, "slots", "meter", "run.json")))
            except OSError as e:
                state = {"state": str(e)}
    finally:
        stop.set()
        for x in reversed(procs):
            if x.poll() is None:
                x.terminate()
        for x in procs:
            try:
                x.wait(20)
            except subprocess.TimeoutExpired:
                x.kill()
        if not os.environ.get("KEEP"):
            shutil.rmtree(w, ignore_errors=True)
    grew = verdict(series, a.warmup)
    checks = {"every process lived": not errors, "both event logs verify": all(v["ok"] for v in verify.values()),
              "the operators' requests were answered": not any(x.bad for x in servers.values()), "months were frozen": bool(reports) or jumps * a.jump < 40 * 86400,
              "no connection was dropped": drops == 0}
    if not a.only:
        checks.update({"the device was updated": installed >= 1, "plugins were killed": kills[0] > 0})
    for who, o in grew.items():
        first, last = o["rss_kb"]["first"], o["rss_kb"]["last"]
        checks[f"{who}: memory does not grow"] = last - first <= max(first * a.growth / 100, 1024)
        checks[f"{who}: open files do not grow"] = o["fds"]["last_median"] <= o["fds"]["first_median"] + 5
        checks[f"{who}: threads do not grow"] = o["threads"]["last_median"] <= o["threads"]["first_median"] + 2
        checks[f"{who}: no zombies stay"] = o["zombies"]["last"] == 0
    seen = {}
    for n, ls in logs.items():
        for x in ls:
            k = n + ": " + "".join("#" if c.isdigit() else c for c in x)[:110]
            seen[k] = seen.get(k, 0) + 1
    res = {"step": "faz-39/03-uzun-kosu", "machine": f"{platform.machine()} container", "board": "not measured",
           "parts": a.only or "all", "seconds": a.seconds, "jump_every_s": a.jump_every, "warmup_s": a.warmup, "devices": a.devices, "fleet_hours": round(a.seconds * a.fast / 3600, 1), "calendar_days": round(jumps * a.jump / 86400, 1),
           "months_frozen": reports, "plugins_killed": kills[0], "updates": installed, "meter": state.get("state"),
           "passed": all(checks.values()), "checks": checks, "after_warmup": grew, "heartbeats": beats, "done": {n: x.done for n, x in servers.items()},
           "refused": {k: v for x in servers.values() for k, v in x.bad.items()}, "event_logs": verify, "rotated": rotated, "errors": errors, "own_network": own_net, "connections_dropped": drops,
           "said": dict(sorted(seen.items(), key=lambda x: -x[1])[:25]),
           "every_tenth_sample": {k: v[::max(1, len(v) // 20)] for k, v in series.items()}}
    text = json.dumps(res, indent=1)
    print(text)
    if a.out:
        with open(a.out, "w") as f:
            f.write(text + "\n")
    for k, v in checks.items():
        print(f"long_run: {'ok  ' if v else 'FAIL'} {k}", file=sys.stderr)
    sys.exit(0 if res["passed"] else 1)


if __name__ == "__main__":
    main()
