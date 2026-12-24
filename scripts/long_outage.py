#!/usr/bin/env python3
"""A device out of reach for three days, and a connection that loses
packets (faz-41/01). Real release binaries, no VM.

  days   the device's network is gone while the clocks of device and server
         go on three days, an hour at a time (libfaketime); meanwhile an
         operator leaves a configuration, a rollout and a restart. The
         plugin runs on, one alert opens; back, the device catches up by
         itself and does not carry out the restart that has expired
  agent  the agent alone on a clock 2000 times as fast, its server and
         repository refusing: three days of rounds, one every 30 s. Its
         memory, files and threads stay, and it does not fill the journal
  loss   5 and 20 % of the packets each way dropped (nftables, in a network
         namespace): heartbeats, an update of 6 MB, a rollout

Usage: python3 scripts/long_outage.py [--only days,agent,loss] [--out FILE]
[--no-build] [--tool BIN]. Needs root, nft and libfaketime (apt).
Loss without delay: this kernel has no netem. x86; board: not measured.
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from disk_full import REL, ROOT, run, until  # noqa: E402
from net_faults import Lab, Proxy, Rows, timed  # noqa: E402

FAKE = (glob.glob("/usr/lib/*/faketime/libfaketimeMT.so.1") or [None])[0]
DAYS = 3


def days_part(a, w, check, out):
    path = os.path.join(w, "clock")

    def clock(offset):
        with open(path + ".new", "w") as f:
            f.write(f"{offset:+d}\n")
        os.replace(path + ".new", path)
        # The kernel stamps files with the real time; the plugin does as
        # the device's clock would (net_faults.VALUE).
        if d:
            with open(os.path.join(d.work, "off.new"), "w") as f:
                f.write(f"{offset}\n")
            os.replace(os.path.join(d.work, "off.new"), os.path.join(d.work, "off"))
    d = None
    clock(0)
    env = {"LD_PRELOAD": FAKE, "FAKETIME_TIMESTAMP_FILE": path, "DONT_FAKE_MONOTONIC": "1",
           "FAKETIME_DONT_FAKE_MONOTONIC": "1", "FAKETIME_NO_CACHE": "1"}
    wrap = os.path.join(w, "server.sh")
    with open(wrap, "w") as f:
        f.write("#!/bin/sh\nexec env " + " ".join(f"{k}={v}" for k, v in env.items()) + f' {a.server} "$@"\n')
    os.chmod(wrap, 0o755)
    lab = Lab(a, w, wrap)
    s = lab.s
    try:
        api, files = Proxy(s.port), Proxy(lab.repo_port)
        d = lab.device("gw", api.url, files.url, env, 0)
        until(lambda: d.row()["online"], 20)
        did = d.row()["id"]
        s.call("POST", "/api/v1/alert-rules", {"name": "off", "kind": "device.offline", "minutes": 5})
        pid = d.pid()
        api.mode = files.mode = "refuse"
        time.sleep(2)
        c = s.call("POST", "/api/v1/configs", {"plugin": "meter", "file": "m.toml", "selector": {}, "content": "a = 1\n"})[1]["id"]
        act = s.call("POST", "/api/v1/actions", {"selector": {}, "plugin": "meter", "action": "restart-plugin"})[1]
        lab.pack(2, 1000)
        st, r = s.call("POST", "/api/v1/rollouts", {"package": "meter", "version": "2.0.0"})
        check("days: configuration, restart and rollout left for it", st == 201 and act.get("id"), act)
        opened = 0
        for h in range(1, DAYS * 24 + 1):
            clock(h * 3600)
            time.sleep(1.1 if h < 5 else 0.3)
            opened = max(opened, len(s.call("GET", "/api/v1/alerts")[1]["open"]))
        kinds = [e["kind"] for e in s.call("GET", "/api/v1/events?limit=200")[1]["events"]]
        check("days: one alert, not one an hour", opened == 1 and kinds.count("alert.opened") <= 1,
              {k: kinds.count(k) for k in set(kinds)})
        check("days: the plugin ran on", pid and d.pid() == pid, pid)
        state = s.call("GET", f"/api/v1/rollouts/{r['id']}")[1]
        out["rollout_while_away"] = {"state": state["state"], "targets": state["targets"], "reason": state.get("reason")}
        api.mode = files.mode = "ok"
        t0 = time.time() + DAYS * 86400
        ok, t = timed(lambda: d.beat_since(t0), 60)
        check("days: back by itself", ok and t < 45, f"{t} s")
        ok, t = timed(lambda: d.version() == "2.0.0", 45)
        check("days: the update left for it arrives", ok, f"{t} s, {d.version()}")

        def applied():
            return all(x["state"] == "applied" for x in s.call("GET", f"/api/v1/configs/{c}")[1]["devices"])
        ok, t = timed(applied, 30)
        check("days: the configuration is applied", ok, f"{t} s")
        got = s.call("GET", f"/api/v1/actions/{act['id']}")[1]
        check("days: the restart has expired, the device did not make it",
              got.get("counts") == {"expired": 1} and "restart-plugin" not in d.said(), got.get("counts", got))
        # Two minutes after the device is back (alerts.rs, RESOLVE_AFTER).
        check("days: the alert is closed", until(lambda: not s.call("GET", "/api/v1/alerts")[1]["open"], 150))
        state = s.call("GET", f"/api/v1/rollouts/{r['id']}")[1]
        out["rollout_after"] = {"state": state["state"], "targets": state["targets"], "reason": state.get("reason")}

        def recent():
            p = s.call("GET", f"/api/v1/devices/{did}/preview?plugin=meter&key=v&span=1h")[1]["points"]
            return p and abs(p[-1]["time"] - time.time() - DAYS * 86400) < 400
        check("days: field data goes on at the right time", until(recent, 45))
        out["agent_log_lines"] = len(d.said().splitlines())
    finally:
        lab.close()


def usage(pid):
    with open(f"/proc/{pid}/status") as f:
        s = f.read()
    return {"rss_kb": int(re.search(r"VmRSS:\s+(\d+)", s)[1]), "threads": int(re.search(r"Threads:\s+(\d+)", s)[1]),
            "files": len(os.listdir(f"/proc/{pid}/fd"))}


def agent_part(a, w, check, out):
    fast, every = 2000, 30
    lab = Lab(a, w)
    try:
        d = lab.device("gw", lab.s.url, f"http://127.0.0.1:{lab.repo_port}")
        until(lambda: d.row()["online"], 20)
        d.agent.kill()
        d.agent.wait()
        lab.s.kill()
        lab.web.shutdown()
        lab.web.server_close()
        cmd = d.agent.args
        cmd[cmd.index("--every") + 1] = str(every)
        log = os.path.join(w, "agent.log")
        with open(log, "w") as f:
            p = subprocess.Popen(cmd, stdout=f, stderr=f, env={**os.environ, "LD_PRELOAD": FAKE, "FAKETIME": f"+0 x{fast}"})
        lab.procs.append(p)
        secs = DAYS * 86400 / fast
        time.sleep(secs / 5)
        first, n = usage(p.pid), len(open(log).read().splitlines())
        time.sleep(secs * 4 / 5)
        last = usage(p.pid)
        lines = open(log).read().splitlines()
        per_day = len(lines) / DAYS
        out["agent"] = {"after_14_hours": first, "after_3_days": last, "log_lines": len(lines), "log_lines_first_fifth": n,
                        "log_bytes": os.path.getsize(log), "last_lines": lines[-3:]}
        check("agent: alive after three days without its server", p.poll() is None)
        check("agent: memory, files and threads stay", last["rss_kb"] < first["rss_kb"] * 1.1 and last["files"] <= first["files"] + 1
              and last["threads"] <= first["threads"], {"first": first, "last": last})
        check("agent: it does not fill the journal", 0 < per_day < 200, f"{per_day:.0f} lines a day")
    finally:
        for p in lab.procs:
            p.kill()
            p.wait()


def drop(port, percent):
    rule = "meta l4proto tcp tcp {} {} numgen random mod 100 < {} counter drop\n"
    run(["nft", "-f", "-"], input="table ip es {}\ndelete table ip es\ntable ip es {\nchain i {\n"
        "type filter hook input priority 0;\n" + "".join(rule.format(x, p, percent) for p in port for x in ("dport", "sport"))
        + "}\n}\n")


def dropped():
    return sum(int(x) for x in re.findall(r"counter packets (\d+)", run(["nft", "list", "table", "ip", "es"])))


def loss_part(a, w, check, out):
    lab = Lab(a, w)
    try:
        # The device's connections; the operator's are left alone.
        api, files = Proxy(lab.s.port), Proxy(lab.repo_port)
        ports = [int(x.url.rsplit(":", 1)[1]) for x in (api, files)]
        d = lab.device("gw", api.url, files.url)
        until(lambda: d.row()["online"], 20)
        n = 2
        for percent in (5, 20):
            drop(ports, percent)
            lab.pack(n, 6_000_000)
            ok, t = timed(lambda: d.version() == f"{n}.0.0", 150)
            check(f"loss {percent} %: an update of 6 MB arrives", ok, f"{t} s")
            r = lab.s.call("POST", "/api/v1/rollouts", {"package": "meter", "version": f"{n - 1}.0.0", "soak": 2})[1]
            ok, t2 = timed(lambda: lab.s.call("GET", f"/api/v1/rollouts/{r['id']}")[1]["state"] == "done", 90)
            check(f"loss {percent} %: a rollout is done", ok, f"{t2} s")
            gaps, end, seen = [], time.monotonic() + 20, time.time()
            while time.monotonic() < end:
                x = d.row()
                gaps.append(time.time() - x["last_seen"])
                time.sleep(0.5)
            check(f"loss {percent} %: heartbeats go on", max(gaps) < 20, f"longest gap {max(gaps):.0f} s (one every 2 s)")
            k = dropped()
            check(f"loss {percent} %: packets were dropped", k > 20, k)
            out[f"loss_{percent}"] = {"update_s": t, "rollout_s": t2, "longest_gap_s": round(max(gaps), 1), "dropped": k}
            lab.s.call("PATCH", f"/api/v1/devices/{d.row()['id']}", {"pins": {}})
            n += 1
    finally:
        lab.close()


PARTS = {"days": days_part, "agent": agent_part, "loss": loss_part}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=",".join(PARTS))
    ap.add_argument("--out")
    ap.add_argument("--server", default=os.path.join(REL, "edgeslot-fleet"))
    ap.add_argument("--runtime", default=os.path.join(REL, "edgeslotd"))
    ap.add_argument("--tool", default=os.path.join(REL, "edgeslot"))
    ap.add_argument("--no-build", action="store_true")
    ap.add_argument("--part-out", help=argparse.SUPPRESS)
    a = ap.parse_args()
    if not FAKE:
        raise SystemExit("long_outage: apt-get install libfaketime")
    if not a.no_build:
        run(["cargo", "build", "-q", "--release", "-p", "edgeslot-fleet", "-p", "edgeslotd", "-p", "edgeslot-tool", "--bins"],
            cwd=ROOT)
    if a.part_out:  # one part, in its own network
        run(["python3", "-c", "import fcntl,socket,struct;"
             "fcntl.ioctl(socket.socket(), 0x8914, struct.pack('16sH14x', b'lo', 0x49))"])
        check, out = Rows(), {}
        w = tempfile.mkdtemp(prefix="es-away-")
        os.chmod(w, 0o755)
        try:
            PARTS[a.only](a, w, check, out)
        except Exception as e:  # noqa: BLE001
            check(f"{a.only}: ran to its end", False, repr(e))
        finally:
            shutil.rmtree(w, ignore_errors=True)
        with open(a.part_out, "w") as f:
            json.dump([check, out], f)
        return 0
    t0, check, out = time.monotonic(), [], {}
    d = tempfile.mkdtemp(prefix="es-away-out-")
    parts = a.only.split(",")
    ps = [subprocess.Popen(["unshare", "-n", sys.executable, os.path.abspath(__file__), "--no-build", "--only", p, "--part-out",
                            os.path.join(d, p), "--server", a.server, "--runtime", a.runtime, "--tool", a.tool]) for p in parts]
    for p, name in zip(ps, parts):
        p.wait()
        try:
            with open(os.path.join(d, name)) as f:
                c, o = json.load(f)
        except (OSError, ValueError) as e:
            c, o = [{"check": f"{name}: ran", "ok": False, "note": repr(e)}], {}
        check += c
        out.update(o)
    shutil.rmtree(d, ignore_errors=True)
    good = sum(c["ok"] for c in check)
    res = {"step": "faz-41/01-uzun-kopukluk", "date": time.strftime("%Y-%m-%d"), "machine": f"{os.uname().machine}, "
           f"{os.cpu_count()} CPUs; loss without delay; board: not measured", "seconds": round(time.monotonic() - t0),
           "passed": good == len(check), "count": f"{good}/{len(check)}", "checks": check, **out}
    if a.out:
        with open(a.out, "w") as f:
            json.dump(res, f, indent=1, ensure_ascii=False)
            f.write("\n")
    print(f"long_outage: {good}/{len(check)} in {res['seconds']} s")
    return 0 if good == len(check) else 1


if __name__ == "__main__":
    sys.exit(main())
