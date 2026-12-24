//! The space left on the data folder's disk (faz-39/01): a metric, a line
//! on the Alerts page and a built-in alert. On a full disk the server keeps
//! answering devices and refuses what it cannot write.

use edgeslotd::install::{disk_state, DiskState};
use serde_json::{json, Value};

use crate::api::App;

/// The rule id of the built-in alert: no rule record.
pub const BUILTIN_RULE: &str = "builtin-disk";
pub const LOW_KIND: &str = "disk.low";

/// Where the first and the second stage begin, for a disk of `total` bytes:
/// a tenth and a thirtieth, but on a large disk 1 GB and 200 MB.
fn marks(total: u64) -> (u64, u64) {
    ((total / 10).min(1 << 30), (total / 30).min(200 << 20))
}

/// The same for inodes: a tenth and a thirtieth, at most 50 000 and 5000.
fn file_marks(total: u64) -> (u64, u64) {
    ((total / 10).min(50_000), (total / 30).min(5000))
}

/// 0: enough, 1: low, 2: nearly full. A stage ends only a quarter above the
/// mark where it began, so that it does not flap.
fn stage_of(free: u64, (low, urgent): (u64, u64), was: u8) -> u8 {
    let below = |mark: u64, held: bool| free < if held { mark + mark / 4 } else { mark };
    if below(urgent, was >= 2) {
        2
    } else {
        u8::from(below(low, was >= 1))
    }
}

/// The worse of space and inodes; a read-only disk is as good as full.
fn stage(d: &DiskState, was: u8) -> u8 {
    if d.read_only {
        return 2;
    }
    stage_of(d.free, marks(d.total), was).max(stage_of(
        d.files_free,
        file_marks(d.files_total),
        was,
    ))
}

/// "85 MB"
fn mb(bytes: u64) -> String {
    match bytes >> 20 {
        n if n >= 10 * 1024 => format!("{} GB", n >> 10),
        n => format!("{n} MB"),
    }
}

impl App {
    /// What `/info` and the panel show (null when the disk does not say).
    pub fn disk_view(&self) -> Value {
        match disk_state(self.store.dir()) {
            None => Value::Null,
            Some(d) => json!({
                "free": d.free,
                "total": d.total,
                "files_free": d.files_free,
                "files_total": d.files_total,
                "read_only": d.read_only,
                "stage": stage(&d, 0),
                "unwritten": self.store.unwritten(),
            }),
        }
    }

    /// Opens, raises or closes the alert; the server calls it every second.
    pub fn disk_tick(&self) {
        if let Some(d) = disk_state(self.store.dir()) {
            self.disk_check(&d);
        }
    }

    fn disk_check(&self, d: &DiskState) {
        let was = self.builtin_stage(BUILTIN_RULE, LOW_KIND);
        let s = stage(d, was);
        // The same stage says the same, unless the disk went read-only.
        if s == was && !(d.read_only && !self.disk_said_read_only()) {
            return;
        }
        // Without the free amounts: they change all the time.
        let mark = |m: (u64, u64)| if s == 2 { m.1 } else { m.0 };
        let mut message = if d.read_only {
            READ_ONLY.to_string()
        } else if stage_of(d.free, marks(d.total), was) == s {
            let (m, t) = (mark(marks(d.total)), d.total);
            format!(
                "less than {} of {} is left where the data folder is",
                mb(m),
                mb(t)
            )
        } else {
            let (m, t) = (mark(file_marks(d.files_total)), d.files_total);
            format!("fewer than {m} of {t} inodes are left where the data folder is")
        };
        if s == 2 && !d.read_only {
            message += ": once none is left, changes are refused until there is";
        }
        let now = self.now();
        self.builtin_alert(BUILTIN_RULE, LOW_KIND, "Server disk", s, message, now);
    }

    fn disk_said_read_only(&self) -> bool {
        self.store.read(|d| {
            d.alerts
                .values()
                .any(|a| a.rule == BUILTIN_RULE && a.closed == 0 && a.message == READ_ONLY)
        })
    }
}

/// The kernel does that after an error in the file system.
const READ_ONLY: &str =
    "the disk of the data folder is read-only, maybe after a disk error (see dmesg): \
    changes are refused until it is checked (fsck) and mounted again";

#[cfg(test)]
mod tests {
    use super::*;
    use crate::store::Store;

    const MB: u64 = 1 << 20;

    fn space(free: u64, total: u64) -> DiskState {
        DiskState {
            free: free * MB,
            total: total * MB,
            ..Default::default()
        }
    }

    #[test]
    fn stages_follow_the_size_of_the_disk_and_do_not_flap() {
        for (free, total, was, want) in [
            (50, 100, 0, 0),
            (9, 100, 0, 1),
            (11, 100, 0, 0),
            (11, 100, 1, 1),
            (13, 100, 1, 0),
            (3, 100, 1, 2),
            (4, 100, 2, 2),
            (5, 100, 2, 1),
            (0, 100, 0, 2),
            (2_000, 1_000_000, 0, 0),
            (1_000, 1_000_000, 0, 1),
            (199, 1_000_000, 0, 2),
        ] {
            assert_eq!(
                stage(&space(free, total), was),
                want,
                "{free} {total} {was}"
            );
        }
        assert_eq!((mb(5 * MB), mb(20 << 30)), ("5 MB".into(), "20 GB".into()));
    }

    #[test]
    fn a_low_disk_opens_one_alert_that_closes_with_space() {
        let dir = std::env::temp_dir().join(format!("es-fleet-disk-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        let app = App::new(Store::open(&dir).unwrap());
        let open = || {
            app.store.read(|d| {
                d.alerts
                    .values()
                    .filter(|a| a.closed == 0)
                    .map(|a| (a.kind.clone(), a.key.clone()))
                    .collect::<Vec<_>>()
            })
        };
        app.disk_check(&space(50, 100));
        assert!(open().is_empty());
        app.disk_check(&space(8, 100));
        assert_eq!(open(), [(LOW_KIND.to_string(), "1".to_string())]);
        // Also when its record cannot be written, and only once.
        std::fs::rename(dir.join("alerts"), dir.join("gone")).unwrap();
        let events = || app.store.read(|d| d.events.len());
        app.disk_check(&space(0, 100));
        let n = events();
        app.disk_check(&space(0, 100));
        assert_eq!((open()[0].1.as_str(), events()), ("2", n));
        assert_eq!(app.store.unwritten(), 1);
        std::fs::rename(dir.join("gone"), dir.join("alerts")).unwrap();
        app.store.retry_writes();
        assert_eq!(app.store.unwritten(), 0);
        let again = App::new(Store::open(&dir).unwrap());
        assert_eq!(again.builtin_stage(BUILTIN_RULE, LOW_KIND), 2);
        // The rules' tick leaves it open.
        app.alerts_tick();
        assert_eq!(open().len(), 1);
        app.disk_check(&space(90, 100));
        assert!(open().is_empty());
        // Inodes and a read-only disk open it as well.
        let said = || {
            app.store.read(|d| {
                d.alerts
                    .values()
                    .find(|a| a.closed == 0)
                    .unwrap()
                    .message
                    .clone()
            })
        };
        app.disk_check(&DiskState {
            files_free: 30,
            files_total: 400,
            ..space(90, 100)
        });
        assert!(
            said().starts_with("fewer than 40 of 400 inodes"),
            "{}",
            said()
        );
        app.disk_check(&DiskState {
            files_free: 0,
            files_total: 400,
            ..space(90, 100)
        });
        app.disk_check(&DiskState {
            read_only: true,
            ..space(90, 100)
        });
        assert_eq!(said(), READ_ONLY);
        app.disk_check(&space(90, 100));
        assert!(open().is_empty());
        assert!(app.disk_view()["total"].as_u64().unwrap() > 0);
        let _ = std::fs::remove_dir_all(&dir);
    }
}
