#!/usr/bin/env python3
"""A disk without inodes and one that went read-only, under the server and
under a device (faz-40/01). The full disk itself: scripts/disk_full.py.

Small ext4 disks (loop devices, the real binaries, no VM). "Read-only" is
what the kernel does after an error in the file system (errors=remount-ro,
ext4's own test switch); it ends with a "reboot": everything killed, the
disk checked by e2fsck and mounted again.

  server  answers devices and reads, refuses what it cannot write, holds
          what it confirmed, warns, and is whole afterwards
  device  the plugin runs on, starts again when edgeslotd was killed, the
          server's alert rule (device.disk) opens and closes, the update
          comes afterwards and no version was given up; a low-memory rule

Usage: python3 scripts/bad_disk.py [--only PART,...] [--out FILE] [--no-build]
Parts: server-inodes, server-readonly, device-inodes, device-readonly.
Needs root (loop mounts), e2fsprogs. x86; board: not measured.
"""
import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from disk_full import REL, ROOT, Checks, Disk, Server, World, chain, run, until  # noqa: E402
from net_faults import Lab  # noqa: E402


class BadDisk(Disk):
    """`inodes`: how many the file system has."""

    def __init__(self, w, name, mb, inodes):
        self.opts = ("-N", str(inodes))
        super().__init__(w, name, mb)

    def fill(self, leave=0):
        """Another program makes files until none is left."""
        d = os.path.join(self.dir, "other-program-files")
        os.makedirs(d, exist_ok=True)
        try:
            while True:
                self.fillers += 1
                open(os.path.join(d, str(self.fillers)), "w").close()
        except OSError:
            pass

    def empty(self):
        shutil.rmtree(os.path.join(self.dir, "other-program-files"), ignore_errors=True)

    def fail(self):
        dev = os.path.basename(run(["findmnt", "-no", "SOURCE", self.dir]))
        with open(f"/sys/fs/ext4/{dev}/trigger_fs_error", "w") as f:
            f.write("1")
        try:
            open(os.path.join(self.dir, "x"), "w").close()
            return False
        except OSError:
            return True

    def repair(self):
        """After every program on it is gone."""
        until(lambda: subprocess.run(["umount", self.dir], capture_output=True).returncode == 0, 10)
        rc = subprocess.run(["e2fsck", "-p", self.img], capture_output=True).returncode
        self.mount()
        return rc < 4


def metric(s, name):
    m = re.search(rf"^edgeslot_fleet_{name} (\d+)", str(s.call("GET", "/metrics")[1]), re.M)
    return m and int(m[1])


def server_part(a, w, check, bad):
    disk = BadDisk(w, "disk", 60, 700)
    s = Server(a.server, os.path.join(disk.dir, "data"), ("--history-every", "2"))
    load = None
    try:
        check("the server starts", s.start())
        world = World(s)
        for _ in range(10):
            world.device()
        load = subprocess.Popen([os.path.join(REL, "examples", "fleet_load"), "--url", s.url, "--token", s.token,
                                 "--devices", "20", "--every", "1", "--seconds", "12", "--panel-every", "0"],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        time.sleep(3)
        world.change()
        check("changes are confirmed", all(k.endswith(("200", "201")) for k in world.answers), world.answers)
        check("the disk takes no writes", disk.fail() if bad == "readonly" else not disk.fill())
        world.answers = {}
        end = time.monotonic() + 4
        while time.monotonic() < end:
            world.change()
            time.sleep(0.2)
            if bad == "inodes":
                disk.fill()
        check("changes that cannot be written are refused", any(k.split()[1][0] == "5" for k in world.answers), world.answers)
        full = dict(world.answers)
        check("what is confirmed holds, what is refused is not there", not world.wrong(), world.wrong())
        signed = {s.call("POST", "/api/v1/session", {"token": s.token})[0] for _ in range(5)}
        check("operators can sign in", signed == {200}, signed)
        alerts = lambda: [x for x in s.call("GET", "/api/v1/alerts")[1]["open"] if x["kind"] == "disk.low"]  # noqa: E731
        got = until(alerts, 5)
        check("an alert is open and says why", got and ("inode" if bad == "inodes" else "read-only") in got[0]["message"], got)
        m = metric(s, "disk_files_free") if bad == "inodes" else metric(s, "disk_read_only")
        check("it is a metric", m is not None and (m < 50 if bad == "inodes" else m == 1), m)
        out, err = load.communicate(timeout=60)
        v = json.loads(out)
        check("heartbeats were answered all the time", v["heartbeats"] > 150 and not v["errors"],
              f"{v['heartbeats']} {v['errors']} {err[-200:]}")
        s.kill()
        if bad == "inodes":
            disk.fill()
            check("it starts after a SIGKILL", s.start(), s.said()[-300:])
            check("what was confirmed survived", not world.wrong(), world.wrong())
            disk.empty()
        else:
            up = s.start()
            if up:
                check("started on the read-only disk: what was confirmed is there", not world.wrong(), world.wrong())
                s.kill()
            else:
                check("on a read-only disk it says why it does not start", "ead-only" in s.said(), s.said()[-300:])
            check("the disk is repaired", disk.repair())
            check("the server starts", s.start(), s.said()[-300:])
        world.answers = {}
        until(lambda: s.call("GET", "/readyz")[0] == 200, 5)
        world.change()
        check("afterwards changes are confirmed", all(k.split()[1][0] == "2" for k in world.answers), world.answers)
        check("the alert closes", until(lambda: not alerts(), 20))
        s.kill()
        check("the server starts again", s.start())
        check("everything confirmed is there", not world.wrong(), world.wrong())
        ok, note = chain(s, a.tool, w)
        check("the event log verifies", ok, note)
        left = [f for d, _, fs in os.walk(s.data) for f in fs if f.endswith(".tmp")]
        check("no temporary files are left", not left, left)
        return {"answers": full, "heartbeats": v["heartbeats"], "latency_ms": v.get("latency_ms")}
    finally:
        for p in (load, getattr(s, "p", None)):
            if p and p.poll() is None:
                p.kill()
                p.wait()
        disk.close()


def device_part(a, w, check, bad):
    lab = Lab(a, w)
    disk = BadDisk(w, "gw", 24, 400)
    try:
        rule = lambda kind, p: lab.s.call("POST", "/api/v1/alert-rules",  # noqa: E731
                                          {"name": kind, "kind": kind, "percent": p, "minutes": 0, "selector": {}, "targets": []})
        check("the rules are made", (rule("device.disk", 10)[0], rule("device.memory", 5)[0]) == (201, 201))
        # This part has mounts of its own (see main): the agent reads its
        # memory from a file that can say it is nearly used up.
        mem = os.path.join(w, "meminfo")

        def memory(free):
            with open(mem, "w") as f:
                f.write(f"MemTotal: 1000000 kB\nMemFree: {free} kB\nMemAvailable: {free} kB\n")
        memory(40_000)
        run(["mount", "--bind", mem, "/proc/meminfo"])
        d = lab.device("gw", lab.s.url, f"http://127.0.0.1:{lab.repo_port}")
        check("the device is online", until(lambda: d.beat_since(0) and d.pid(), 20))
        pid = d.pid()
        alerts = lambda k: [x for x in lab.s.call("GET", "/api/v1/alerts")[1]["open"] if x["kind"] == k]  # noqa: E731
        check("low memory: the rule's alert opens", until(lambda: alerts("device.memory"), 10))
        memory(500_000)
        check("low memory: with memory free again it is ending", until(lambda: alerts("device.memory")[0]["clear_since"], 10))
        time.sleep(3)
        check("no disk alert yet", not alerts("device.disk"), alerts("device.disk"))
        check("the disk takes no writes", disk.fail() if bad == "readonly" else not disk.fill())
        lab.pack(2, 100_000)
        t0 = time.time()
        got = until(lambda: alerts("device.disk"), 15)
        check("the alert opens and says why", got and ("inode" if bad == "inodes" else "read-only") in got[0]["message"], got)
        time.sleep(6)
        alive = lambda: os.path.exists(f"/proc/{pid}")  # noqa: E731
        check("the plugin was not restarted", alive() and d.pid() == pid, (pid, d.pid()))
        check("the old version is active", d.version() == "1.0.0", d.version())
        check("the device keeps reporting", d.beat_since(t0 + 4) and d.agent.poll() is None)
        for p in d.procs:
            p.kill()
            p.wait()
        d.start()

        def plugin():
            """Its processes, whatever run.json (maybe unwritable) says."""
            out = []
            for p in os.listdir("/proc"):
                try:
                    if p.isdigit() and os.readlink(f"/proc/{p}/cwd").startswith(d.state):
                        out.append(int(p))
                except OSError:
                    pass
            return [p for p in out if p != pid]
        check("after a SIGKILL edgeslotd starts the plugin", until(plugin, 15), d.said()[-600:])
        t0 = time.time()
        check("the device reports again", until(lambda: d.beat_since(t0 + 1), 15), d.said()[-300:])
        if bad == "inodes":
            disk.empty()
        else:
            for p in d.procs:
                p.kill()
                p.wait()
            for p in plugin():
                os.kill(p, signal.SIGKILL)
            check("the disk is repaired", disk.repair())
            d.start()
        check("afterwards the update is made", until(lambda: d.version() == "2.0.0", 25), d.said()[-600:])
        time.sleep(3)
        check("the new version runs", d.pid() and d.version() == "2.0.0", d.version())
        st = lab.s.call("GET", f"/api/v1/devices/{d.row()['id']}")[1]["status"]
        check("no version was given up", not st.get("failed"), st.get("failed"))
        # The alert waits two minutes of quiet; that it is on its way counts.
        check("the alert is ending", until(lambda: not alerts("device.disk") or alerts("device.disk")[0]["clear_since"], 15))
        check("the log of the plugin goes on", os.path.exists(os.path.join(d.state, "meter", "plugin.log")))
        return {}
    finally:
        if os.environ.get("SAY") and "d" in locals():
            print(d.said(), file=sys.stderr)
        lab.close()
        disk.close()


PARTS = {f"{n}-{b}": (f, b) for n, f in (("server", server_part), ("device", device_part)) for b in ("inodes", "readonly")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=",".join(PARTS))
    ap.add_argument("--out")
    ap.add_argument("--server", default=os.path.join(REL, "edgeslot-fleet"))
    ap.add_argument("--runtime", default=os.path.join(REL, "edgeslotd"))
    ap.add_argument("--tool", default=os.path.join(REL, "edgeslot"))
    ap.add_argument("--part-out", help=argparse.SUPPRESS)
    ap.add_argument("--no-build", action="store_true")
    a = ap.parse_args()
    if os.geteuid():
        sys.exit("bad_disk: needs root (loop mounts)")
    if not a.no_build:
        run(["cargo", "build", "-q", "--release", "-p", "edgeslot-fleet", "-p", "edgeslotd", "-p", "edgeslot-tool",
             "--bins", "--example", "fleet_load"], cwd=ROOT)
    rows, extra, t0 = [], {}, time.monotonic()
    names = a.only.split(",")
    if a.part_out:
        name = names[0]
        f, bad = PARTS[name]
        w = tempfile.mkdtemp(prefix="es-bad-")
        os.chmod(w, 0o755)
        check = Checks(name)
        try:
            extra[name] = f(a, w, check, bad)
        except Exception as e:  # noqa: BLE001 (a part that broke is a failed check)
            check("the part ran to its end", False, repr(e))
        if not any(os.path.ismount(os.path.join(w, x)) for x in ("disk", "gw")):
            shutil.rmtree(w, ignore_errors=True)  # our own mkdtemp folder
        with open(a.part_out, "w") as h:
            json.dump([check.rows, extra], h)
        return 0
    # Side by side, each with its own mounts: a plugin's private mounts would
    # else keep the other parts' disks from being unmounted.
    with tempfile.TemporaryDirectory(prefix="es-bad-out-") as d:
        ps = [subprocess.Popen(["unshare", "-m", sys.executable, os.path.abspath(__file__), "--only", n, "--no-build", "--part-out",
                                os.path.join(d, n), "--server", a.server, "--runtime", a.runtime, "--tool", a.tool]) for n in names]
        for n, p in zip(names, ps):
            p.wait()
            try:
                with open(os.path.join(d, n)) as h:
                    r, x = json.load(h)
            except (OSError, ValueError) as e:
                r, x = [{"part": n, "check": "the part ran", "ok": False, "note": repr(e)}], {}
            rows += r
            extra |= x
    passed = sum(r["ok"] for r in rows)
    res = {"step": "faz-40/01-cihaz-uyarilari", "date": time.strftime("%Y-%m-%d"),
           "machine": f"x86_64 cloud VM, kernel {os.uname().release}, ext4 on loop devices; board: not measured",
           "seconds": round(time.monotonic() - t0), "passed": f"{passed}/{len(rows)}", "checks": rows} | extra
    if a.out:
        with open(a.out, "w") as f:
            f.write(json.dumps(res, indent=1, ensure_ascii=False) + "\n")
    print(f"bad_disk: {passed}/{len(rows)} in {res['seconds']} s")
    return 0 if passed == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
