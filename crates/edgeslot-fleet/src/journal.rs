//! What a change writes (faz-39/02, 40/02). A file a record, fsynced under
//! the store's lock, kept every heartbeat waiting for the disk. Instead a
//! change is a line for each record, removal or patch of many devices in it,
//! at the end of a file `batches/<n>.json` (n: its first change), fsynced
//! after the lock and before anyone is told; changes made at the same time
//! share the file and the fsync. Memory has the change at once, and the
//! records are written after that ([`crate::store::Store::write_later`]).
//! When all of a file's records are on disk it is removed, never a newer one
//! before an older. A server that starts with some left makes their changes
//! again, in order: a device's or an action's record says up to which one it
//! has them, of the other kinds the last whole record wins.

use std::collections::{BTreeMap, HashMap, HashSet};
use std::io::Write;
use std::path::{Path, PathBuf};

use serde::{Deserialize, Serialize};

use crate::actions::Action;
use crate::rollouts::Rollout;
use crate::store::{self, Data, Device, Record};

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

/// One line of a file.
#[derive(Debug, Default, Serialize, Deserialize)]
#[serde(default)]
pub struct Batch {
    pub seq: u64,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub groups: Vec<Group>,
    /// New records.
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub actions: Vec<Action>,
    /// A record as a whole (kind, id, record); null: removed.
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub records: Vec<(String, String, serde_json::Value)>,
    /// A running rollout: all of it but the targets, of which only those
    /// that changed.
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub rollouts: Vec<Rollout>,
}

/// A line with one record, or none when it is removed.
pub fn record_line<T: Record>(seq: u64, id: &str, r: Option<&T>) -> Result<Vec<u8>, String> {
    #[derive(Serialize)]
    struct Line<'a, T> {
        seq: u64,
        records: [(&'a str, &'a str, Option<&'a T>); 1],
    }
    serde_json::to_vec(&Line {
        seq,
        records: [(T::KIND, id, r)],
    })
    .map_err(|e| e.to_string())
}

/// A record's kind and id.
pub type Key = (&'static str, String);

impl Batch {
    /// Makes the change in memory; answers the records to write.
    pub fn apply(self, data: &mut Data) -> Vec<Key> {
        self.make(data, None)
    }

    /// After a restart: some of it may be on disk. `mine`: the records
    /// lines before this one of the same file changed.
    pub fn again(self, data: &mut Data, mine: &mut HashSet<Key>) -> Vec<Key> {
        self.make(data, Some(mine))
    }

    fn make(self, data: &mut Data, mut again: Option<&mut HashSet<Key>>) -> Vec<Key> {
        let mut keys = Vec::new();
        for g in &self.groups {
            for id in &g.devices {
                let Some(d) = data.devices.get_mut(id) else {
                    continue;
                };
                let key = (Device::KIND, id.clone());
                if let Some(mine) = again.as_deref_mut() {
                    if d.batch < self.seq {
                        mine.insert(key.clone());
                    } else if !mine.contains(&key) {
                        continue; // its record has it
                    }
                }
                keys.push(key);
                g.patch.apply(d);
                d.batch = self.seq;
            }
        }
        for a in self.actions {
            let missing = !data.actions.contains_key(&a.id) && data.devices.contains_key(&a.device);
            if again.is_none() || missing {
                keys.push((Action::KIND, a.id.clone()));
                data.actions.insert(a.id.clone(), a);
            }
        }
        for (kind, id, v) in self.records {
            let Some(kind) = store::KINDS.into_iter().find(|k| *k == kind) else {
                continue;
            };
            let key = (kind, id);
            let mine = again.as_deref_mut();
            if store::replay(data, &key, v, self.seq, mine) {
                keys.push(key);
            }
        }
        for mut r in self.rollouts {
            if let Some(was) = data.rollouts.get_mut(&r.id) {
                let mut targets = std::mem::take(&mut was.targets);
                targets.append(&mut r.targets);
                r.targets = targets;
                keys.push((Rollout::KIND, r.id.clone()));
                *was = r;
            }
        }
        keys
    }
}

pub fn path(dir: &Path, seq: u64) -> PathBuf {
    dir.join(DIR).join(format!("{seq}.json"))
}

/// The file changes are being added to; a line is durable after [`sync`].
#[derive(Debug)]
pub struct Open {
    /// Its first change: its name.
    pub first: u64,
    file: std::fs::File,
    len: u64,
    /// It may end in half a line: nothing more is added.
    pub broken: bool,
}

impl Open {
    pub fn new(dir: &Path, first: u64, line: &[u8]) -> Result<Open, String> {
        let p = path(dir, first);
        let err = |e: std::io::Error| format!("{}: {e}", p.display());
        let file = std::fs::File::create(&p).map_err(err)?;
        let mut o = Open {
            first,
            file,
            len: 0,
            broken: false,
        };
        o.add(line).map_err(|e| {
            let _ = std::fs::remove_file(&p);
            err(e)
        })?;
        Ok(o)
    }

    /// Whole, or not there.
    pub fn add(&mut self, line: &[u8]) -> std::io::Result<()> {
        use std::io::{Error, Seek, SeekFrom};
        if self.broken {
            return Err(Error::other("half a line in the file"));
        }
        let r = self.file.write_all(&[line, b"\n"].concat());
        if r.is_ok() {
            self.len += line.len() as u64 + 1;
        } else {
            let back = self.file.set_len(self.len);
            let back = back.and_then(|()| self.file.seek(SeekFrom::Start(self.len)));
            self.broken = back.is_err();
        }
        r
    }
}

/// fsyncs a batch's file, if it is still needed.
pub fn sync(dir: &Path, seq: u64) -> Result<(), String> {
    let p = path(dir, seq);
    match std::fs::File::open(&p).and_then(|f| f.sync_all()) {
        Err(e) if e.kind() != std::io::ErrorKind::NotFound => Err(format!("{}: {e}", p.display())),
        _ => Ok(()),
    }
}

/// The changes left in the folder, oldest first, line by line. A line that
/// a crash cut short was confirmed to nobody, nor was what follows it: it
/// changes nothing, and the file goes with the others. Files are not
/// touched here: a command may read the folder of a running server.
pub fn left(dir: &Path) -> Result<Vec<(u64, Vec<Batch>)>, String> {
    let d = dir.join(DIR);
    let err = |p: &Path, e: std::io::Error| format!("{}: {e}", p.display());
    std::fs::create_dir_all(&d).map_err(|e| err(&d, e))?;
    let mut all = Vec::new();
    for e in std::fs::read_dir(&d).map_err(|e| err(&d, e))? {
        let p = e.map_err(|e| err(&d, e))?.path();
        let name = p.file_name().and_then(|n| n.to_str());
        let Some(seq): Option<u64> = name
            .and_then(|n| n.strip_suffix(".json"))
            .and_then(|n| n.parse().ok())
        else {
            continue;
        };
        let bytes = match std::fs::read(&p) {
            Ok(b) => b,
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => continue,
            Err(e) => return Err(err(&p, e)),
        };
        let mut last = 0;
        let lines = bytes
            .split(|b| *b == b'\n')
            .map_while(|l| serde_json::from_slice::<Batch>(l).ok())
            .take_while(|b| b.seq >= seq.max(std::mem::replace(&mut last, b.seq)))
            .collect();
        all.push((seq, lines));
    }
    all.sort_by_key(|b| b.0);
    Ok(all)
}

/// Which batches' files are still needed.
#[derive(Default)]
pub struct Owed {
    /// The first change of each and its last.
    files: BTreeMap<u64, u64>,
    /// A record not on disk as memory has it: its oldest and its newest
    /// batch the disk lacks.
    records: HashMap<Key, (u64, u64)>,
}

impl Owed {
    /// Change `seq`, in the file that begins with `first`.
    pub fn add(&mut self, first: u64, seq: u64, keys: &[Key]) {
        self.files.insert(first, seq);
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
            .filter(|(_, last)| first.map_or(true, |f| **last < f))
            .map(|(s, _)| *s)
            .collect()
    }

    pub fn forget(&mut self, seqs: &[u64]) {
        self.files.retain(|s, _| !seqs.contains(s));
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
        // Later changes to single records.
        s.update(|tx| {
            let mut d = tx.data.devices["d1"].clone();
            d.labels.insert("a".into(), "newer".into());
            d.pins.clear();
            tx.put(d).unwrap();
            tx.put(action("x1", "d1", "done")).unwrap();
            tx.remove::<Device>("d2").unwrap();
        });
        assert_eq!(files(&dir), 1);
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
                assert_eq!(d.actions.keys().collect::<Vec<_>>(), ["x1", "x2"]);
                assert_eq!(d.actions["x1"].state, "done");
                assert_eq!(d.batch, 4);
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
        assert_eq!(s.read(|d| d.batch), 5);
        s.flush();
        let s = Store::open(&dir).unwrap();
        assert_eq!(s.read(|d| d.batch), 5);
        assert_eq!(files(&dir), 0);
        // Half a file: nobody was told, nothing of it is made.
        s.writes_later();
        s.update(|tx| tx.patch(set("c", "3", all(2)))).unwrap();
        let p = path(&dir, 6);
        let whole = std::fs::read(&p).unwrap();
        for cut in [0, whole.len() / 2] {
            std::fs::write(&p, &whole[..cut]).unwrap();
            let s = Store::open(&dir).unwrap();
            assert_eq!(label(&s, "d0", "c"), None);
            assert_eq!((s.read(|d| d.batch), files(&dir)), (6, 1));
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
        o.add(1, 1, &[k(0), k(1)]);
        o.add(2, 2, &[k(1), k(2)]);
        o.add(3, 3, &[]);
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
