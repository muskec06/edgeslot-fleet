//! What an admin command changes while the server runs. The server holds
//! the records and the chain of the event log in memory: a second process
//! that writes them forks the chain for good, and a user record it changed
//! is overwritten by the server's. So the command leaves the change in
//! `inbox/` and the server makes it, within a second, like any other change.
//!
//! `<id>.json` waits, `<id>.taken` is being made (also after a crash: a
//! record is put again as it is), `<id>.failed` holds the reason why not.
//! Both gone: it is done. Only who can write the data folder can leave one.

use std::fs;
use std::io::Write;
use std::os::unix::fs::{MetadataExt, OpenOptionsExt};
use std::path::{Path, PathBuf};
use std::time::{Duration, Instant};

use serde::{Deserialize, Serialize};

use crate::api::App;
use crate::store::{self, Store, Token, Tx};
use crate::users::User;

const DIR: &str = "inbox";

/// One admin command's change.
#[derive(Serialize, Deserialize)]
pub struct Change {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub token: Option<Token>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub user: Option<User>,
    /// The event's kind and message.
    pub event: (String, String),
}

impl Change {
    fn put(self, tx: &mut Tx) -> Result<(), String> {
        if let Some(t) = self.token {
            tx.put(t)?;
        }
        if let Some(u) = self.user {
            tx.put(u)?;
        }
        tx.event(&self.event.0, "", "cli", self.event.1);
        Ok(())
    }

    /// Makes the change in a folder no server holds.
    pub fn make(self, store: &Store) -> Result<(), String> {
        store.update(|tx| self.put(tx))?;
        store::take_unsettled().map_or(Ok(()), Err)
    }
}

/// Leaves a change for the running server and waits until it is made.
pub fn send(data: &Path, c: &Change, wait: Duration) -> Result<(), String> {
    let dir = data.join(DIR);
    let err = |p: &Path, e: std::io::Error| format!("{}: {e}", p.display());
    let bytes = serde_json::to_vec(c).map_err(|e| e.to_string())?;
    // Run as root, the files must still be the server's to read and remove.
    let owner = fs::metadata(data).map_err(|e| err(data, e))?;
    let give = |p: &Path| {
        let _ = std::os::unix::fs::chown(p, Some(owner.uid()), Some(owner.gid()));
    };
    if !dir.is_dir() {
        fs::create_dir_all(&dir).map_err(|e| err(&dir, e))?;
        give(&dir);
    }
    let base = dir.join(store::hex(&store::random(8)));
    let tmp = base.with_extension("tmp");
    let r = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(&tmp)
        .and_then(|mut f| f.write_all(&bytes))
        .and_then(|()| {
            give(&tmp);
            fs::rename(&tmp, base.with_extension("json"))
        });
    if let Err(e) = r {
        let _ = fs::remove_file(&tmp);
        return Err(err(&tmp, e));
    }
    let (waits, taken) = (base.with_extension("json"), base.with_extension("taken"));
    let failed = base.with_extension("failed");
    let end = Instant::now() + wait;
    loop {
        // In the order the server goes through them.
        if !waits.exists() && !taken.exists() {
            return match fs::read_to_string(&failed) {
                Ok(why) => {
                    let _ = fs::remove_file(&failed);
                    Err(format!("the running server refused it: {why}"))
                }
                Err(_) => Ok(()),
            };
        }
        // Taken back, unless the server takes it this moment.
        if Instant::now() > end && fs::remove_file(&waits).is_ok() {
            return Err(format!(
                "nothing was changed: the running server did not take the change within {} s \
                 (an older version? restart it, or stop it and run this again)",
                wait.as_secs()
            ));
        }
        std::thread::sleep(Duration::from_millis(50));
    }
}

impl App {
    /// Makes what admin commands left; the server's tick, every second.
    pub fn inbox_tick(&self) {
        let Ok(list) = fs::read_dir(self.store.dir().join(DIR)) else {
            return;
        };
        // All of it first: the renames below must not turn up in it.
        let list: Vec<PathBuf> = list.filter_map(|e| e.ok().map(|e| e.path())).collect();
        for p in list {
            let taken = p.with_extension("taken");
            match p.extension().and_then(|x| x.to_str()) {
                Some("json") => {
                    // First, so that nothing is made again every second if
                    // the folder cannot be written.
                    if let Err(e) = fs::rename(&p, &taken) {
                        eprintln!("edgeslot-fleet: {}: {e}", p.display());
                        continue;
                    }
                }
                Some("taken") => {}
                _ => continue,
            }
            if let Err(e) = self.take(&taken) {
                eprintln!("edgeslot-fleet: {}: {e}", p.display());
                let _ = fs::write(p.with_extension("failed"), e);
            }
            let _ = fs::remove_file(&taken);
        }
    }

    fn take(&self, p: &PathBuf) -> Result<(), String> {
        let c: Change = fs::read(p)
            .map_err(|e| e.to_string())
            .and_then(|b| serde_json::from_slice(&b).map_err(|e| e.to_string()))?;
        let user = c.user.as_ref().map(|u| u.id.clone());
        c.make(&self.store)?;
        // As when an admin sets a password in the panel.
        if let Some(name) = user {
            self.sessions.close_user(&name);
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::Arc;

    #[test]
    fn the_server_makes_what_a_command_left() {
        let dir = std::env::temp_dir().join(format!("es-fleet-inbox-{}", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        let app = Arc::new(App::new(Store::open(&dir).unwrap()));
        let change = |pass: &str| Change {
            token: None,
            user: Some(User::new("ada", crate::users::Role::Admin, pass, 1)),
            event: ("user.update".into(), "user ada".into()),
        };
        // No server takes it: taken back, nothing left behind.
        let e = send(&dir, &change("first password"), Duration::ZERO).unwrap_err();
        assert!(e.contains("nothing was changed"), "{e}");
        assert_eq!(fs::read_dir(dir.join(DIR)).unwrap().count(), 0);

        let stop = Arc::new(std::sync::atomic::AtomicBool::new(false));
        let (a, s) = (Arc::clone(&app), Arc::clone(&stop));
        let server = std::thread::spawn(move || {
            while !s.load(std::sync::atomic::Ordering::Relaxed) {
                a.inbox_tick();
                std::thread::sleep(Duration::from_millis(10));
            }
        });
        let wait = Duration::from_secs(20);
        send(&dir, &change("second password"), wait).unwrap();
        let hash = app.store.read(|d| d.users["ada"].password.clone());
        assert!(crate::users::verify_password("second password", &hash));
        app.store.read(|d| {
            let of: Vec<&str> = d.events.iter().map(|e| e.actor.as_str()).collect();
            assert_eq!(of, ["", "cli"], "{:?}", d.events); // after its start
        });
        // One that cannot be made says why.
        let mut bad = change("third password");
        bad.user.as_mut().unwrap().id = "../x".into();
        let e = send(&dir, &bad, wait).unwrap_err();
        assert!(e.contains("bad id"), "{e}");
        assert_eq!(fs::read_dir(dir.join(DIR)).unwrap().count(), 0);
        stop.store(true, std::sync::atomic::Ordering::Relaxed);
        server.join().unwrap();
        fs::remove_dir_all(&dir).unwrap();
    }
}
