//! The server binary over a real socket: token from the CLI, keep-alive,
//! 401 without a token, oversized bodies refused.

use std::io::{BufRead, BufReader, Read, Write};
use std::net::TcpStream;
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};

const BIN: &str = env!("CARGO_BIN_EXE_edgeslot-fleet");

struct Server {
    child: Child,
    addr: String,
    data: PathBuf,
}

impl Drop for Server {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
        let _ = std::fs::remove_dir_all(&self.data);
    }
}

fn start(name: &str) -> (Server, String) {
    let data = std::env::temp_dir().join(format!("es-fleet-{name}-{}", std::process::id()));
    let _ = std::fs::remove_dir_all(&data);
    let out = Command::new(BIN)
        .args(["admin", "token", "--name", "ops", "--data"])
        .arg(&data)
        .output()
        .unwrap();
    assert!(out.status.success(), "{out:?}");
    let token = String::from_utf8(out.stdout).unwrap().trim().to_string();
    assert!(token.starts_with("esf_"), "{token}");
    let mut child = Command::new(BIN)
        .args(["serve", "--quiet", "--listen", "127.0.0.1:0", "--data"])
        .arg(&data)
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .spawn()
        .unwrap();
    let mut line = String::new();
    BufReader::new(child.stdout.take().unwrap())
        .read_line(&mut line)
        .unwrap();
    let addr = line.trim().rsplit("http://").next().unwrap().to_string();
    (Server { child, addr, data }, token)
}

/// Sends raw requests on one connection and returns the raw responses
/// (the last request must close the connection).
fn exchange(addr: &str, raw: &str) -> String {
    let mut s = TcpStream::connect(addr).unwrap();
    s.write_all(raw.as_bytes()).unwrap();
    let mut out = String::new();
    s.read_to_string(&mut out).unwrap();
    out
}

#[test]
fn the_server_answers_with_and_without_a_token() {
    let (srv, token) = start("serve");
    let out = exchange(
        &srv.addr,
        &format!(
            "GET /healthz HTTP/1.1\r\n\r\n\
             GET /api/v1/info HTTP/1.1\r\n\r\n\
             GET /api/v1/info HTTP/1.1\r\nAuthorization: Bearer {token}\r\nConnection: close\r\n\r\n"
        ),
    );
    let statuses: Vec<&str> = out.lines().filter(|l| l.starts_with("HTTP/1.1 ")).collect();
    assert_eq!(
        statuses,
        [
            "HTTP/1.1 200 OK",
            "HTTP/1.1 401 Unauthorized",
            "HTTP/1.1 200 OK"
        ],
        "{out}"
    );
    assert!(out.contains("\"name\":\"edgeslot-fleet\""), "{out}");

    let out = exchange(
        &srv.addr,
        "POST /api/v1/tokens HTTP/1.1\r\nContent-Length: 99999999\r\n\r\n",
    );
    assert!(out.starts_with("HTTP/1.1 413 "), "{out}");

    // A token made by the CLI while the server runs works at once.
    let out = Command::new(BIN)
        .args(["admin", "token", "--name", "late", "--data"])
        .arg(&srv.data)
        .output()
        .unwrap();
    let late = String::from_utf8(out.stdout).unwrap().trim().to_string();
    let out = exchange(
        &srv.addr,
        &format!("GET /api/v1/events HTTP/1.1\r\nAuthorization: Bearer {late}\r\nConnection: close\r\n\r\n"),
    );
    assert!(out.starts_with("HTTP/1.1 200 "), "{out}");
    assert!(
        out.contains("token.create") && out.contains("server.start"),
        "{out}"
    );
}

/// faz-22/05: a backup from the running server (under its lock), restored
/// into a new folder; the folder of a running server is not read directly,
/// nor served twice.
#[test]
fn a_running_server_is_backed_up_and_restored() {
    let (srv, token) = start("backup");
    let dir = std::env::temp_dir().join(format!("es-fleet-bk-{}", std::process::id()));
    let _ = std::fs::remove_dir_all(&dir);
    std::fs::create_dir_all(&dir).unwrap();
    let file = dir.join("b.tar");
    let out = Command::new(BIN)
        .args(["admin", "backup", "-o"])
        .arg(&file)
        .args(["--url", &format!("http://{}", srv.addr)])
        .env("EDGESLOT_FLEET_TOKEN", &token)
        .output()
        .unwrap();
    assert!(out.status.success(), "{out:?}");
    use std::os::unix::fs::PermissionsExt;
    let mode = std::fs::metadata(&file).unwrap().permissions().mode();
    assert_eq!(mode & 0o077, 0, "{mode:o}");
    // Without the token: refused, no file left.
    let out = Command::new(BIN)
        .args(["admin", "backup", "-o"])
        .arg(dir.join("no.tar"))
        .args(["--url", &format!("http://{}", srv.addr)])
        .env("EDGESLOT_FLEET_TOKEN", "esf_wrong")
        .output()
        .unwrap();
    assert!(!out.status.success());
    assert!(!dir.join("no.tar").exists() && !dir.join("no.partial").exists());
    // The running server's folder: not read, not served a second time.
    let out = Command::new(BIN)
        .args(["admin", "backup", "-o"])
        .arg(dir.join("direct.tar"))
        .arg("--data")
        .arg(&srv.data)
        .output()
        .unwrap();
    assert!(!out.status.success());
    assert!(
        String::from_utf8_lossy(&out.stderr).contains("use --url"),
        "{out:?}"
    );
    let out = Command::new(BIN)
        .args(["serve", "--quiet", "--listen", "127.0.0.1:0", "--data"])
        .arg(&srv.data)
        .output()
        .unwrap();
    assert!(!out.status.success());
    assert!(
        String::from_utf8_lossy(&out.stderr).contains("another edgeslot-fleet"),
        "{out:?}"
    );
    // Restored: the token works on a server started from the copy.
    let out = Command::new(BIN)
        .args(["admin", "restore"])
        .arg(&file)
        .arg("--data")
        .arg(dir.join("data"))
        .output()
        .unwrap();
    assert!(out.status.success(), "{out:?}");
    let mut child = Command::new(BIN)
        .args(["serve", "--quiet", "--listen", "127.0.0.1:0", "--data"])
        .arg(dir.join("data"))
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .spawn()
        .unwrap();
    let mut line = String::new();
    BufReader::new(child.stdout.take().unwrap())
        .read_line(&mut line)
        .unwrap();
    let addr = line.trim().rsplit("http://").next().unwrap().to_string();
    let r = exchange(
        &addr,
        &format!("GET /api/v1/info HTTP/1.1\r\nHost: x\r\nAuthorization: Bearer {token}\r\nConnection: close\r\n\r\n"),
    );
    let _ = child.kill();
    let _ = child.wait();
    assert!(r.starts_with("HTTP/1.1 200"), "{r}");
    // A stopped server's folder is read directly.
    let out = Command::new(BIN)
        .args(["admin", "backup", "-o"])
        .arg(dir.join("offline.tar"))
        .arg("--data")
        .arg(dir.join("data"))
        .output()
        .unwrap();
    assert!(out.status.success(), "{out:?}");
    // Once restored, the folder is not empty: a second restore is refused.
    let out = Command::new(BIN)
        .args(["admin", "restore"])
        .arg(&file)
        .arg("--data")
        .arg(dir.join("data"))
        .output()
        .unwrap();
    assert!(!out.status.success());
    let _ = std::fs::remove_dir_all(&dir);
}

/// Starts `serve` on `data` with `extra` arguments; returns it and its address.
fn serve_on(data: &std::path::Path, extra: &[&str]) -> (Child, String) {
    let mut child = Command::new(BIN)
        .args(["serve", "--quiet", "--listen", "127.0.0.1:0", "--data"])
        .arg(data)
        .args(extra)
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .unwrap();
    let mut line = String::new();
    BufReader::new(child.stdout.take().unwrap())
        .read_line(&mut line)
        .unwrap();
    let addr = line.trim().rsplit("http://").next().unwrap().to_string();
    (child, addr)
}

fn get(addr: &str, token: &str, path: &str) -> String {
    exchange(
        addr,
        &format!("GET {path} HTTP/1.1\r\nHost: x\r\nAuthorization: Bearer {token}\r\nConnection: close\r\n\r\n"),
    )
}

fn json_body(r: &str) -> serde_json::Value {
    assert!(r.starts_with("HTTP/1.1 200"), "{r}");
    serde_json::from_str(r.split("\r\n\r\n").nth(1).unwrap()).unwrap()
}

#[test]
fn field_data_history_survives_a_restart() {
    let (mut srv, token) = start("history");
    // Only its folder and token are wanted: stopped (SIGKILL, no history).
    let _ = srv.child.kill();
    let _ = srv.child.wait();
    // The demo makes up a day of metrics and field data at start.
    let (mut child, addr) = serve_on(&srv.data, &["--demo", "3"]);
    let list = json_body(&get(&addr, &token, "/api/v1/devices"));
    let dev = list["devices"][0]["id"].as_str().unwrap().to_string();
    let d = json_body(&get(&addr, &token, &format!("/api/v1/devices/{dev}")));
    let keys = d["preview_history"].as_array().unwrap().clone();
    assert!(!keys.is_empty(), "{d}");
    let (plugin, key) = (keys[0][0].as_str().unwrap(), keys[0][1].as_str().unwrap());
    let preview = format!("/api/v1/devices/{dev}/preview?plugin={plugin}&key={key}");
    let before = json_body(&get(&addr, &token, &preview));
    assert!(before["points"].as_array().unwrap().len() > 100, "{before}");
    let metrics = format!("/api/v1/devices/{dev}/metrics?span=24h");
    let before_m = json_body(&get(&addr, &token, &metrics));
    // SIGTERM: the history is written before the process ends.
    let st = Command::new("kill")
        .args(["-TERM", &child.id().to_string()])
        .status()
        .unwrap();
    assert!(st.success());
    let status = child.wait().unwrap();
    assert!(status.success(), "{status:?}");
    let mut log = String::new();
    child
        .stderr
        .take()
        .unwrap()
        .read_to_string(&mut log)
        .unwrap();
    assert!(log.contains("history saved"), "{log}");
    assert!(srv.data.join("history.bin").is_file());

    // Without the demo: what is served comes from the file.
    let (mut child, addr) = serve_on(&srv.data, &[]);
    let after = json_body(&get(&addr, &token, &preview));
    let after_m = json_body(&get(&addr, &token, &metrics));
    let csv = get(&addr, &token, &format!("{preview}&format=csv"));
    let _ = child.kill();
    let _ = child.wait();
    let pts = |v: &serde_json::Value| v["points"].as_array().unwrap().len();
    // The demo's thread may have added a point after the first read.
    assert!(pts(&after) >= pts(&before) && pts(&after) <= pts(&before) + 1);
    assert_eq!(after["points"][0], before["points"][0]);
    assert!(pts(&after_m) >= pts(&before_m) && pts(&after_m) <= pts(&before_m) + 2);
    assert!(csv.starts_with("HTTP/1.1 200"), "{csv}");
    assert!(csv.contains("text/csv"));
    let body = csv.split("\r\n\r\n").nth(1).unwrap();
    assert!(body.starts_with("time,utc,value\n"));
    assert_eq!(body.lines().count(), pts(&after) + 1);

    // A damaged file: the server starts, without history, and says so.
    let p = srv.data.join("history.bin");
    let mut b = std::fs::read(&p).unwrap();
    let n = b.len();
    b[n / 2] ^= 1;
    std::fs::write(&p, &b).unwrap();
    let (mut child, addr) = serve_on(&srv.data, &[]);
    let empty = json_body(&get(&addr, &token, &preview));
    let _ = child.kill();
    let _ = child.wait();
    let mut log = String::new();
    child
        .stderr
        .take()
        .unwrap()
        .read_to_string(&mut log)
        .unwrap();
    assert_eq!(pts(&empty), 0);
    assert!(log.contains("checksum does not match"), "{log}");
}

/// One JSON request on its own connection: the status and body, or `None`
/// when the server went away meanwhile.
fn json_call(
    addr: &str,
    method: &str,
    path: &str,
    headers: &[(&str, String)],
    body: &str,
) -> Option<(u16, serde_json::Value)> {
    let mut s = TcpStream::connect(addr).ok()?;
    let mut raw = format!(
        "{method} {path} HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\
         Content-Type: application/json\r\nContent-Length: {}\r\n",
        body.len()
    );
    for (k, v) in headers {
        raw += &format!("{k}: {v}\r\n");
    }
    s.write_all(format!("{raw}\r\n{body}").as_bytes()).ok()?;
    let mut out = String::new();
    s.read_to_string(&mut out).ok()?;
    let status = out.split(' ').nth(1)?.parse().ok()?;
    let v = serde_json::from_str(out.split_once("\r\n\r\n")?.1).unwrap_or_default();
    Some((status, v))
}

/// Heartbeats are written to disk after the answer and without the lock
/// (faz-38/03). Killed in the middle of them, the folder still opens and
/// every change the server confirmed is there.
#[test]
fn a_killed_server_keeps_every_confirmed_change() {
    use edgeslotd::sign::Signer;
    use std::sync::atomic::{AtomicBool, AtomicU64, Ordering::SeqCst};
    const DEVICES: usize = 6;
    let (mut srv, token) = start("kill");
    let auth = [("Authorization", format!("Bearer {token}"))];
    let (s, v) = json_call(
        &srv.addr,
        "POST",
        "/api/v1/enroll-tokens",
        &auth,
        r#"{"name":"kill"}"#,
    )
    .unwrap();
    assert_eq!(s, 201, "{v}");
    let secret = v["token"].as_str().unwrap().to_string();
    let devices: Vec<(String, Signer)> = (0..DEVICES)
        .map(|i| {
            let key = Signer::from_seed([i as u8 + 1; 32]);
            let body = serde_json::json!({"token": secret, "public_key": key.public_hex(),
                "name": format!("gw-{i}"), "arch": "aarch64", "version": "1"});
            let (_, v) =
                json_call(&srv.addr, "POST", "/api/v1/enroll", &[], &body.to_string()).unwrap();
            (v["device"].as_str().unwrap().to_string(), key)
        })
        .collect();
    let nonce = AtomicU64::new(1);
    let beats = AtomicU64::new(0);
    let mut confirmed = [0u64; DEVICES];
    let mut all = 0;
    for round in 0..3u64 {
        if round > 0 {
            let mut child = Command::new(BIN)
                .args(["serve", "--quiet", "--listen", "127.0.0.1:0", "--data"])
                .arg(&srv.data)
                .stdout(Stdio::piped())
                .stderr(Stdio::null())
                .spawn()
                .unwrap();
            let mut line = String::new();
            BufReader::new(child.stdout.take().unwrap())
                .read_line(&mut line)
                .unwrap();
            srv.addr = line.trim().rsplit("http://").next().unwrap().to_string();
            srv.child = child;
        }
        let stop = AtomicBool::new(false);
        let addr = srv.addr.clone();
        std::thread::scope(|sc| {
            // Every heartbeat names another version, so each one is written.
            for (id, key) in &devices {
                let (addr, stop, nonce, beats) = (&addr, &stop, &nonce, &beats);
                sc.spawn(move || {
                    while !stop.load(SeqCst) {
                        let n = nonce.fetch_add(1, SeqCst);
                        let path = format!("/api/v1/devices/{id}/heartbeat");
                        let body = format!(r#"{{"version":"{n}","every":30,"plugins":[]}}"#);
                        let t = std::time::SystemTime::now()
                            .duration_since(std::time::UNIX_EPOCH)
                            .unwrap()
                            .as_secs();
                        let nonce = format!("{n:016x}");
                        let sig = key.sign_request("POST", &path, t, &nonce, body.as_bytes());
                        let h = [
                            ("X-Edgeslot-Device", id.clone()),
                            ("X-Edgeslot-Time", t.to_string()),
                            ("X-Edgeslot-Nonce", nonce),
                            ("X-Edgeslot-Signature", sig),
                        ];
                        if let Some((s, v)) = json_call(addr, "POST", &path, &h, &body) {
                            assert_eq!(s, 200, "{v}");
                            beats.fetch_add(1, SeqCst);
                        }
                    }
                });
            }
            let operator = sc.spawn(|| {
                let mut got = [0u64; DEVICES];
                for n in 1.. {
                    let i = n as usize % DEVICES;
                    let n = round * 1_000_000 + n;
                    let path = format!("/api/v1/devices/{}", devices[i].0);
                    let body = format!(r#"{{"labels":{{"n":"{n}"}}}}"#);
                    match json_call(&addr, "PATCH", &path, &auth, &body) {
                        Some((200, _)) => got[i] = n,
                        Some((s, v)) => panic!("{s} {v}"),
                        None => break,
                    }
                }
                got
            });
            // One change to every device at a time (faz-39/02).
            let bulk = sc.spawn(|| {
                for n in round * 1_000_000 + 1.. {
                    let body = format!(r#"{{"selector":{{}},"channel":"c{n}"}}"#);
                    match json_call(&addr, "POST", "/api/v1/devices/bulk", &auth, &body) {
                        Some((200, v)) => assert_eq!(v["changed"], DEVICES, "{v}"),
                        Some((s, v)) => panic!("{s} {v}"),
                        None => return n - 1,
                    }
                }
                0
            });
            std::thread::sleep(std::time::Duration::from_millis(700));
            srv.child.kill().unwrap(); // SIGKILL
            srv.child.wait().unwrap();
            for (c, n) in confirmed.iter_mut().zip(operator.join().unwrap()) {
                *c = n.max(*c);
            }
            all = bulk.join().unwrap();
            stop.store(true, SeqCst);
        });
        assert!(all > round * 1_000_000 + 10, "{all}");
        let store = edgeslot_fleet::store::Store::open(&srv.data).unwrap();
        for ((id, _), n) in devices.iter().zip(confirmed) {
            let label = store.read(|d| d.devices[id].labels["n"].clone());
            // One more may have been written whose answer was cut off.
            assert!(label.parse::<u64>().unwrap() >= n, "{id}: {label} < {n}");
        }
        // The change to all of them is on all of them or on none.
        let bulk: std::collections::BTreeSet<u64> = store.read(|d| {
            let of = |x: &edgeslot_fleet::store::Device| x.channel[1..].parse().unwrap();
            d.devices.values().map(of).collect()
        });
        assert!(
            bulk == [all].into() || bulk == [all + 1].into(),
            "{bulk:?}, confirmed {all}"
        );
    }
    assert!(confirmed.iter().all(|n| *n > 2_000_000), "{confirmed:?}");
    assert!(beats.load(SeqCst) > 100, "{beats:?}");
}

/// faz-39/03: admin commands beside a running server used to write the
/// folder themselves: the event chain forked, a write of the server's could
/// be lost, and a new password had no effect until the next start.
#[test]
fn admin_commands_beside_a_running_server_go_through_it() {
    let (srv, token) = start("beside");
    let user = |password: &str| {
        let mut c = Command::new(BIN)
            .args(["admin", "user", "ada", "--role", "admin", "--data"])
            .arg(&srv.data)
            .stdin(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()
            .unwrap();
        writeln!(c.stdin.take().unwrap(), "{password}").unwrap();
        let out = c.wait_with_output().unwrap();
        assert!(out.status.success(), "{out:?}");
    };
    let sign_in = |password: &str| {
        let body = format!(r#"{{"user":"ada","password":"{password}"}}"#);
        json_call(&srv.addr, "POST", "/api/v1/session", &[], &body)
            .unwrap()
            .0
    };
    // Changes go on meanwhile; none may be refused.
    let done = std::sync::atomic::AtomicBool::new(false);
    std::thread::scope(|s| {
        let done = &done;
        let (addr, token) = (&srv.addr, &token);
        let busy = s.spawn(move || {
            let mut n = 0;
            while !done.load(std::sync::atomic::Ordering::Relaxed) {
                let path = "/api/v1/enroll-tokens";
                let auth = [("Authorization", format!("Bearer {token}"))];
                let r = json_call(addr, "POST", path, &auth, r#"{"name":"line"}"#).unwrap();
                assert_eq!(r.0, 201, "{}", r.1);
                n += 1;
            }
            n
        });
        user("the first password");
        assert_eq!(sign_in("the first password"), 200);
        user("the second password");
        assert_eq!(sign_in("the first password"), 401);
        assert_eq!(sign_in("the second password"), 200);
        done.store(true, std::sync::atomic::Ordering::Relaxed);
        assert!(busy.join().unwrap() > 0);
    });
    let log = get(&srv.addr, &token, "/api/v1/events/export");
    let log = log.split_once("\r\n\r\n").unwrap().1;
    edgeslot_tool::audit::verify(log, None).unwrap();
}
