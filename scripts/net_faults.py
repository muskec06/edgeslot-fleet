#!/usr/bin/env python3
"""A bad network and a wrong clock between a device and its server
(faz-40/00). Real release binaries, no VM.

  network  the agent reaches the server and the package repository through
           a proxy that is slow and drops connections, cuts every download
           after 1 MB, swallows everything without a word, or refuses; and
           the server itself goes away. The plugin keeps running, updates
           arrive (a cut download is resumed) and the device is back by
           itself
  clock    agents whose clock says 1970, 400 days ago or 400 days ahead
           (libfaketime) enroll, are online, update, and their field data
           lies at the right time; a clock set back while the agent runs;
           a server's time signed by another key is not believed; and the
           server's own clock jumps a year ahead and back again
  herd     1000 and 5000 devices, the server away for 10 s: how it answers
           when all are back

The faults are the connections' (TCP), not the packets': this kernel has no
netem. Usage: python3 scripts/net_faults.py [--only network,clock,herd]
[--out FILE] [--no-build]. Needs libfaketime (apt) for the clock part.
x86; board: not measured.
"""
import argparse
import glob
import http.server
import json
import os
import random
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from disk_full import REL, ROOT, Server, run, until  # noqa: E402

# The kernel stamps files with the real time whatever libfaketime says, so
# the plugin stamps its values as the device's clock would (`off`, seconds,
# which Device writes once the plugin's folder is there).
VALUE = ('[ -f off ] && printf \'{"v": %d}\' $i > .p && touch -d "@$(($(date +%s) + $(cat off)))" .p '
         '&& mv .p .edgeslot-preview.json')


class Proxy:
    """TCP to 127.0.0.1:`port` with a fault that can be changed."""

    def __init__(self, port):
        self.port, self.mode, self.down, self.rng = port, "ok", 0, random.Random(1)
        self.held = []
        self.l = socket.create_server(("127.0.0.1", 0), backlog=256)
        self.url = f"http://127.0.0.1:{self.l.getsockname()[1]}"
        threading.Thread(target=self.accept, daemon=True).start()

    def accept(self):
        while True:
            c, _ = self.l.accept()
            threading.Thread(target=self.serve, args=(c,), daemon=True).start()

    def serve(self, c):
        mode = self.mode
        if mode == "refuse" or (mode == "slow" and self.rng.random() < 0.3):
            return c.close()
        if mode == "hole":
            return self.held.append(c)
        try:
            u = socket.create_connection(("127.0.0.1", self.port), 5)
        except OSError:
            return c.close()
        threading.Thread(target=self.pump, args=(c, u, mode, False), daemon=True).start()
        self.pump(u, c, mode, True)

    def pump(self, a, b, mode, down):
        n = 0
        try:
            while d := a.recv(16384):
                if self.mode == "hole":
                    return self.held.extend((a, b))
                if mode == "slow":
                    time.sleep(0.15 if n == 0 else len(d) / 200_000)
                b.sendall(d)
                n += len(d)
                if down:
                    self.down += len(d)
                if down and mode == "cut" and n > 1_000_000:
                    break
        except OSError:
            pass
        for s in (a, b):
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass


class Files(http.server.SimpleHTTPRequestHandler):
    """The repository, with byte ranges as every real web server has."""

    def do_GET(self):
        try:
            with open(self.translate_path(self.path), "rb") as f:
                b = f.read()
        except OSError:
            return self.send_error(404)
        r = self.headers.get("Range", "")
        if r.startswith("bytes="):
            x, _, y = r[6:].partition("-")
            x, y = int(x), int(y or len(b) - 1)
            part = b[x:y + 1]
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {x}-{x + len(part) - 1}/{len(b)}")
        else:
            part = b
            self.send_response(200)
        self.send_header("Content-Length", str(len(part)))
        self.end_headers()
        try:
            self.wfile.write(part)
        except OSError:
            pass

    def log_message(self, *a):
        pass


class Lab:
    """A server, a repository over HTTP and devices."""

    def __init__(self, a, w, server=None):
        self.a, self.w, self.procs, self.logs = a, w, [], []
        self.s = Server(server or a.server, os.path.join(w, "fleet"))
        self.s.start()
        self.key, self.trust, self.repo = (os.path.join(w, x) for x in ("rel", "trust", "repo"))
        run([a.runtime, "keygen", self.key])
        os.mkdir(self.trust)
        shutil.copy(self.key + ".pub", self.trust)
        self.first = self.pack(1, 50_000)
        self.web = http.server.ThreadingHTTPServer(
            ("127.0.0.1", 0), lambda *x: Files(*x, directory=self.repo))
        threading.Thread(target=self.web.serve_forever, daemon=True).start()
        self.repo_port = self.web.server_address[1]
        self.enroll = self.s.call("POST", "/api/v1/enroll-tokens", {"name": "d"})[1]["token"]

    def pack(self, n, size):
        src = os.path.join(self.w, f"meter-{n}")
        os.makedirs(src)
        with open(os.path.join(src, "slot.toml"), "w") as f:
            f.write(f'name = "meter"\nversion = "{n}.0.0"\nexec = "run.sh"\n\n[fleet]\npreview = ["v"]\n')
        with open(os.path.join(src, "run.sh"), "w") as f:
            f.write(f"#!/bin/sh\ni=0\nwhile :; do i=$((i + 1)); {VALUE}; sleep 0.5; done\n")
        os.chmod(os.path.join(src, "run.sh"), 0o755)
        with open(os.path.join(src, "data.bin"), "wb") as f:
            f.write(os.urandom(size))
        slot = os.path.join(self.w, f"{n}.slot")
        run([self.a.runtime, "pack", src, "-o", slot, "--sign", self.key + ".key"])
        run([self.a.tool, "repo", "add", self.repo, slot, "--sign", self.key + ".key"])
        return slot

    def device(self, name, fleet, repo, env=None, off=0):
        return Device(self, name, fleet, repo, env, off)

    def close(self):
        for p in self.procs:
            p.kill()
            p.wait()
        self.web.shutdown()
        self.s.kill()


class Device:
    def __init__(self, lab, name, fleet, repo, env, off=0):
        self.lab, self.name, self.dir = lab, name, os.path.join(lab.w, name)
        a = lab.a
        self.slots, self.state = os.path.join(self.dir, "slots"), os.path.join(self.dir, "state")
        os.makedirs(self.slots, exist_ok=True)
        run([a.runtime, "install", lab.first, "--root", self.slots, "--trust", lab.trust])
        # Not on the device's own disk, which may be the broken one.
        self.log, self.env = os.path.join(lab.w, name + "-device.log"), {**os.environ, **(env or {})}
        self.work = os.path.join(self.state, "meter", "work")
        self.urls, self.off, self.procs = (fleet, repo), off, []
        self.start()

    def start(self):
        a, lab = self.lab.a, self.lab
        out = open(self.log, "a")
        rt = os.path.join(self.dir, "run")
        self.daemon = subprocess.Popen([a.runtime, "run", self.slots, "--state-dir", self.state, "--runtime-root", rt],
                                       stdout=out, stderr=out, env=self.env)
        until(lambda: os.path.isdir(self.work), 10)
        if self.off is not None:
            with open(os.path.join(self.work, "off"), "w") as f:
                f.write(f"{self.off}\n")
                f.flush()
                os.fsync(f.fileno())
            self.off = None
        fleet, repo = self.urls
        self.agent = subprocess.Popen(
            [a.tool, "agent", "--repo", repo, "--every", "2", "--trust", lab.trust, "--cache", os.path.join(self.dir, "cache"),
             "--root", self.slots, "--runtime-root", rt, "--fleet", fleet, "--enroll-token", lab.enroll, "--device", self.name,
             "--device-key", os.path.join(self.dir, "device.key"), "--state-dir", self.state], stdout=out, stderr=out, env=self.env)
        self.procs = [self.daemon, self.agent]
        lab.procs += self.procs

    def version(self):
        return os.path.basename(os.readlink(os.path.join(self.slots, "meter", "current")))

    def pid(self):
        try:
            with open(os.path.join(self.slots, "meter", "run.json")) as f:
                return json.load(f).get("pid")
        except (OSError, ValueError):
            return None

    def said(self):
        with open(self.log) as f:
            return f.read()

    def row(self):
        v = self.lab.s.call("GET", "/api/v1/devices")[1]
        return next((d for d in v["devices"] if d["name"] == self.name), None) if isinstance(v, dict) else None

    def beat_since(self, t):
        r = self.row()
        return bool(r) and r["last_seen"] > t


class Rows(list):
    def __call__(self, name, ok, note=""):
        self.append({"check": name, "ok": bool(ok), "note": str(note)})
        print(f"net_faults: {'ok  ' if ok else 'FAIL'} {name} {note}", file=sys.stderr, flush=True)


def timed(f, secs):
    t = time.monotonic()
    ok = until(f, secs)
    return bool(ok), round(time.monotonic() - t, 1)


def network_part(a, w, check, out):
    lab = Lab(a, w)
    try:
        api, files = Proxy(lab.s.port), Proxy(lab.repo_port)
        d = lab.device("net", api.url, files.url)
        check("network: enrolled through the proxy", until(lambda: d.beat_since(0), 20))

        def mode(m):
            api.mode = files.mode = m

        mode("slow")
        lab.pack(2, 1_000_000)
        ok, t = timed(lambda: d.version() == "2.0.0", 90)
        check("network: slow and dropping connections: the update arrives", ok, f"{t} s")

        mode("cut")
        files.down = 0
        slot = lab.pack(3, 6_000_000)
        size = os.path.getsize(slot)
        ok, t = timed(lambda: d.version() == "3.0.0", 90)
        check("network: every download cut at 1 MB: the update arrives", ok, f"{t} s")
        check("network: ... resumed, not begun again", files.down < 1.5 * size,
              f"{files.down / 1e6:.1f} MB for a package of {size / 1e6:.1f} MB")
        mode("ok")
        check("network: heartbeats go on", until(lambda t=time.time(): d.beat_since(t + 1), 20))

        for m, secs in (("hole", 35), ("refuse", 10)):
            time.sleep(2)
            pid = d.pid()
            mode(m)
            time.sleep(secs)
            check(f"network: {m} for {secs} s: the plugin runs on", pid and d.pid() == pid, f"pid {pid}")
            back = time.time()
            mode("ok")
            ok, t = timed(lambda: d.beat_since(back), 90)
            check(f"network: {m}: back by itself", ok and t < 45, f"{t} s")
            out[f"back_after_{m}_s"] = t
        pid = d.pid()
        lab.s.kill()
        time.sleep(8)
        lab.s.start()
        back = time.time()
        ok, t = timed(lambda: d.beat_since(back), 60)
        check("network: the server killed and started: back by itself", ok and d.pid() == pid, f"{t} s")
        lab.pack(4, 1000)
        ok, t = timed(lambda: d.version() == "4.0.0", 30)
        check("network: updates go on", ok, f"{t} s")
    finally:
        lab.close()


def clock_part(a, w, check, out):
    fake = glob.glob("/usr/lib/*/faketime/libfaketimeMT.so.1")
    if not fake:
        return check("clock: libfaketime is installed (apt-get install libfaketime)", False)
    lab = Lab(a, w)
    try:
        now = int(time.time())

        def env(offset, name):
            path = os.path.join(w, name + ".clock")
            with open(path + ".new", "w") as f:
                f.write(f"{offset:+d}\n")
            os.replace(path + ".new", path)
            return {"LD_PRELOAD": fake[0], "FAKETIME_TIMESTAMP_FILE": path, "DONT_FAKE_MONOTONIC": "1",
                    "FAKETIME_DONT_FAKE_MONOTONIC": "1", "FAKETIME_NO_CACHE": "1"}
        repo = f"http://127.0.0.1:{lab.repo_port}"
        cases = {"1970": -(now - 60), "400-days-behind": -400 * 86400, "400-days-ahead": 400 * 86400, "right": 0}
        devs = {n: lab.device(n, lab.s.url, repo, env(o, n), o) for n, o in cases.items()}
        for n, d in devs.items():
            ok, t = timed(lambda: (d.row() or {}).get("online"), 20)
            check(f"clock {n}: enrolled and online", ok, f"{t} s")
        lab.pack(2, 1000)
        for n, d in devs.items():
            ok, t = timed(lambda: d.version() == "2.0.0", 30)
            check(f"clock {n}: updated", ok, f"{t} s")
        time.sleep(6)
        for n, d in devs.items():
            pts = lab.s.call("GET", f"/api/v1/devices/{d.row()['id']}/preview?plugin=meter&key=v&span=1h")[1]
            pts = pts.get("points", []) if isinstance(pts, dict) else []
            check(f"clock {n}: its field data is at the right time",
                  pts and abs(pts[-1]["time"] - time.time()) < 700, pts[-1:])
        # Set back while it runs, as when a wrong NTP server is believed.
        d = devs["right"]
        for name, off in (("set back a year", -365 * 86400), ("and right again", 0)):
            env(off, "right")
            t0 = time.time() + 1
            ok, t = timed(lambda: d.beat_since(t0 + 1), 30)
            check(f"clock: {name} while the agent runs: heartbeats go on", ok, f"{t} s")
        # A server that is not the one it enrolled at names a time.
        other = Server(a.server, os.path.join(w, "other"))
        other.start()
        gate = Proxy(lab.s.port)
        x = lab.device("believer", gate.url, repo, env(-400 * 86400, "believer"))
        until(lambda: (x.row() or {}).get("online"), 20)
        x.agent.kill()
        x.agent.wait()
        gate.port = other.port
        log = os.path.join(w, "believer.log")
        with open(log, "w") as f:
            p = subprocess.Popen(x.agent.args, stdout=f, stderr=f, env={**os.environ, **env(-400 * 86400, "believer")})
            lab.procs.append(p)
            said = until(lambda: "not signed by its known key" in open(log).read(), 15)
        check("clock: a time another server signed is not believed", said)
        other.kill()
        server_clock(a, w, check, env, fake[0])
        out["clock_offsets_s"] = cases
    finally:
        lab.close()


def server_clock(a, w, check, env, fake):
    """The server's own clock a year ahead, then right again."""
    os.mkdir(os.path.join(w, "sc"))
    wrap = os.path.join(w, "server.sh")
    vars_ = {**env(0, "server"), "LD_PRELOAD": fake}
    with open(wrap, "w") as f:
        f.write("#!/bin/sh\nexec env " + " ".join(f"{k}={v}" for k, v in vars_.items()) + f' {a.server} "$@"\n')
    os.chmod(wrap, 0o755)
    lab = Lab(a, os.path.join(w, "sc"), wrap)
    try:
        d = lab.device("d", lab.s.url, f"http://127.0.0.1:{lab.repo_port}")
        until(lambda: (d.row() or {}).get("online"), 20)
        for name, off in (("a year ahead", 365 * 86400), ("right again", 0)):
            env(off, "server")
            t0 = time.time() + off
            ok, t = timed(lambda: d.row()["online"] and t0 + 2 < d.row()["last_seen"] < t0 + 60, 30)
            check(f"clock: the server's clock {name}: its devices stay", ok, f"{t} s")
        lab.pack(2, 1000)
        ok, t = timed(lambda: d.version() == "2.0.0", 20)
        check("clock: ... and update", ok, f"{t} s")
    finally:
        lab.close()


def herd_part(a, w, check, out):
    for n in (1000, 5000):
        s = Server(a.server, os.path.join(w, f"herd-{n}"))
        s.start()
        load = subprocess.Popen([os.path.join(REL, "examples", "fleet_load"), "--url", s.url, "--token", s.token, "--devices",
                                 str(n), "--every", "10", "--seconds", "45", "--warmup", "10", "--panel-every", "0",
                                 "--threads", "256", "--waiters", str(n // 2)], stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, text=True)
        try:
            online = lambda: s.call("GET", "/api/v1/summary")[1]  # noqa: E731
            until(lambda: isinstance(online(), dict) and online().get("devices") == n, 60)
            time.sleep(12)
            s.kill()
            time.sleep(10)
            back = time.time()
            s.start()
            worst, stop = [0.0], time.monotonic() + 15
            while time.monotonic() < stop:
                t = time.monotonic()
                try:
                    urllib.request.urlopen(s.url + "/healthz", timeout=20).read()
                except OSError:
                    pass
                worst[0] = max(worst[0], (time.monotonic() - t) * 1000)
                time.sleep(0.02)
            rows = s.call("GET", "/api/v1/devices")[1]["devices"]
            heard = sum(d["last_seen"] >= int(back) for d in rows)
            check(f"herd {n}: every device heard within 15 s of the server's return", heard == n, f"{heard}")
            check(f"herd {n}: the server answers meanwhile", worst[0] < 500, f"longest answer {worst[0]:.0f} ms")
            r = json.loads(load.communicate(timeout=120)[0])
            check(f"herd {n}: only the requests of the outage failed", set(r["errors"]) <= {"0"}, r["errors"])
            out[f"herd_{n}"] = {"longest_answer_ms": round(worst[0], 1), "latency_ms": r["latency_ms"], "errors": r["errors"]}
        finally:
            load.kill()
            load.wait()
            s.kill()


PARTS = {"network": network_part, "clock": clock_part, "herd": herd_part}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=",".join(PARTS))
    ap.add_argument("--out")
    ap.add_argument("--server", default=os.path.join(REL, "edgeslot-fleet"))
    ap.add_argument("--runtime", default=os.path.join(REL, "edgeslotd"))
    ap.add_argument("--tool", default=os.path.join(REL, "edgeslot"))
    ap.add_argument("--no-build", action="store_true")
    a = ap.parse_args()
    if not a.no_build:
        run(["cargo", "build", "-q", "--release", "-p", "edgeslot-fleet", "-p", "edgeslotd", "-p", "edgeslot-tool",
             "--bins", "--example", "fleet_load"], cwd=ROOT)
    check, out, t0 = Rows(), {}, time.monotonic()
    w = tempfile.mkdtemp(prefix="es-net-")
    os.chmod(w, 0o755)  # plugins run as users of their own
    try:
        # The network and the clock beside each other; the herd alone.
        parts = [p for p in a.only.split(",") if p != "herd"]
        ts = []
        for p in parts:
            os.mkdir(os.path.join(w, p))

            def go(p=p):
                try:
                    PARTS[p](a, os.path.join(w, p), check, out)
                except Exception as e:  # noqa: BLE001
                    check(f"{p}: ran to its end", False, repr(e))
            ts.append(threading.Thread(target=go))
            ts[-1].start()
        for t in ts:
            t.join()
        if "herd" in a.only.split(","):
            herd_part(a, w, check, out)
    finally:
        if os.environ.get("KEEP"):
            print(w, file=sys.stderr)
        else:
            shutil.rmtree(w, ignore_errors=True)
    passed = sum(r["ok"] for r in check)
    res = {"step": "faz-40/00-ag-ve-saat", "date": time.strftime("%Y-%m-%d"),
           "machine": f"{os.uname().machine}, {os.cpu_count()} CPUs; faults of connections, not packets; board: not measured",
           "seconds": round(time.monotonic() - t0), "passed": f"{passed}/{len(check)}", "checks": check, **out}
    if a.out:
        with open(a.out, "w") as f:
            json.dump(res, f, indent=2, ensure_ascii=False)
            f.write("\n")
    print(f"net_faults: {passed}/{len(check)} in {res['seconds']} s")
    return 0 if passed == len(check) else 1


if __name__ == "__main__":
    sys.exit(main())
