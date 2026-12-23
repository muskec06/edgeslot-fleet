//! One change to many records (faz-39/02): labels of the whole fleet, a
//! rollout's wave, a bulk action. A file a record, each fsynced under the
//! store's lock, kept every heartbeat waiting (4 s for 10 000 devices, x86).
//! Instead the change as a whole is one file, `batches/<n>.json`, durable
//! before anyone is told, all or nothing; memory has it at once, and the
//! records are written after the lock ([`crate::store::Store::write_later`]).
//! When all of them are on disk the file is removed. A server that starts
//! with one left makes its change again: a device's record says up to which
//! batch it already has, a new record is made only when it is missing.

use std::collections::{BTreeMap, BTreeSet, HashMap, HashSet};
use std::io::Write;
use std::path::{Path, PathBuf};

use serde::{Deserialize, Serialize};

use crate::actions::Action;
use crate::store::{Data, Device, Record};

pub const DIR: &str = "batches";

/// What changes on a device's record.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct Patch {
    #[serde(skip_serializing_if = "BTreeMap::is_empty")]
    pub labels: BTreeMap<String, String>,
    /// Labels taken away, before `labels` are set.
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub unlabel: Vec<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub channel: Option<String>,
    /// Package to version; none: no longer pinned.
    #[serde(skip_serializing_if = "BTreeMap::is_empty")]
    pub pins: BTreeMap<String, Option<String>>,
}

impl Patch {
    pub fn pin(package: &str, version: Option<&str>) -> Patch {
        Patch {
            pins: [(package.to_string(), version.map(String::from))].into(),
            ..Patch::default()
        }
    }

    pub fn apply(&self, d: &mut Device) {
        for k in &self.unlabel {
            d.labels.remove(k);
        }
        d.labels.extend(self.labels.clone());
        if let Some(c) = &self.channel {
            d.channel = c.clone();
        }
        for (p, v) in &self.pins {
            match v {
                Some(v) => d.pins.insert(p.clone(), v.clone()),
                None => d.pins.remove(p),
            };
        }
    }
}

/// One patch and the devices it is for.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Group {
    pub patch: Patch,
    pub devices: Vec<String>,
}

#[derive(Debug, Default, Serialize, Deserialize)]
#[serde(default)]
pub struct Batch {
    pub seq: u64,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub groups: Vec<Group>,
    /// New records.
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub actions: Vec<Action>,
}

/// A record's kind and id.
pub type Key = (&'static str, String);

impl Batch {
    /// Makes the change in memory; answers the records to write. `again`:
    /// after a restart, some may have been written.
    pub fn apply(self, data: &mut Data, again: bool) -> Vec<Key> {
        let mut keys = Vec::new();
        // Devices this batch changed: several groups may name one.
        let mut mine: HashSet<&str> = HashSet::new();
        for g in &self.groups {
            for id in &g.devices {
                let Some(d) = data.devices.get_mut(id) else {
                    continue;
                };
                if d.batch < self.seq {
                    mine.insert(id);
                    keys.push((Device::KIND, id.clone()));
                } else if !mine.contains(id.as_str()) {
                    continue; // its record has it
                }
                g.patch.apply(d);
                d.batch = self.seq;
            }
        }
        for a in self.actions {
            let missing = !data.actions.contains_key(&a.id) && data.devices.contains_key(&a.device);
            if !again || missing {
                keys.push((Action::KIND, a.id.clone()));
                data.actions.insert(a.id.clone(), a);
            }
        }
        keys
    }
}

pub fn path(dir: &Path, seq: u64) -> PathBuf {
    dir.join(DIR).join(format!("{seq}.json"))
}

/// Writes a batch's file: whole, or it is not there. Without `sync` it is
/// durable only after [`sync`].
pub fn write(dir: &Path, b: &Batch, sync: bool) -> Result<(), String> {
    let bytes = serde_json::to_vec(b).map_err(|e| e.to_string())?;
    let p = path(dir, b.seq);
    let r = std::fs::File::create(&p).and_then(|mut f| {
        f.write_all(&bytes)?;
        if sync {
            f.sync_all()?;
        }
        Ok(())
    });
    r.map_err(|e| {
        let _ = std::fs::remove_file(&p);
        format!("{}: {e}", p.display())
    })
}

/// fsyncs a batch's file, if it is still needed.
pub fn sync(dir: &Path, seq: u64) -> Result<(), String> {
    let p = path(dir, seq);
    match std::fs::File::open(&p).and_then(|f| f.sync_all()) {
        Err(e) if e.kind() != std::io::ErrorKind::NotFound => Err(format!("{}: {e}", p.display())),
        _ => Ok(()),
    }
}

/// The batches left in the folder, oldest first. One that a crash cut short
/// was confirmed to nobody: it changes nothing, and its file goes with the
/// others. Files are not touched here: a command may read the folder of a
/// running server.
pub fn left(dir: &Path) -> Result<Vec<Batch>, String> {
    let d = dir.join(DIR);
    let err = |p: &Path, e: std::io::Error| format!("{}: {e}", p.display());
    std::fs::create_dir_all(&d).map_err(|e| err(&d, e))?;
    let mut all = Vec::new();
    for e in std::fs::read_dir(&d).map_err(|e| err(&d, e))? {
        let p = e.map_err(|e| err(&d, e))?.path();
        let name = p.file_name().and_then(|n| n.to_str());
        let Some(seq) = name
            .and_then(|n| n.strip_suffix(".json"))
            .and_then(|n| n.parse().ok())
        else {
            continue;
        };
        let b = match std::fs::read(&p) {
            Ok(b) => b,
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => continue,
            Err(e) => return Err(err(&p, e)),
        };
        all.push(match serde_json::from_slice::<Batch>(&b) {
            Ok(b) if b.seq == seq => b,
            _ => Batch {
                seq,
                ..Batch::default()
            },
        });
    }
    all.sort_by_key(|b| b.seq);
    Ok(all)
}

/// Which batches' files are still needed.
#[derive(Default)]
pub struct Owed {
    files: BTreeSet<u64>,
    /// A record not on disk as memory has it: its oldest and its newest
    /// batch the disk lacks.
    records: HashMap<Key, (u64, u64)>,
}

impl Owed {
    pub fn add(&mut self, seq: u64, keys: &[Key]) {
        self.files.insert(seq);
        for k in keys {
            self.records.entry(k.clone()).or_insert((seq, seq)).1 = seq;
        }
    }

    /// `key` is written (or removed) with what batches up to `seq` changed.
    pub fn written(&mut self, key: &Key, seq: u64) {
        if let Some(o) = self.records.get_mut(key) {
            if seq >= o.1 {
                self.records.remove(key);
            } else {
                o.0 = o.0.max(seq + 1);
            }
        }
    }

    pub fn has(&self, key: &Key) -> bool {
        self.records.contains_key(key)
    }

    pub fn records(&self) -> impl Iterator<Item = &Key> {
        self.records.keys()
    }

    /// No batch's file is left.
    pub fn none(&self) -> bool {
        self.files.is_empty()
    }

    /// The batches whose every record is written.
    pub fn done(&self) -> Vec<u64> {
        let first = self.records.values().map(|o| o.0).min();
        self.files
            .iter()
            .copied()
            .filter(|s| first.map_or(true, |f| *s < f))
            .collect()
    }

    pub fn forget(&mut self, seqs: &[u64]) {
        self.files.retain(|s| !seqs.contains(s));
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::store::Store;
    use serde_json::json;

    fn tmp(name: &str) -> PathBuf {
        let d = std::env::temp_dir().join(format!("es-fleet-batch-{name}-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&d);
        d
    }

    fn device(i: usize) -> Device {
        serde_json::from_value(json!({
            "id": format!("d{i}"), "name": format!("gw-{i}"), "public_key": "", "enrolled": 1,
            "labels": {"old": "1"}}))
        .unwrap()
    }

    fn action(id: &str, device: &str, state: &str) -> Action {
        serde_json::from_value(json!({
            "id": id, "device": device, "action": "restart-plugin", "plugin": "meter",
            "state": state, "created": 1, "created_by": "ada"}))
        .unwrap()
    }

    fn all(n: usize) -> Vec<String> {
        (0..n).map(|i| format!("d{i}")).collect()
    }

    fn set(k: &str, v: &str, devices: Vec<String>) -> Vec<Group> {
        let patch = Patch {
            labels: [(k.to_string(), v.to_string())].into(),
            unlabel: vec!["old".into()],
            ..Patch::default()
        };
        vec![Group { patch, devices }]
    }

    fn files(dir: &Path) -> usize {
        std::fs::read_dir(dir.join(DIR)).unwrap().count()
    }

    fn label(s: &Store, id: &str, k: &str) -> Option<String> {
        s.read(|d| d.devices[id].labels.get(k).cloned())
    }

    /// As `serve` has it, but the test writes the records itself.
    fn store(dir: &Path, n: usize) -> Store {
        let s = Store::open(dir).unwrap();
        s.update(|tx| (0..n).try_for_each(|i| tx.put(device(i))))
            .unwrap();
        s.writes_later();
        s
    }

    #[test]
    fn a_change_to_many_is_whole_after_a_crash_and_newer_ones_stay() {
        let dir = tmp("crash");
        let s = store(&dir, 4);
        s.update(|tx| tx.patch(set("a", "1", all(4)))).unwrap();
        s.update(|tx| {
            tx.patch(vec![Group {
                patch: Patch::pin("meter", Some("2")),
                devices: all(3),
            }])
        })
        .unwrap();
        s.update(|tx| {
            tx.add_actions(vec![
                action("x1", "d1", "queued"),
                action("x2", "d2", "queued"),
                action("x3", "gone", "queued"),
            ])
        })
        .unwrap();
        // Later changes to single records, written at once.
        s.update(|tx| {
            let mut d = tx.data.devices["d1"].clone();
            d.labels.insert("a".into(), "newer".into());
            d.pins.clear();
            tx.put(d).unwrap();
            tx.put(action("x1", "d1", "done")).unwrap();
            tx.remove::<Device>("d2").unwrap();
        });
        assert_eq!(files(&dir), 3);
        assert_eq!(crate::store::take_unsettled(), None);
        // Killed here: another start makes the rest.
        for _ in 0..2 {
            let s = Store::open(&dir).unwrap();
            assert_eq!(label(&s, "d0", "a").as_deref(), Some("1"));
            assert_eq!(label(&s, "d3", "a").as_deref(), Some("1"));
            assert_eq!(label(&s, "d0", "old"), None);
            assert_eq!(label(&s, "d1", "a").as_deref(), Some("newer"));
            s.read(|d| {
                assert_eq!(d.devices["d0"].pins["meter"], "2");
                assert!(d.devices["d1"].pins.is_empty() && d.devices["d3"].pins.is_empty());
                assert!(!d.devices.contains_key("d2"));
                assert_eq!(d.actions.keys().collect::<Vec<_>>(), ["x1"]);
                assert_eq!(d.actions["x1"].state, "done");
                assert_eq!(d.batch, 3);
            });
        }
        // Started for good: written, the files go, the numbers go on.
        let s = Store::open(&dir).unwrap();
        s.writes_later();
        s.flush();
        assert_eq!(files(&dir), 0);
        s.update(|tx| tx.patch(set("b", "2", all(4)))).unwrap();
        drop(s);
        let s = Store::open(&dir).unwrap();
        assert_eq!(label(&s, "d0", "b").as_deref(), Some("2"));
        assert_eq!(s.read(|d| d.batch), 4);
        s.flush();
        let s = Store::open(&dir).unwrap();
        assert_eq!(s.read(|d| d.batch), 4);
        assert_eq!(files(&dir), 0);
        // Half a file: nobody was told, nothing of it is made.
        s.writes_later();
        s.update(|tx| tx.patch(set("c", "3", all(2)))).unwrap();
        let p = path(&dir, 5);
        let whole = std::fs::read(&p).unwrap();
        for cut in [0, whole.len() / 2] {
            std::fs::write(&p, &whole[..cut]).unwrap();
            let s = Store::open(&dir).unwrap();
            assert_eq!(label(&s, "d0", "c"), None);
            assert_eq!((s.read(|d| d.batch), files(&dir)), (5, 1));
        }
        Store::open(&dir).unwrap().flush();
        assert_eq!(files(&dir), 0);
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn a_change_that_cannot_be_written_changes_nothing() {
        let dir = tmp("refused");
        let s = store(&dir, 3);
        std::fs::remove_dir(dir.join(DIR)).unwrap();
        assert!(s.update(|tx| tx.patch(set("a", "1", all(3)))).is_err());
        assert_eq!(label(&s, "d0", "a"), None);
        assert_eq!(s.backlog().0, 0);
        std::fs::create_dir(dir.join(DIR)).unwrap();
        s.update(|tx| tx.patch(set("a", "2", all(3)))).unwrap();
        // The records cannot be written: the batch stays until they are.
        std::fs::rename(dir.join("devices"), dir.join("aside")).unwrap();
        s.flush();
        s.retry_writes();
        s.flush();
        assert_eq!(files(&dir), 1);
        std::fs::rename(dir.join("aside"), dir.join("devices")).unwrap();
        s.retry_writes();
        s.flush();
        assert_eq!(files(&dir), 0);
        let again = Store::open(&dir).unwrap();
        assert_eq!(label(&again, "d2", "a").as_deref(), Some("2"));
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn a_batch_is_kept_until_its_last_record_is_written() {
        let k = |i: usize| (Device::KIND, format!("d{i}"));
        let mut o = Owed::default();
        o.add(1, &[k(0), k(1)]);
        o.add(2, &[k(1), k(2)]);
        o.add(3, &[]);
        assert!(o.done().is_empty());
        // Written as it was before the second batch.
        o.written(&k(1), 1);
        o.written(&k(0), 1);
        assert_eq!(o.done(), [1]);
        o.forget(&[1]);
        o.written(&k(2), 2);
        assert!(o.has(&k(1)) && !o.has(&k(2)));
        o.written(&k(1), u64::MAX);
        assert_eq!(o.done(), [2, 3]);
        o.forget(&[2, 3]);
        assert!(o.none());
    }
}
