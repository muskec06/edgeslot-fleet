#!/usr/bin/env python3
"""Many devices behind the TLS proxy of docs/FLEET.md (faz-38/02).

The shipped (musl) server, Debian 12's own nginx with the site block and the
`sed` line of the document (`documented`), without that line (`default`) or
no proxy at all (`direct`), and the fleet_load example: every device waits
at the server and sends a heartbeat every 30 s, one new connection per
request like the agent. fleet_load speaks plain HTTP, so a second nginx
("the devices' side") turns each of its connections into a TLS connection
of its own with a full handshake, as the agent's curl does; its cost is
kept apart. Everything shares one machine.

  steady    heartbeat latency, errors, waiting devices, nginx CPU / memory
  reload    `nginx -s reload` with every device waiting (a renewed certificate)
  restart   nginx stopped and started: every device comes back at once. The
            simulated ones retry after 1 s; real agents at their next round,
            spread over --every
  capacity  Debian's default with one worker: how many devices can wait

Usage: python3 scripts/tls_load.py [--out results/<date>-tls-load.json] [--only documented-5000,...]
Needs 20000 open files, openssl, and the x86_64 root file system
scripts/vm_first_user.py builds (for nginx). x86; board: not measured.
"""
import argparse
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fleet_scale as F  # noqa: E402
import vm_first_user as V  # noqa: E402

ROOT = F.ROOT
DEBIAN = os.path.join(tempfile.gettempdir(), V.ARCHS["x86_64"]["cache"], "rootfs")
NAME = "fleet.example"
SECONDS = 45
RUNS = {
    "direct-1000": ("direct", 1000, None), "documented-1000": ("documented", 1000, None),
    "default-1000": ("default", 1000, None),
    "direct-5000": ("direct", 5000, None), "documented-5000": ("documented", 5000, None),
    "default-5000": ("default", 5000, None),
    "reload-5000": ("documented", 5000, "reload"), "restart-5000": ("documented", 5000, "restart"),
    "capacity-default-1-worker": ("one", 1000, None),
}


def port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def nginx_cmd(conf):
    lib = f"{DEBIAN}/usr/lib/x86_64-linux-gnu"
    return [f"{lib}/ld-linux-x86-64.so.2", "--library-path", lib, f"{DEBIAN}/usr/sbin/nginx",
            "-p", os.path.dirname(conf), "-c", conf, "-e", os.path.join(os.path.dirname(conf), "error.log")]


def temp_paths(d):
    return "".join(f"{k}_temp_path {d}/{k};\n" for k in ("client_body", "proxy", "fastcgi", "uwsgi", "scgi"))


def site(server, tls):
    """The document's nginx block: its site file, on ports of our own."""
    block = V.blocks()["fleet-tls"]
    text = "\n".join(block)
    conf = re.search(r"<<EOF\n(.*?)\nEOF\n", text, re.S).group(1)
    sed = re.search(r"sudo sed -i (.*?) /etc/nginx/nginx\.conf", text, re.S).group(1)
    conf = conf.replace("\\$", "\0").replace("$NAME", NAME).replace("\0", "$")
    second = conf[conf.index("server {", 10):]
    for a, b in (("listen 443 ssl;", f"listen 127.0.0.1:{tls} ssl;"), ("    listen [::]:443 ssl;\n", ""),
                 ("http://127.0.0.1:8640", server), ("/etc/nginx/tls/", "")):
        assert a in second, a
        second = second.replace(a, b)
    return second, sed.replace("\\\n", " ")


class Nginx:
    def __init__(self, d, conf):
        os.makedirs(d)
        self.conf = os.path.join(d, "nginx.conf")
        with open(self.conf, "w") as f:
            f.write(conf)
        self.start()

    def start(self):
        self.p = subprocess.Popen(nginx_cmd(self.conf) + ["-g", "daemon off;"])

    def reload(self):
        self.p.send_signal(signal.SIGHUP)

    def stop(self):
        self.p.send_signal(signal.SIGTERM)  # what systemd's unit falls back to: at once
        self.p.wait(timeout=30)

    def log(self):
        with open(os.path.join(os.path.dirname(self.conf), "error.log")) as f:
            return f.read()

    def pids(self):
        kids = open(f"/proc/{self.p.pid}/task/{self.p.pid}/children").read().split()
        return [self.p.pid] + [int(k) for k in kids]

    def usage(self):
        """(CPU ticks by pid, PSS in KB) of the master and its workers."""
        ticks, kb = {}, 0
        for p in self.pids():
            try:
                rest = open(f"/proc/{p}/stat").read().rsplit(")", 1)[1].split()
                ticks[p] = int(rest[11]) + int(rest[12])
                kb += int(re.search(r"^Pss:\s+(\d+)", open(f"/proc/{p}/smaps_rollup").read(), re.M).group(1))
            except (OSError, AttributeError):
                pass
        return ticks, kb


def server_nginx(d, kind, server, tls):
    block, sed = site(server, tls)
    base = os.path.join(d, "debian.conf")
    shutil.copy(f"{DEBIAN}/etc/nginx/nginx.conf", base)
    if kind == "documented":
        subprocess.run(["sh", "-c", f"sed -i {sed} {base}"], check=True)
    with open(base) as f:
        conf = f.read()
    n = os.path.join(d, "nginx")
    for a, b in (("pid /run/nginx.pid;", f"pid {n}/pid;"), ("error_log /var/log/nginx/error.log;", ""),
                 ("include /etc/nginx/modules-enabled/*.conf;", ""), ("/etc/nginx/mime.types", f"{DEBIAN}/etc/nginx/mime.types"),
                 ("/var/log/nginx/access.log", f"{n}/access.log"),
                 ("include /etc/nginx/conf.d/*.conf;", temp_paths(n)),
                 ("include /etc/nginx/sites-enabled/*;", block.replace("ssl_certificate fleet.crt", f"ssl_certificate {d}/fleet.crt")
                  .replace("ssl_certificate_key fleet.key", f"ssl_certificate_key {d}/fleet.key"))):
        assert a in conf, a
        conf = conf.replace(a, b)
    if kind == "one":
        conf = conf.replace("worker_processes auto;", "worker_processes 1;")
    return Nginx(n, conf)


def device_nginx(d, tls, listen):
    n = os.path.join(d, "devices")
    return Nginx(n, f"""worker_processes 4; worker_rlimit_nofile 20000; pid {n}/pid;
events {{ worker_connections 15000; }}
http {{ access_log off; {temp_paths(n)}
  server {{ listen 127.0.0.1:{listen} backlog=4096; keepalive_timeout 0;
    location / {{ proxy_pass https://127.0.0.1:{tls}; proxy_http_version 1.1; proxy_set_header Connection close;
      proxy_ssl_session_reuse off; proxy_ssl_server_name on; proxy_ssl_name {NAME}; proxy_set_header Host {NAME};
      proxy_ssl_verify on; proxy_ssl_trusted_certificate {d}/fleet.crt; proxy_next_upstream off; }} }} }}
""")


def run(name):
    kind, n, event = RUNS[name]
    d = tempfile.mkdtemp(prefix="edgeslot-tls-")
    os.chmod(d, 0o755)
    procs = []
    try:
        subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-nodes",
                        "-days", "90", "-subj", f"/CN={NAME}", "-addext", f"subjectAltName=DNS:{NAME}",
                        "-keyout", f"{d}/fleet.key", "-out", f"{d}/fleet.crt"], check=True, capture_output=True)
        token = subprocess.run([F.SERVER, "admin", "token", "--data", f"{d}/data", "--name", "load", "--role", "operator"],
                               check=True, capture_output=True, text=True).stdout.strip()
        srv = subprocess.Popen([F.SERVER, "serve", "--listen", "127.0.0.1:0", "--data", f"{d}/data", "--quiet"],
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        procs.append(srv)
        server = srv.stdout.readline().strip().rsplit(" ", 1)[-1]
        url, front, side = server, None, None
        if kind != "direct":
            tls, plain = port(), port()
            front = server_nginx(d, kind, server, tls)
            procs.append(front.p)
            side = device_nginx(d, tls, plain)
            procs.append(side.p)
            url = f"http://127.0.0.1:{plain}"
            time.sleep(1.5)
        req = urllib.request.Request(f"{server}/metrics", headers={"Authorization": f"Bearer {token}"})
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

        def live():
            """Connections to the server with both ends open (one cut by the proxy's
            end still waits at the server, and counts there, until it is replaced)."""
            local = f"0100007F:{int(server.rsplit(':', 1)[1]):04X}"
            with open("/proc/net/tcp") as f:
                return sum(1 for ln in f if ln.split()[1:4:2] == [local, "01"])

        def waiting():
            text = opener.open(req, timeout=10).read().decode()
            return int(float(re.search(r"^edgeslot_fleet_waiting_agents (\S+)", text, re.M).group(1)))

        warm = 30
        load = subprocess.Popen([F.LOAD, "--url", url, "--token", token, "--devices", str(n), "--waiters", str(n),
                                 "--every", "30", "--warmup", str(warm), "--seconds", str(SECONDS), "--pid", str(srv.pid)],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        procs.append(load)
        out = {}
        reader = threading.Thread(target=lambda: out.update(zip(("o", "e"), load.communicate())))
        reader.start()
        while waiting() == 0 and load.poll() is None:  # enrolling, sometimes for many seconds
            time.sleep(0.2)
        t0 = time.time()
        r = {"proxy": {"direct": "none", "documented": "nginx as in docs/FLEET.md", "default": "nginx, Debian's defaults",
                       "one": "nginx, Debian's defaults, 1 worker"}[kind], "devices": n}
        seen, pss, first, last, fired, back = [], [], None, None, None, None
        while time.time() - t0 < warm + SECONDS - 2 and load.poll() is None:
            t = time.time() - t0
            w = live() if event else waiting()
            seen.append((round(t, 1), w))
            if front and front.p.poll() is None:
                u = front.usage()
                pss.append(u[1])
                s = side.usage()
                if t >= warm:
                    first = first or (time.time(), u[0], s[0])
                    last = (time.time(), u[0], s[0])
            if event and fired is None and t >= warm + 5:
                r["waiting_before"] = w
                if event == "reload":
                    front.reload()
                else:
                    front.stop()
                    front.start()
                    procs.append(front.p)
                fired = time.time()
                r["waiting_after"] = []
            elif fired:
                since = time.time() - fired
                r["waiting_after"].append([round(since, 1), w])
                if back is None and since > 0.5 and w >= 0.98 * r["waiting_before"]:
                    back = round(since, 1)
            time.sleep(0.25 if fired and time.time() - fired < 15 else 1)
        reader.join()
        if load.returncode != 0:
            r["failed"] = out["e"].strip()[-300:]
            r["waiting_max"] = max((w for _, w in seen), default=0)
        else:
            g = json.loads(out["o"])
            r.update({k: g[k] for k in ("enroll_s", "heartbeats", "errors", "latency_ms", "wait_answers", "wait_errors", "server")})
            steady = [w for t, w in seen if t >= warm]
            r["waiting"] = {"min": min(steady), "max": max(steady)}
        if front:
            if first and last and last[0] > first[0] and event != "restart":
                for key, i in (("nginx_cpu_percent", 1), ("devices_side_cpu_percent", 2)):
                    r[key] = round(sum(v - first[i].get(p, 0) for p, v in last[i].items()) / (last[0] - first[0]), 1)
            r["nginx_pss_max_kb"] = max(pss, default=None)
            log = front.log()
            r["nginx_log"] = {"worker_connections_not_enough": log.count("worker_connections are not enough"),
                              "too_many_open_files": log.count("Too many open files"),
                              "other_errors": len(re.findall(r"\[(?:error|crit|alert|emerg)\]", log))
                              - log.count("worker_connections are not enough") - log.count("Too many open files")}
            if os.path.exists(f"{d}/nginx/access.log"):
                r["nginx_access_log_bytes_per_s"] = round(os.path.getsize(f"{d}/nginx/access.log") / (warm + SECONDS))
            r["devices_side_errors"] = len(re.findall(r"\[(?:crit|alert|emerg)\]", side.log()))
        if event:
            r["event"] = event
            r["back_98_percent_s"] = back
            r["waiting_after"] = r["waiting_after"][::4]
        return r
    finally:
        for p in reversed(procs):
            if p.poll() is None:
                p.terminate()
                try:
                    p.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    p.kill()
        shutil.rmtree(d, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    ap.add_argument("--only", default=",".join(RUNS))
    ap.add_argument("--no-build", action="store_true")
    a = ap.parse_args()
    if not os.path.exists(f"{DEBIAN}/usr/sbin/nginx"):
        sys.exit("tls_load: no Debian root file system: run scripts/vm_first_user.py first")
    import resource
    hard = resource.getrlimit(resource.RLIMIT_NOFILE)[1]
    if hard < 20000:
        sys.exit(f"tls_load: needs 20000 open files (ulimit -Hn is {hard})")
    resource.setrlimit(resource.RLIMIT_NOFILE, (hard, hard))
    if not a.no_build:
        for extra in (["--example", "fleet_load"], ["--bin", "edgeslot-fleet", "--target", "x86_64-unknown-linux-musl"]):
            subprocess.run(["cargo", "build", "--release", "-q", "-p", "edgeslot-fleet"] + extra, cwd=ROOT, check=True)
    res = {"step": "faz-38/02-tls-ardinda-yuk", "date": time.strftime("%Y-%m-%d"), "machine": F.machine(),
           "nginx": subprocess.run(nginx_cmd("/tmp/x")[:4] + ["-v"], capture_output=True, text=True).stderr.strip(),
           "every_s": 30, "measured_s": SECONDS, "board": "ölçülmedi", "runs": {}}
    for name in a.only.split(","):
        res["runs"][name] = r = run(name)
        print(name, json.dumps({k: v for k, v in r.items() if k != "waiting_after"}), file=sys.stderr, flush=True)
    text = json.dumps(res, indent=2, ensure_ascii=False) + "\n"
    if a.out:
        with open(a.out, "w") as f:
            f.write(text)
    print(text)


if __name__ == "__main__":
    main()
