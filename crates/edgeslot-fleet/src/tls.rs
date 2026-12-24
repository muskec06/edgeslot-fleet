//! The end of the certificate devices and browsers see (faz-38/01).
//!
//! The server speaks plain HTTP behind a proxy, but an expired
//! certificate there cuts every device off at once. With an https
//! `--public-url` it reads the certificate from outside, the way a device
//! meets it: `curl` to that address, about once a day. A built-in alert
//! opens before the end, once more in the last days and once more at the
//! end, and closes when a renewed certificate is served. A certificate
//! that cannot be read for a day opens an alert of its own.

use std::process::{Command, Stdio};
use std::sync::Mutex;

use serde_json::{json, Value};

use crate::alerts::{Alert, AlertRule};
use crate::api::App;
use crate::store;

/// The rule id of both built-in alerts: no rule record.
pub const BUILTIN_RULE: &str = "builtin-tls";
const SUBJECT: &str = "Server certificate";
pub const EXPIRING_KIND: &str = "tls.expiring";
pub const UNREAD_KIND: &str = "tls.unread";

const DAY: u64 = 86_400;
/// The alert opens this long before the end ...
const WARN: u64 = 21 * DAY;
/// ... and is raised again this long before it.
const URGENT: u64 = 7 * DAY;
/// A certificate that could not be read for this long is an alert.
const UNREAD_AFTER: u64 = DAY;

#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Cert {
    /// Unix times; 0: not named.
    pub start: u64,
    pub end: u64,
}

impl Cert {
    /// 0: fine, 1: ends soon, 2: ends within days, 3: over. A certificate
    /// made for a short life warns in its last quarter and twelfth, so one
    /// renewed at a third of its life (the usual ACME habit) stays quiet.
    fn stage(&self, now: u64) -> u8 {
        let life = match self.start {
            0 => u64::MAX,
            s => self.end.saturating_sub(s),
        };
        let left = self.end.saturating_sub(now);
        if left == 0 {
            3
        } else if left <= URGENT.min(life / 12) {
            2
        } else if left <= WARN.min(life / 4) {
            1
        } else {
            0
        }
    }
}

#[derive(Default)]
struct Watch {
    cert: Option<Cert>,
    /// When `cert` was read.
    read: u64,
    /// Why the last read failed (empty: it did not).
    error: String,
    /// Since when reads fail (0: they do not).
    failing: u64,
    /// When the next read is due.
    next: u64,
}

/// What the server knows of its own certificate (memory only: it is read
/// again at each start).
#[derive(Default)]
pub struct Tls(Mutex<Watch>);

impl Tls {
    fn lock(&self) -> std::sync::MutexGuard<'_, Watch> {
        self.0.lock().unwrap_or_else(|p| p.into_inner())
    }

    /// The end of the certificate last read (0: none).
    pub fn end(&self) -> u64 {
        self.lock().cert.map_or(0, |c| c.end)
    }
}

/// Reads the certificate `url` answers with. It is not checked (`-k`, an
/// expired one must still name its end) and nothing secret is sent.
fn read(url: &str) -> Result<Cert, String> {
    let out = Command::new("curl")
        .args(["-q", "-vsSkI", "--max-time", "20", "-o", "/dev/null"])
        .arg(format!("{url}/healthz"))
        .env("LC_ALL", "C")
        .stdin(Stdio::null())
        .output()
        .map_err(|e| format!("curl: {e}"))?;
    parse(&String::from_utf8_lossy(&out.stderr))
}

/// The dates in `curl -v`'s text, after "Server certificate" (a proxy's
/// own certificate may come before it).
fn parse(text: &str) -> Result<Cert, String> {
    let mut cert = Cert { start: 0, end: 0 };
    let mut server = false;
    for l in text.lines() {
        let l = l.trim_start_matches('*').trim();
        server |= l.starts_with("Server certificate");
        if !server {
            continue;
        }
        if let Some(d) = l.strip_prefix("start date:") {
            cert.start = time(d).unwrap_or(0);
        } else if let Some(d) = l.strip_prefix("expire date:") {
            cert.end = time(d).ok_or(format!("unknown date {:?}", d.trim()))?;
        }
    }
    if cert.end != 0 {
        return Ok(cert);
    }
    let why = text.lines().rfind(|l| l.starts_with("curl:"));
    Err(why
        .unwrap_or("curl did not name the certificate's end")
        .chars()
        .take(200)
        .collect())
}

/// `Dec  5 03:49:33 2026 GMT` (OpenSSL) or `Sat, 05 Dec 2026 03:49:33 GMT`
/// (GnuTLS) as a Unix time.
fn time(s: &str) -> Option<u64> {
    const MONTHS: &str = "JanFebMarAprMayJunJulAugSepOctNovDec";
    let (mut month, mut day, mut year, mut clock) = (None, None, None, None);
    for w in s.split([' ', ',']).filter(|w| !w.is_empty()) {
        if w.contains(':') {
            let mut p = w.split(':').map(|x| x.parse::<u64>().ok());
            clock = Some(p.next()?? * 3600 + p.next()?? * 60 + p.next()??);
        } else if let Ok(n) = w.parse::<u32>() {
            if n > 31 {
                year = Some(n);
            } else {
                day = Some(n);
            }
        } else if let Some(i) = MONTHS.find(w).filter(|i| w.len() == 3 && i % 3 == 0) {
            month = Some(i as u32 / 3 + 1);
        }
    }
    let days = crate::daily::days_from_civil(i64::from(year?), month?, day?);
    Some(u64::try_from(days).ok()? * DAY + clock?)
}

impl App {
    /// The https address whose certificate is watched.
    pub(crate) fn tls_url(&self) -> Option<&str> {
        let u = self.public_url.as_deref()?;
        u.starts_with("https://").then_some(u)
    }

    /// What `/info` and the panel show (null without an https address).
    pub fn tls_view(&self) -> Value {
        if self.tls_url().is_none() {
            return Value::Null;
        }
        let now = self.now();
        let w = self.tls.lock();
        json!({
            "expires": w.cert.map(|c| c.end),
            "stage": w.cert.map(|c| c.stage(now)),
            "read": w.cert.map(|_| w.read),
            "error": (!w.error.is_empty()).then_some(&w.error),
        })
    }

    /// Reads the certificate when that is due and opens, raises or closes
    /// the alerts. It waits for curl: the server calls it on a thread of
    /// its own.
    pub fn tls_tick(&self) {
        self.tls_tick_with(&read);
    }

    fn tls_tick_with(&self, read: &dyn Fn(&str) -> Result<Cert, String>) {
        let Some(url) = self.tls_url() else { return };
        if self.now() >= self.tls.lock().next {
            let got = read(url);
            let now = self.now();
            let mut w = self.tls.lock();
            match got {
                Ok(c) => {
                    w.cert = Some(c);
                    w.read = now;
                    w.error.clear();
                    w.failing = 0;
                    w.next = now
                        + match c.stage(now) {
                            0 => DAY,
                            3 => 60,
                            _ => 3600,
                        };
                }
                Err(e) => {
                    if w.failing == 0 {
                        w.failing = now;
                    }
                    w.error = e;
                    w.next = now + 60;
                }
            }
        }
        let now = self.now();
        let (cert, unread) = {
            let w = self.tls.lock();
            let long = w.failing != 0 && now.saturating_sub(w.failing) >= UNREAD_AFTER;
            (w.cert, (w.failing == 0, long, w.error.clone()))
        };
        // Nothing read since the start: an alert from before it stays.
        if let Some(c) = cert {
            let stage = c.stage(now);
            let end = crate::groups::utc(c.end);
            let message = match stage {
                3 => format!(
                    "the certificate of {url} expired {end}: devices refuse this server until it is renewed"
                ),
                _ => format!(
                    "the certificate of {url} expires in {} day(s), {end}: renew it and reload the proxy",
                    c.end.saturating_sub(now).div_ceil(DAY)
                ),
            };
            self.builtin_alert(BUILTIN_RULE, EXPIRING_KIND, SUBJECT, stage, message, now);
        }
        let (fine, long, error) = unread;
        if fine || long {
            let message = format!(
                "the certificate of {url} could not be read for a day, so its end is not watched: {error}"
            );
            self.builtin_alert(
                BUILTIN_RULE,
                UNREAD_KIND,
                SUBJECT,
                u8::from(long),
                message,
                now,
            );
        }
    }

    /// The stage a built-in alert is open at (0: it is not).
    pub(crate) fn builtin_stage(&self, builtin: &str, kind: &str) -> u8 {
        self.store.read(|d| {
            d.alerts
                .values()
                .find(|a| a.rule == builtin && a.kind == kind && a.closed == 0)
                .map_or(0, |a| a.key.parse().unwrap_or(0))
        })
    }

    /// Brings one built-in alert to `stage` (0: closed). A higher stage
    /// than before notifies again, also when it was silenced.
    pub(crate) fn builtin_alert(
        &self,
        builtin: &str,
        kind: &str,
        subject: &str,
        stage: u8,
        message: String,
        now: u64,
    ) {
        let find = |d: &store::Data| {
            d.alerts
                .values()
                .find(|a| a.rule == builtin && a.kind == kind && a.closed == 0)
                .cloned()
        };
        let key = stage.to_string();
        let news = self.store.update(|tx| {
            let was = find(&tx.data);
            if stage == 0 {
                let mut a = was?;
                a.closed = now;
                tx.event("alert.resolved", "", "", format!("{}: resolved", a.subject));
                tx.keep(a.clone());
                return Some((a, "resolved"));
            }
            let raised = was.as_ref().map_or(0, |a| a.key.parse::<u8>().unwrap_or(0)) < stage;
            if was
                .as_ref()
                .is_some_and(|a| a.key == key && a.message == message)
            {
                return None;
            }
            let mut a = was.unwrap_or_else(|| Alert {
                id: format!("a{}", store::hex(&store::random(5))),
                rule: builtin.into(),
                kind: kind.into(),
                key: String::new(),
                device: String::new(),
                subject: subject.into(),
                message: String::new(),
                opened: now,
                closed: 0,
                clear_since: 0,
                acked_by: String::new(),
            });
            a.key = key;
            a.message = message;
            if raised {
                a.acked_by.clear();
                tx.event(
                    "alert.open",
                    "",
                    "",
                    format!("{}: {}", a.subject, a.message),
                );
            }
            tx.keep(a.clone());
            raised.then_some((a, "open"))
        });
        let Some((a, state)) = news else { return };
        if state == "resolved" && !a.acked_by.is_empty() {
            return;
        }
        // It concerns the whole fleet: to every webhook that hears of
        // every device.
        let targets: std::collections::BTreeSet<String> = self.store.read(|d| {
            d.alert_rules
                .values()
                .filter(|r| r.enabled && r.selector.is_empty() && r.kind != "sites.report")
                .flat_map(|r| r.targets.iter().cloned())
                .collect()
        });
        let rule = AlertRule {
            id: builtin.into(),
            name: a.subject.clone(),
            kind: a.kind.clone(),
            minutes: 0,
            percent: None,
            selector: Default::default(),
            targets: targets.into_iter().collect(),
            enabled: true,
            created: 0,
            created_by: String::new(),
        };
        self.enqueue(&rule, &a, state, now);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::store::Store;
    use std::sync::atomic::Ordering;

    const T0: u64 = 1_800_000_000;

    #[test]
    fn dates_of_both_curl_tls_libraries_are_read() {
        let text = "* Proxy certificate:\n*  expire date: Jan  1 00:00:00 2030 GMT\n\
            * Server certificate:\n*  subject: CN=x\n*  start date: Dec 23 03:49:33 2026 GMT\n\
            *  expire date: Mar  3 03:49:33 2027 GMT\n< HTTP/1.1 200 OK\n";
        let c = parse(text).unwrap();
        assert_eq!(crate::groups::utc(c.start), "2026-12-23T03:49:33Z");
        assert_eq!(crate::groups::utc(c.end), "2027-03-03T03:49:33Z");
        assert_eq!(time(" Wed, 03 Mar 2027 03:49:33 GMT"), Some(c.end));
        for bad in ["", "soon", "Mar 3 2027", "Foo 3 03:49:33 2027 GMT"] {
            assert_eq!(time(bad), None, "{bad}");
        }
        let e = parse("* Trying\ncurl: (7) Failed to connect to x port 443\n").unwrap_err();
        assert!(e.contains("(7)"), "{e}");
        assert!(parse("* Server certificate:\n*  expire date: whenever\n").is_err());
    }

    #[test]
    fn a_short_certificate_warns_later() {
        let at = |life: u64, left: u64| {
            Cert {
                start: T0 - (life - left) * DAY,
                end: T0 + left * DAY,
            }
            .stage(T0)
        };
        assert_eq!([at(90, 30), at(90, 22), at(90, 21)], [0, 0, 1]);
        assert_eq!([at(90, 8), at(90, 7), at(90, 0)], [1, 2, 3]);
        assert_eq!([at(3650, 22), at(3650, 21)], [0, 1]);
        // Renewed at a third of its life: never an alert.
        assert_eq!([at(45, 15), at(45, 11), at(6, 2)], [0, 1, 0]);
    }

    fn app(name: &str) -> (App, std::path::PathBuf) {
        let dir = std::env::temp_dir().join(format!("es-fleet-tls-{name}-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        let mut app = App::new(Store::open(&dir).unwrap());
        app.public_url = Some("https://fleet.example".into());
        app.clock.store(T0, Ordering::Relaxed);
        app.store.update(|tx| {
            for (id, kind, site, enabled) in [
                ("r1", "device.offline", "", true),
                ("r2", "plugin.problem", "", true),
                ("r3", "device.offline", "izmir", true),
                ("r4", "sites.report", "", true),
                ("r5", "device.offline", "", false),
            ] {
                let target = if id == "r2" { "r1" } else { id };
                let mut r: AlertRule = serde_json::from_value(json!({
                    "id": id, "name": id, "kind": kind, "minutes": 5,
                    "targets": [format!("https://{target}.example/in")],
                    "enabled": enabled, "created": 0, "created_by": ""}))
                .unwrap();
                if !site.is_empty() {
                    r.selector.insert("site".into(), site.into());
                }
                tx.put(r).unwrap();
            }
        });
        (app, dir)
    }

    fn open(app: &App) -> Vec<(String, String, String)> {
        app.store.read(|d| {
            let a = d.alerts.values().filter(|a| a.closed == 0);
            a.map(|a| (a.kind.clone(), a.key.clone(), a.acked_by.clone()))
                .collect()
        })
    }

    /// The states and targets of the messages queued since the last call.
    fn sent(app: &App) -> Vec<(String, String)> {
        let mut q = app.alerts.queue.lock().unwrap();
        q.drain(..)
            .map(|d| (d.body["state"].as_str().unwrap().to_string(), d.target))
            .collect()
    }

    #[test]
    fn the_alert_opens_rises_and_closes_with_the_certificate() {
        let (app, dir) = app("stages");
        let end = T0 + 90 * DAY;
        let cert = |end| move |_: &str| Ok(Cert { start: T0, end });
        let at = |t: u64| app.clock.store(t, Ordering::Relaxed);
        let msg = |s: &str| vec![(s.to_string(), "https://r1.example/in".to_string())];

        app.tls_tick_with(&cert(end));
        assert!(open(&app).is_empty() && sent(&app).is_empty());
        assert_eq!(app.tls_view()["expires"], end);
        assert_eq!(app.tls_view()["stage"], 0);
        // Read once a day, not at every tick.
        at(T0 + DAY - 1);
        app.tls_tick_with(&|_| panic!("read too early"));

        at(end - 21 * DAY);
        app.tls_tick_with(&cert(end));
        assert_eq!(open(&app), [(EXPIRING_KIND.into(), "1".into(), "".into())]);
        assert_eq!(sent(&app), msg("open"));
        // The regular alert tick leaves it alone, a day later it only counts.
        app.alerts_tick();
        at(end - 20 * DAY);
        app.tls_tick_with(&cert(end));
        assert_eq!(open(&app).len(), 1);
        assert!(sent(&app).is_empty());
        app.store.update(|tx| {
            let mut a = tx.data.alerts.values().next().cloned().unwrap();
            assert!(a.message.contains("20 day(s)"), "{}", a.message);
            a.acked_by = "ada".into();
            tx.put(a).unwrap();
        });

        // Silenced, but the last week and the end are news again.
        at(end - 7 * DAY);
        app.tls_tick_with(&cert(end));
        assert_eq!(open(&app), [(EXPIRING_KIND.into(), "2".into(), "".into())]);
        assert_eq!(sent(&app), msg("open"));
        at(end);
        app.tls_tick_with(&cert(end));
        assert_eq!(open(&app)[0].1, "3");
        assert_eq!(sent(&app), msg("open"));
        assert_eq!(app.tls_view()["stage"], 3);

        // Expired: read every minute, so a renewal closes it soon.
        at(end + 60);
        app.tls_tick_with(&cert(end + 90 * DAY));
        assert!(open(&app).is_empty());
        assert_eq!(sent(&app), msg("resolved"));
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn a_certificate_nobody_can_read_is_not_silent() {
        let (mut app, dir) = app("unread");
        let fail = |_: &str| Err("curl: (6) Could not resolve host".to_string());
        let ok = |_: &str| {
            Ok(Cert {
                start: T0,
                end: T0 + 90 * DAY,
            })
        };
        app.tls_tick_with(&fail);
        assert!(app.tls_view()["error"].as_str().unwrap().contains("(6)"));
        assert!(app.tls_view()["expires"].is_null());
        assert!(open(&app).is_empty());
        app.clock.store(T0 + DAY, Ordering::Relaxed);
        app.tls_tick_with(&fail);
        app.tls_tick_with(&fail);
        assert_eq!(open(&app)[0].0, UNREAD_KIND);
        assert_eq!(sent(&app).len(), 1);
        app.clock.store(T0 + DAY + 60, Ordering::Relaxed);
        app.tls_tick_with(&ok);
        assert!(open(&app).is_empty());
        assert!(app.tls_view()["error"].is_null());

        // Without an https address nothing is watched, and an alert left
        // from before closes with the rules' orphans.
        app.clock.store(T0 + 90 * DAY, Ordering::Relaxed);
        app.tls_tick_with(&ok);
        assert_eq!(open(&app).len(), 1);
        app.public_url = Some("http://10.0.0.5:8640".into());
        app.tls_tick_with(&|_| panic!("read without https"));
        app.alerts_tick();
        assert!(open(&app).is_empty());
        assert!(app.tls_view().is_null());
        let _ = std::fs::remove_dir_all(&dir);
    }
}
