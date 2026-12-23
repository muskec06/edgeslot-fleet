//! Persistent state: one JSON file per record under `<data>/<kind>/<id>.json`
//! (D-138), loaded into memory at start, written atomically (temporary file,
//! fsync, rename, the folder's fsync) on every change, plus an append-only event log
//! (`<data>/events.jsonl`) of which the newest entries stay in memory.
//!
//! Every change goes through [`Store::update`] under one lock, so the files
//! and the memory always agree and writes never interleave.

use std::collections::{BTreeMap, VecDeque};
use std::fs::{self, File, OpenOptions};
use std::io::{BufRead, BufReader, Read, Write};
use std::path::{Path, PathBuf};
use std::sync::{Mutex, MutexGuard};

use crate::actions::Action;
use crate::journal::{Batch, Group, Key, Owed};
use serde::de::DeserializeOwned;
use serde::{Deserialize, Serialize};

/// Events kept in memory (the file keeps all of them).
pub const EVENTS_IN_MEMORY: usize = 5000;
/// The event log file; when it grows past [`EVENTS_MAX_BYTES`] it becomes
/// `events.1.jsonl` (older ones move up, the oldest past
/// [`EVENTS_KEEP`] is removed).
pub const EVENTS_FILE: &str = "events.jsonl";
pub const EVENTS_MAX_BYTES: u64 = 8 * 1024 * 1024;
pub const EVENTS_KEEP: usize = 4;

pub fn now() -> u64 {
    std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_secs())
        .unwrap_or(0)
}

/// `n` random bytes from the kernel.
pub fn random(n: usize) -> Vec<u8> {
    let mut b = vec![0; n];
    let mut f = File::open("/dev/urandom").expect("/dev/urandom");
    std::io::Read::read_exact(&mut f, &mut b).expect("/dev/urandom");
    b
}

pub fn hex(b: &[u8]) -> String {
    b.iter().map(|x| format!("{x:02x}")).collect()
}

/// A record id: lower-case letters, digits, `-` and `_`, 1–64 characters
/// (it becomes a file name).
pub fn valid_id(id: &str) -> bool {
    !id.is_empty()
        && id.len() <= 64
        && id
            .bytes()
            .all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || c == b'-' || c == b'_')
}

/// An operator API token; only its SHA-256 is stored.
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct Token {
    pub id: String,
    pub name: String,
    pub sha256: String,
    pub created: u64,
    #[serde(default)]
    pub last_used: u64,
    /// Tokens made before roles existed are admin tokens.
    #[serde(default)]
    pub role: crate::users::Role,
    /// Devices it reaches (faz-29/03); empty: the whole fleet.
    #[serde(default, skip_serializing_if = "BTreeMap::is_empty")]
    pub scope: crate::scope::Scope,
    /// When it stops working (faz-30/03); 0: never.
    #[serde(default, skip_serializing_if = "is_zero")]
    pub expires: u64,
    /// When its secret was last replaced; 0: never.
    #[serde(default, skip_serializing_if = "is_zero")]
    pub rotated: u64,
    /// The secret a rotation replaced, in its grace.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub previous: Option<crate::tokens::Previous>,
    /// Its expiry has been logged.
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub expired_noted: bool,
}

fn is_zero(v: &u64) -> bool {
    *v == 0
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct Event {
    pub time: u64,
    /// e.g. `server.start`, `token.create`, `device.enroll`, `device.offline`.
    pub kind: String,
    #[serde(default, skip_serializing_if = "String::is_empty")]
    pub device: String,
    #[serde(default, skip_serializing_if = "String::is_empty")]
    pub actor: String,
    pub message: String,
    /// The SHA-256 (hex) of the line before it in the log, as written
    /// (faz-26/04): a changed or removed line breaks the chain. Empty in
    /// lines from before the chain.
    #[serde(default, skip_serializing_if = "String::is_empty")]
    pub prev: String,
    /// The devices of a change to many at once (`device.bulk`,
    /// faz-31/04): one line for all of them, in the chain like the rest.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub devices: Vec<String>,
    /// What an import changed on each device (faz-32/03): by device id,
    /// each changed label key and its value before and after (null: not
    /// set). In the chain like the rest.
    #[serde(default, skip_serializing_if = "BTreeMap::is_empty")]
    pub changes: Changes,
}

/// By device id, label key: [before, after].
pub type Changes = BTreeMap<String, BTreeMap<String, [Option<String>; 2]>>;

impl Event {
    /// Whether the event is about this device: its own, or one of a
    /// bulk change's.
    pub fn about(&self, id: &str) -> bool {
        self.device == id || self.devices.iter().any(|d| d == id)
    }
}

/// Lets devices join: made by an operator, only its SHA-256 is stored.
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct EnrollToken {
    pub id: String,
    pub name: String,
    pub sha256: String,
    /// Labels every device enrolled with it starts with.
    #[serde(default)]
    pub labels: BTreeMap<String, String>,
    pub created: u64,
    #[serde(default)]
    pub created_by: String,
    /// Unix time; 0: never.
    #[serde(default)]
    pub expires: u64,
    /// Enrollments left; `None`: unlimited.
    #[serde(default)]
    pub uses_left: Option<u32>,
    #[serde(default)]
    pub used: u32,
}

/// One enrolled board. `status` is its last heartbeat body.
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct Device {
    pub id: String,
    pub name: String,
    /// Ed25519 public key, hex.
    pub public_key: String,
    #[serde(default)]
    pub arch: String,
    #[serde(default)]
    pub version: String,
    #[serde(default)]
    pub labels: BTreeMap<String, String>,
    pub enrolled: u64,
    #[serde(default)]
    pub enroll_token: String,
    #[serde(default)]
    pub revoked: bool,
    #[serde(default)]
    pub last_seen: u64,
    /// Seconds between heartbeats, as the device reports it.
    #[serde(default)]
    pub every: u64,
    /// Desired state: the repository channel ...
    #[serde(default = "stable")]
    pub channel: String,
    /// ... and plugin versions pinned by an operator.
    #[serde(default)]
    pub pins: BTreeMap<String, String>,
    #[serde(default)]
    pub status: serde_json::Value,
    /// Per templated config set, what the device was last given
    /// (faz-31/02).
    #[serde(default, skip_serializing_if = "BTreeMap::is_empty")]
    pub fills: BTreeMap<String, crate::fill::Fill>,
    /// The last change to many devices this record has (faz-39/02).
    #[serde(default, skip_serializing_if = "is_zero")]
    pub batch: u64,
}

fn stable() -> String {
    "stable".into()
}

/// What only memory keeps about a device between disk writes.
#[derive(Debug, Clone, Default)]
pub struct Live {
    pub last_seen: u64,
    pub online: bool,
    pub written: u64,
}

#[derive(Debug, Default)]
pub struct Data {
    /// The SHA-256 of the last event line written (the next one's `prev`).
    pub last_event: String,
    /// Devices pinned by a rollout whose next heartbeat has not come yet:
    /// they do not know the pin (memory only).
    pub pin_unsent: std::collections::BTreeSet<String>,
    /// The number of the last [`crate::journal::Batch`].
    pub batch: u64,
    /// Lines in the kept event files (faz-27/04: the count an anchor signs).
    pub event_lines: u64,
    pub tokens: BTreeMap<String, Token>,
    pub users: BTreeMap<String, crate::users::User>,
    pub enroll: BTreeMap<String, EnrollToken>,
    pub devices: BTreeMap<String, Device>,
    pub rollouts: BTreeMap<String, crate::rollouts::Rollout>,
    pub configs: BTreeMap<String, crate::configs::ConfigSet>,
    pub alert_rules: BTreeMap<String, crate::alerts::AlertRule>,
    pub alerts: BTreeMap<String, crate::alerts::Alert>,
    pub actions: BTreeMap<String, crate::actions::Action>,
    pub bulks: BTreeMap<String, crate::actions::Bulk>,
    pub windows: BTreeMap<String, crate::windows::Window>,
    pub live: BTreeMap<String, Live>,
    /// Device request signatures seen recently (replay guard) → time.
    pub seen: BTreeMap<String, u64>,
    /// When `seen` was last pruned (once a second, not per request).
    pub seen_pruned: u64,
    pub events: VecDeque<Event>,
    /// Event lines that could not be written yet (a full disk), oldest
    /// first; `event_lines` and `last_event` count them already.
    pub unwritten: VecDeque<String>,
    /// Events dropped because too many lines wait.
    pub missed: u64,
    log_failing: bool,
    /// Records of [`Tx::keep`] that are in memory only.
    unsaved: BTreeMap<(&'static str, String), Vec<u8>>,
    /// Size at which the event log rotates; 0: [`EVENTS_MAX_BYTES`].
    pub events_max: u64,
    /// Fleet counts sampled by the server's tick, newest last (memory only).
    pub history: VecDeque<Sample>,
    /// Daily availability per site (faz-32/02).
    pub daily: crate::daily::Daily,
    /// Frozen monthly site reports by `sites-YYYY-MM` (faz-33/02).
    pub reports: BTreeMap<String, crate::monthly::Frozen>,
    /// Each device's last days (faz-33/03).
    pub dev_days: crate::devdays::DevMap,
}

impl Data {
    /// When a device's last heartbeat arrived (its record survives a
    /// restart of the server, `live` does not).
    pub fn heard(&self, id: &str) -> u64 {
        let rec = self.devices.get(id).map_or(0, |d| d.last_seen);
        self.live.get(id).map_or(rec, |l| l.last_seen.max(rec))
    }
}

/// One point of the dashboard's history.
#[derive(Debug, Clone, Serialize, PartialEq)]
pub struct Sample {
    pub time: u64,
    pub devices: u64,
    pub online: u64,
    pub problems: u64,
    /// The same counts per value of the label `serve --history-by` names
    /// (faz-30/01), by value; empty without it.
    #[serde(skip)]
    pub groups: Vec<GroupCount>,
}

/// One label value's counts in a [`Sample`]. The value is shared with the
/// sample before it (about 28 bytes a group).
#[derive(Debug, Clone, PartialEq)]
pub struct GroupCount {
    pub value: std::sync::Arc<str>,
    pub devices: u32,
    pub online: u32,
    pub problems: u32,
}

/// One kind of record and its folder.
pub trait Record: Serialize + DeserializeOwned {
    const KIND: &'static str;
    fn id(&self) -> &str;
    fn table(d: &mut Data) -> &mut BTreeMap<String, Self>;
    /// Up to which batch the record is current.
    fn batch(&self) -> u64 {
        u64::MAX
    }
}

impl Record for Token {
    const KIND: &'static str = "tokens";
    fn id(&self) -> &str {
        &self.id
    }
    fn table(d: &mut Data) -> &mut BTreeMap<String, Self> {
        &mut d.tokens
    }
}

impl Record for EnrollToken {
    const KIND: &'static str = "enroll";
    fn id(&self) -> &str {
        &self.id
    }
    fn table(d: &mut Data) -> &mut BTreeMap<String, Self> {
        &mut d.enroll
    }
}

impl Record for Device {
    const KIND: &'static str = "devices";
    fn id(&self) -> &str {
        &self.id
    }
    fn table(d: &mut Data) -> &mut BTreeMap<String, Self> {
        &mut d.devices
    }
    fn batch(&self) -> u64 {
        self.batch
    }
}

impl Record for crate::rollouts::Rollout {
    const KIND: &'static str = "rollouts";
    fn id(&self) -> &str {
        &self.id
    }
    fn table(d: &mut Data) -> &mut BTreeMap<String, Self> {
        &mut d.rollouts
    }
}

impl Record for crate::windows::Window {
    const KIND: &'static str = "windows";
    fn id(&self) -> &str {
        &self.id
    }
    fn table(d: &mut Data) -> &mut BTreeMap<String, Self> {
        &mut d.windows
    }
}

impl Record for crate::configs::ConfigSet {
    const KIND: &'static str = "configs";
    fn id(&self) -> &str {
        &self.id
    }
    fn table(d: &mut Data) -> &mut BTreeMap<String, Self> {
        &mut d.configs
    }
}

/// The rotated event logs, oldest first, then the current one.
pub fn event_files(dir: &Path) -> Vec<PathBuf> {
    let mut v: Vec<PathBuf> = (1..=EVENTS_KEEP)
        .rev()
        .map(|k| dir.join(format!("events.{k}.jsonl")))
        .collect();
    v.push(dir.join(EVENTS_FILE));
    v.into_iter().filter(|p| p.exists()).collect()
}

/// Rotates the event files; answers how many lines left with the oldest.
fn rotate(dir: &Path) -> std::io::Result<u64> {
    let old = dir.join(format!("events.{EVENTS_KEEP}.jsonl"));
    let gone = lines_in(&old);
    match fs::remove_file(&old) {
        Err(e) if e.kind() != std::io::ErrorKind::NotFound => return Err(e),
        _ => {}
    }
    for k in (1..EVENTS_KEEP).rev() {
        let from = dir.join(format!("events.{k}.jsonl"));
        if from.exists() {
            fs::rename(&from, dir.join(format!("events.{}.jsonl", k + 1)))?;
        }
    }
    File::open(dir.join(EVENTS_FILE))?.sync_all()?;
    fs::rename(dir.join(EVENTS_FILE), dir.join("events.1.jsonl"))?;
    File::open(dir)?.sync_all()?;
    Ok(gone)
}

/// Non-empty lines in a file (0 when it is missing). Read in small parts:
/// a rotation counts an 8 MB log on whichever thread wrote the last event,
/// and the allocator keeps that much for each of them (faz-39/03).
fn lines_in(p: &Path) -> u64 {
    let Ok(f) = File::open(p) else { return 0 };
    let mut r = BufReader::with_capacity(1 << 16, f);
    let (mut n, mut line) = (0, Vec::new());
    while r.read_until(b'\n', &mut line).unwrap_or(0) > 0 {
        n += u64::from(line != b"\n");
        line.clear();
    }
    n
}

pub struct Store {
    dir: PathBuf,
    data: Mutex<Data>,
    /// Called with (kind, id) for each record written, after the change
    /// (the lock released): the server wakes waiting devices with it.
    on_put: std::sync::OnceLock<Box<PutHook>>,
    /// When each kind was last reloaded from disk (see [`Store::reload`]).
    reloaded: Mutex<std::collections::HashMap<&'static str, std::time::Instant>>,
    backlog: Backlog,
    settle: Settle,
}

/// A kind is read from disk again at most this often: a miss on an unknown
/// token is cheap for anyone to send.
pub const RELOAD_EVERY: std::time::Duration = std::time::Duration::from_secs(1);

pub type PutHook = dyn Fn(&str, &str) + Send + Sync;

/// A change in progress: records written through it are on disk when the
/// call returns.
pub struct Tx<'a> {
    dir: &'a Path,
    pub data: MutexGuard<'a, Data>,
    touched: Vec<(&'static str, String)>,
    backlog: &'a Backlog,
    /// Folders with a record written or removed.
    dirs: std::collections::BTreeSet<&'static str>,
    /// Events written; one by a person or beside a record is durable
    /// before the answer, others (a device went offline) soon enough.
    events: bool,
    durable_event: bool,
    /// Batches still to be fsynced, and their records.
    batches: Vec<u64>,
    queue: Vec<Key>,
}

fn record_bytes<T: Record>(r: &T) -> Result<Vec<u8>, String> {
    let mut bytes = serde_json::to_vec_pretty(r).map_err(|e| e.to_string())?;
    bytes.push(b'\n');
    Ok(bytes)
}

/// Writes a file whole and durably: also the name survives a power cut.
pub(crate) fn write_atomic(path: &Path, bytes: &[u8]) -> Result<(), String> {
    write_whole(path, bytes)?;
    path.parent().map_or(Ok(()), sync_dir)
}

/// fsyncs a folder: files made, renamed or removed in it stay so.
pub fn sync_dir(dir: &Path) -> Result<(), String> {
    let dir = if dir.as_os_str().is_empty() {
        Path::new(".")
    } else {
        dir
    };
    File::open(dir)
        .and_then(|f| f.sync_all())
        .map_err(|e| format!("{}: {e}", dir.display()))
}

/// What is written but may not survive a power cut yet (faz-39/00): a
/// record's rename or removal needs its folder fsynced, an event its file.
/// Changes are made under the store's lock, then made durable after it and
/// before anyone is told; those waiting at the same time share one round.
#[derive(Default)]
struct Settle {
    want: Mutex<Unsettled>,
    /// The last ticket whose changes are durable.
    done: Mutex<u64>,
}

#[derive(Default)]
struct Unsettled {
    ticket: u64,
    /// Folders below the data folder; "" is that folder itself.
    dirs: std::collections::BTreeSet<&'static str>,
    events: bool,
    /// Batches whose file is written but not fsynced.
    batches: Vec<u64>,
}

impl Settle {
    fn want(&self) -> MutexGuard<'_, Unsettled> {
        self.want.lock().unwrap_or_else(|p| p.into_inner())
    }

    /// Notes what a change left to do, under the store's lock.
    fn note(&self, dirs: &std::collections::BTreeSet<&'static str>, events: bool) -> u64 {
        let mut w = self.want();
        w.ticket += 1;
        w.dirs.extend(dirs);
        w.events |= events;
        w.ticket
    }

    /// Returns when the changes up to `ticket` are durable. A failure is
    /// tried again with the next change.
    fn settle(&self, dir: &Path, ticket: u64) -> Result<(), String> {
        let mut done = self.done.lock().unwrap_or_else(|p| p.into_inner());
        if *done >= ticket {
            return Ok(());
        }
        let now = {
            let mut w = self.want();
            Unsettled {
                ticket: w.ticket,
                dirs: std::mem::take(&mut w.dirs),
                events: std::mem::take(&mut w.events),
                batches: std::mem::take(&mut w.batches),
            }
        };
        let r = (|| {
            for s in &now.batches {
                crate::journal::sync(dir, *s)?;
            }
            if now.events {
                sync_events(dir)?;
            }
            for d in &now.dirs {
                sync_dir(&dir.join(d))?;
            }
            Ok(())
        })();
        match &r {
            Ok(()) => *done = now.ticket,
            Err(_) => {
                let mut w = self.want();
                w.dirs.extend(now.dirs);
                w.events |= now.events;
                w.batches.extend(now.batches);
            }
        }
        r
    }
}

fn sync_events(dir: &Path) -> Result<(), String> {
    let p = dir.join(EVENTS_FILE);
    match File::open(&p).and_then(|f| f.sync_all()) {
        // Rotated away just now: that synced it.
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => Ok(()),
        r => r.map_err(|e| format!("{}: {e}", p.display())),
    }
}

/// Replaces a file whole; durable once its folder is fsynced.
fn write_whole(path: &Path, bytes: &[u8]) -> Result<(), String> {
    let tmp = path.with_extension("tmp");
    let r = (|| {
        let mut f = File::create(&tmp)?;
        f.write_all(bytes)?;
        f.sync_all()?;
        fs::rename(&tmp, path)
    })();
    if r.is_err() {
        // On a full disk it would hold the last blocks.
        let _ = fs::remove_file(&tmp);
    }
    r.map_err(|e| format!("{}: {e}", path.display()))
}

/// Event lines kept in memory while the disk is full.
const UNWRITTEN_MAX: usize = 10_000;

/// Appends the lines that wait, all or none: half a line would break the
/// chain for good. While they cannot be written they wait in memory, in
/// order, and the chain already counts them.
fn write_events(dir: &Path, d: &mut Data) {
    if d.unwritten.is_empty() {
        return;
    }
    let p = dir.join(EVENTS_FILE);
    let text: String = d.unwritten.iter().map(String::as_str).collect();
    let r = OpenOptions::new()
        .create(true)
        .append(true)
        .open(&p)
        .and_then(|mut f| {
            let len = f.metadata()?.len();
            if let Err(e) = f.write_all(text.as_bytes()) {
                f.set_len(len)?;
                return Err(e);
            }
            Ok(len + text.len() as u64)
        });
    let len = match r {
        Ok(len) => len,
        Err(e) => {
            if !d.log_failing {
                eprintln!(
                    "edgeslot-fleet: {}: {e}; events wait in memory",
                    p.display()
                );
            }
            d.log_failing = true;
            return;
        }
    };
    d.unwritten.clear();
    if std::mem::take(&mut d.log_failing) {
        eprintln!("edgeslot-fleet: {}: written again", p.display());
    }
    let max = match d.events_max {
        0 => EVENTS_MAX_BYTES,
        m => m,
    };
    if len > max {
        match rotate(dir) {
            Ok(gone) => d.event_lines = d.event_lines.saturating_sub(gone),
            Err(e) => eprintln!("edgeslot-fleet: {}: {e}", p.display()),
        }
    }
}

thread_local! {
    /// Why a change this thread made is not safely on disk, if it is not.
    static UNSETTLED: std::cell::RefCell<Option<String>> = const { std::cell::RefCell::new(None) };
}

/// Takes what [`Store::update`] could not make durable on this thread since
/// the last call: the change is made, but must not be confirmed.
pub fn take_unsettled() -> Option<String> {
    UNSETTLED.with(|u| u.borrow_mut().take())
}

/// Reads one record as it is on disk, without opening the store: for an
/// admin command beside a running server.
pub fn peek<T: Record>(dir: &Path, id: &str) -> Result<Option<T>, String> {
    let p = dir.join(T::KIND).join(format!("{id}.json"));
    match fs::read(&p) {
        Ok(b) => serde_json::from_slice(&b)
            .map(Some)
            .map_err(|e| format!("{}: {e}", p.display())),
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => Ok(None),
        Err(e) => Err(format!("{}: {e}", p.display())),
    }
}

fn load<T: Record>(dir: &Path, d: &mut Data) -> Result<(), String> {
    let kd = dir.join(T::KIND);
    fs::create_dir_all(&kd).map_err(|e| format!("{}: {e}", kd.display()))?;
    for e in fs::read_dir(&kd).map_err(|e| format!("{}: {e}", kd.display()))? {
        let p = e.map_err(|e| e.to_string())?.path();
        if p.extension().is_some_and(|x| x == "tmp") {
            // A write cut short: the record before it is still in place.
            let _ = fs::remove_file(&p);
            continue;
        }
        if p.extension().map_or(true, |x| x != "json") {
            continue;
        }
        let text = fs::read(&p).map_err(|e| format!("{}: {e}", p.display()))?;
        let r: T = serde_json::from_slice(&text).map_err(|e| format!("{}: {e}", p.display()))?;
        T::table(d).insert(r.id().to_string(), r);
    }
    Ok(())
}

/// Records to write after the lock is let go (faz-38/03): devices, and new
/// ones of a batch (faz-39/02).
#[derive(Default)]
struct Later {
    /// A thread writes them ([`Store::write_later`]); without one they are
    /// written at once, under the lock.
    on: bool,
    queue: VecDeque<Key>,
    /// The ones in `queue` still to be written: a record written meanwhile
    /// for another reason, or removed, leaves it.
    waiting: std::collections::HashSet<Key>,
    /// The one being written now.
    busy: Option<Key>,
    /// The last write failed; said once.
    failing: bool,
    owed: Owed,
}

impl Later {
    fn wait_for(&mut self, keys: Vec<Key>) {
        for k in keys {
            if self.waiting.insert(k.clone()) {
                self.queue.push_back(k);
            }
        }
    }
}

/// The queue of [`Tx::put_later`]. Its lock is taken after the store's,
/// never the other way round.
#[derive(Default)]
struct Backlog {
    later: Mutex<Later>,
    /// Told when something is queued and when a write has ended.
    news: std::sync::Condvar,
    errors: std::sync::atomic::AtomicU64,
}

impl Backlog {
    fn lock(&self) -> MutexGuard<'_, Later> {
        self.later.lock().unwrap_or_else(|p| p.into_inner())
    }

    fn wait<'a>(&self, g: MutexGuard<'a, Later>) -> MutexGuard<'a, Later> {
        self.news.wait(g).unwrap_or_else(|p| p.into_inner())
    }

    /// Before a record's file is written or removed under the store's
    /// lock: its queued write is dropped (this one is newer) and one under
    /// way is waited for, so an older record never lands on a newer one.
    /// The writer needs no store lock to finish.
    fn claim(&self, key: &Key) {
        let mut g = self.lock();
        g.waiting.remove(key);
        while g.busy.as_ref() == Some(key) {
            g = self.wait(g);
        }
    }
}

impl Store {
    /// Writes the queued records ([`Tx::put_later`], [`Tx::batch`]), one after
    /// another and without the store's lock; never returns. The server runs
    /// it on a thread of its own.
    pub fn write_later(&self) {
        self.backlog.lock().on = true;
        loop {
            if !self.write_next() {
                self.drop_batches();
                let g = self.backlog.lock();
                if g.waiting.is_empty() {
                    drop(self.backlog.wait(g));
                }
            }
        }
    }

    /// Tests: records go to the queue, and `flush` is the thread.
    #[cfg(test)]
    pub fn writes_later(&self) {
        self.backlog.lock().on = true;
    }

    /// Writes one queued record; false: none is queued.
    fn write_next(&self) -> bool {
        let Some((key, batch, bytes)) = self.take_next() else {
            return false;
        };
        let path = self.dir.join(key.0).join(format!("{}.json", key.1));
        let r = bytes.and_then(|b| write_whole(&path, &b));
        let mut g = self.backlog.lock();
        g.busy = None;
        match &r {
            Ok(()) => {
                g.owed.written(&key, batch);
                g.failing = false;
            }
            // Memory has it; the device's next write tries again. What a
            // batch owes, retry_writes() does: not one after another now.
            Err(e) => {
                let Later {
                    waiting,
                    owed,
                    failing,
                    ..
                } = &mut *g;
                waiting.retain(|k| !owed.has(k));
                if !std::mem::replace(failing, true) {
                    eprintln!("edgeslot-fleet: {e}");
                }
            }
        }
        drop(g);
        self.backlog.news.notify_all();
        if r.is_err() {
            self.backlog
                .errors
                .fetch_add(1, std::sync::atomic::Ordering::Relaxed);
        }
        true
    }

    /// Removes the files of the batches whose records are all on disk.
    fn drop_batches(&self) {
        let done = self.backlog.lock().owed.done();
        if done.is_empty() {
            return;
        }
        let r = [Device::KIND, Action::KIND]
            .iter()
            .try_for_each(|k| sync_dir(&self.dir.join(k)))
            .and_then(|()| {
                for s in &done {
                    let p = crate::journal::path(&self.dir, *s);
                    match fs::remove_file(&p) {
                        Err(e) if e.kind() != std::io::ErrorKind::NotFound => {
                            return Err(format!("{}: {e}", p.display()))
                        }
                        _ => {}
                    }
                }
                sync_dir(&self.dir.join(crate::journal::DIR))
            });
        match r {
            Ok(()) => self.backlog.lock().owed.forget(&done),
            Err(e) => eprintln!("edgeslot-fleet: {e}"),
        }
    }

    /// The next queued record as it is now and up to which batch, marked as
    /// being written while the store's lock is held: a change made after
    /// this waits for it.
    fn take_next(&self) -> Option<(Key, u64, Result<Vec<u8>, String>)> {
        let data = self.data.lock().unwrap_or_else(|p| p.into_inner());
        let mut g = self.backlog.lock();
        while g.busy.is_some() {
            // Another writer (a flush beside the thread): one at a time.
            g = self.backlog.wait(g);
        }
        loop {
            let key = g.queue.pop_front()?;
            if !g.waiting.remove(&key) {
                continue;
            }
            let (batch, bytes) = if key.0 == Action::KIND {
                match data.actions.get(&key.1) {
                    Some(a) => (a.batch(), record_bytes(a)),
                    None => continue,
                }
            } else {
                match data.devices.get(&key.1) {
                    Some(d) => (d.batch(), record_bytes(d)),
                    None => continue,
                }
            };
            g.busy = Some(key.clone());
            return Some((key, batch, bytes));
        }
    }

    /// Writes what is queued now (before the server ends).
    pub fn flush(&self) {
        while self.write_next() {}
        let mut g = self.backlog.lock();
        while g.busy.is_some() {
            g = self.backlog.wait(g);
        }
        drop(g);
        self.drop_batches();
    }

    /// Records waiting to be written, and writes that failed since
    /// the start.
    pub fn backlog(&self) -> (usize, u64) {
        let failed = &self.backlog.errors;
        (
            self.backlog.lock().waiting.len(),
            failed.load(std::sync::atomic::Ordering::Relaxed),
        )
    }

    /// Only for who holds the folder's lock: leftovers of a crash are
    /// removed, and a running server's writes look the same.
    pub fn open(dir: &Path) -> Result<Store, String> {
        fs::create_dir_all(dir).map_err(|e| format!("{}: {e}", dir.display()))?;
        let mut d = Data::default();
        load::<Token>(dir, &mut d)?;
        load::<crate::users::User>(dir, &mut d)?;
        load::<EnrollToken>(dir, &mut d)?;
        load::<Device>(dir, &mut d)?;
        load::<crate::rollouts::Rollout>(dir, &mut d)?;
        load::<crate::configs::ConfigSet>(dir, &mut d)?;
        load::<crate::alerts::AlertRule>(dir, &mut d)?;
        load::<crate::alerts::Alert>(dir, &mut d)?;
        load::<crate::actions::Action>(dir, &mut d)?;
        load::<crate::windows::Window>(dir, &mut d)?;
        load::<crate::actions::Bulk>(dir, &mut d)?;
        load::<crate::monthly::Frozen>(dir, &mut d)?;
        load_events(dir, &mut d);
        let backlog = Backlog::default();
        d.batch = d.devices.values().map(|x| x.batch).max().unwrap_or(0);
        for b in crate::journal::left(dir)? {
            let seq = b.seq;
            d.batch = d.batch.max(seq);
            let keys = b.apply(&mut d, true);
            let mut g = backlog.lock();
            g.owed.add(seq, &keys);
            g.wait_for(keys);
        }
        Ok(Store {
            dir: dir.to_path_buf(),
            data: Mutex::new(d),
            on_put: Default::default(),
            backlog,
            settle: Default::default(),
            reloaded: Default::default(),
        })
    }

    /// After a power cut the log may end in a half line or in zeros: lines
    /// that were not yet durable, so never confirmed to anyone. New lines
    /// would go behind them and the chain would never verify again. They
    /// are moved to `events.cut-<time>.jsonl`, and an event says so. Only
    /// for the server that holds the folder's lock: to anyone else the end
    /// may be a line being written.
    pub fn repair_events(&self) -> Result<Option<u64>, String> {
        let p = self.dir.join(EVENTS_FILE);
        let err = |e: std::io::Error| format!("{}: {e}", p.display());
        let mut tx = self.data.lock().unwrap_or_else(|p| p.into_inner());
        let bytes = match fs::read(&p) {
            Ok(b) => b,
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => return Ok(None),
            Err(e) => return Err(err(e)),
        };
        // Whole lines up to the first zero. A line that is wrong in any
        // other way is not a power cut's doing: verification must find it.
        let end = bytes.iter().position(|b| *b == 0).unwrap_or(bytes.len());
        let good = bytes[..end]
            .iter()
            .rposition(|b| *b == b'\n')
            .map_or(0, |i| i + 1);
        if good == bytes.len() {
            return Ok(None);
        }
        let cut = self.dir.join(format!("events.cut-{}.jsonl", now()));
        // On a full disk the server must start all the same.
        let kept = match write_atomic(&cut, &bytes[good..]) {
            Ok(()) => format!(
                "kept in {}",
                cut.file_name().unwrap_or_default().to_string_lossy()
            ),
            Err(e) if edgeslotd::install::no_space(&e) => format!(
                "not kept, the disk is full; their SHA-256: {}",
                edgeslotd::sha256::hex(&edgeslotd::sha256::digest(&bytes[good..]))
            ),
            Err(e) => return Err(e),
        };
        let f = OpenOptions::new().write(true).open(&p).map_err(err)?;
        f.set_len(good as u64).map_err(err)?;
        f.sync_all().map_err(err)?;
        tx.events.clear();
        tx.last_event.clear();
        load_events(&self.dir, &mut tx);
        drop(tx);
        let n = (bytes.len() - good) as u64;
        self.update(|t| {
            t.event(
                "log.repaired",
                "",
                "",
                format!("{n} bytes at the log's end were not whole (power cut?); {kept}"),
            )
        });
        if let Err(e) = self.sync_log() {
            eprintln!("edgeslot-fleet: event log: {e}");
        }
        Ok(Some(n))
    }

    /// Makes every event written so far durable: before its head is signed
    /// and leaves the server, or a line lost with the power would look
    /// removed.
    pub fn sync_log(&self) -> Result<(), String> {
        let waiting = self.read(|d| d.unwritten.len() as u64 + d.missed);
        if waiting > 0 {
            return Err(format!("{waiting} events wait for disk space"));
        }
        sync_events(&self.dir)
    }
}

fn load_events(dir: &Path, d: &mut Data) {
    d.event_lines = event_files(dir).iter().map(|f| lines_in(f)).sum();
    // The chain goes on from the last line written, in whichever file.
    if let Some(f) = event_files(dir).last() {
        let text = fs::read_to_string(f).unwrap_or_default();
        if let Some(l) = text.lines().rev().find(|l| !l.is_empty()) {
            d.last_event = edgeslot_tool::audit::line_hash(l);
        }
    }
    let ev = dir.join(EVENTS_FILE);
    if let Ok(f) = File::open(&ev) {
        for line in BufReader::new(f).lines().map_while(Result::ok) {
            if let Ok(e) = serde_json::from_str::<Event>(&line) {
                d.events.push_back(e);
                if d.events.len() > EVENTS_IN_MEMORY {
                    d.events.pop_front();
                }
            }
        }
    }
}

impl Store {
    /// Every event still on disk (rotated logs included), oldest first,
    /// that `keep` accepts.
    pub fn all_events(&self, keep: impl Fn(&Event) -> bool) -> Vec<Event> {
        self.events_where(&[], keep)
    }

    /// [`Store::all_events`], parsing only the lines that contain one of
    /// `needles` as written (none: every line), so a search for a few kinds
    /// skips the rest without decoding them (faz-30/05). The files are
    /// opened under the lock and their lengths taken there; they are read
    /// after it, so writers do not wait for the read (a rotation renames a
    /// file but an open handle keeps it).
    pub fn events_where(&self, needles: &[&str], keep: impl Fn(&Event) -> bool) -> Vec<Event> {
        let files: Vec<(File, u64)> = {
            let _g = self.data.lock().unwrap_or_else(|p| p.into_inner());
            self.open_events()
        };
        let mut out = Vec::new();
        for (f, len) in files {
            for line in BufReader::with_capacity(1 << 16, f.take(len))
                .lines()
                .map_while(Result::ok)
            {
                if !needles.is_empty() && !needles.iter().any(|n| line.contains(n)) {
                    continue;
                }
                if let Ok(e) = serde_json::from_str::<Event>(&line) {
                    if keep(&e) {
                        out.push(e);
                    }
                }
            }
        }
        out
    }

    /// The event log as written, every kept file oldest first, and its
    /// line count and last line's SHA-256 (faz-26/04). Like
    /// [`Store::events_where`], the files are opened under the lock and read
    /// after it: 40 MB would keep every heartbeat waiting (faz-39/03).
    pub fn event_log(&self) -> (Vec<u8>, u64, String) {
        let (files, waiting, last) = {
            let d = self.data.lock().unwrap_or_else(|p| p.into_inner());
            (
                self.open_events(),
                d.unwritten.iter().map(String::as_str).collect::<String>(),
                d.last_event.clone(),
            )
        };
        let size: u64 = files.iter().map(|(_, len)| len + 1).sum();
        // Room for the export's signed line too: one allocation.
        let mut out = Vec::with_capacity(size as usize + waiting.len() + 1024);
        for (f, len) in files {
            let _ = f.take(len).read_to_end(&mut out);
            if !out.ends_with(b"\n") && !out.is_empty() {
                out.push(b'\n');
            }
        }
        out.extend_from_slice(waiting.as_bytes());
        let count = out.split(|b| *b == b'\n').filter(|l| !l.is_empty()).count() as u64;
        (out, count, last)
    }

    /// The event files and their lengths now; call it under the lock. A
    /// rotation renames a file, an open handle keeps it.
    fn open_events(&self) -> Vec<(File, u64)> {
        event_files(&self.dir)
            .iter()
            .filter_map(|p| {
                let f = File::open(p).ok()?;
                let len = f.metadata().ok()?.len();
                Some((f, len))
            })
            .collect()
    }

    /// The log's line count and last line's SHA-256, without reading it
    /// (faz-27/04).
    pub fn event_head(&self) -> (u64, String) {
        let d = self.data.lock().unwrap_or_else(|p| p.into_inner());
        (d.event_lines, d.last_event.clone())
    }

    pub fn dir(&self) -> &Path {
        &self.dir
    }

    /// Loads one kind of record from disk again (records another process
    /// wrote, e.g. `edgeslot-fleet admin token` while the server runs).
    /// Reads one kind from disk again (records another process wrote, such
    /// as `admin token`), at most once per [`RELOAD_EVERY`]: `Ok(false)`
    /// when it was too soon. The read is under the lock, so a change made
    /// meanwhile (a token revoked) is never undone by an older read.
    pub fn reload<T: Record>(&self) -> Result<bool, String> {
        {
            let now = std::time::Instant::now();
            let mut r = self.reloaded.lock().unwrap_or_else(|p| p.into_inner());
            if r.get(T::KIND)
                .is_some_and(|t| now.duration_since(*t) < RELOAD_EVERY)
            {
                return Ok(false);
            }
            r.insert(T::KIND, now);
        }
        let mut d = self.data.lock().unwrap_or_else(|p| p.into_inner());
        let mut fresh = Data::default();
        load::<T>(&self.dir, &mut fresh)?;
        *T::table(&mut d) = std::mem::take(T::table(&mut fresh));
        Ok(true)
    }

    /// Reads under the lock.
    pub fn read<R>(&self, f: impl FnOnce(&Data) -> R) -> R {
        f(&self.data.lock().unwrap_or_else(|p| p.into_inner()))
    }

    /// Changes under the lock; `f` writes through the [`Tx`].
    pub fn update<R>(&self, f: impl FnOnce(&mut Tx) -> R) -> R {
        let mut tx = Tx {
            dir: &self.dir,
            backlog: &self.backlog,
            data: self.data.lock().unwrap_or_else(|p| p.into_inner()),
            touched: Vec::new(),
            dirs: Default::default(),
            events: false,
            durable_event: false,
            batches: Vec::new(),
            queue: Vec::new(),
        };
        let r = f(&mut tx);
        let touched = std::mem::take(&mut tx.touched);
        let durable = !tx.dirs.is_empty() || tx.durable_event;
        // Someone's own event that is still in memory only.
        let waits = tx.durable_event
            && !(tx.data.unwritten.is_empty() && tx.data.missed == 0 && tx.data.unsaved.is_empty());
        let queue = std::mem::take(&mut tx.queue);
        if !tx.batches.is_empty() {
            self.settle.want().batches.append(&mut tx.batches);
        }
        let ticket = durable.then(|| self.settle.note(&tx.dirs, tx.events));
        drop(tx);
        let failed = match ticket.map(|t| self.settle.settle(&self.dir, t)) {
            Some(Err(e)) => {
                self.backlog
                    .errors
                    .fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                eprintln!("edgeslot-fleet: {e}");
                Some(e)
            }
            _ => waits.then(|| "part of it waits for disk space".to_string()),
        };
        if !queue.is_empty() {
            // Only now, or a power cut could leave a batch on some of its
            // devices. When the file could not be made durable, the more so.
            self.backlog.lock().wait_for(queue);
            self.backlog.news.notify_all();
        }
        if failed.is_some() {
            UNSETTLED.with(|u| *u.borrow_mut() = failed);
        }
        if let Some(hook) = self.on_put.get() {
            for (kind, id) in touched {
                hook(kind, &id);
            }
        }
        r
    }

    /// Writes what a full disk kept in memory; the server calls it every
    /// second.
    pub fn retry_writes(&self) {
        {
            let mut g = self.backlog.lock();
            if g.on && g.waiting.is_empty() && g.busy.is_none() && !g.owed.none() {
                let keys: Vec<Key> = g.owed.records().cloned().collect();
                g.wait_for(keys);
                drop(g);
                self.backlog.news.notify_all();
            }
        }
        {
            let d = self.data.lock().unwrap_or_else(|p| p.into_inner());
            if d.unwritten.is_empty() && d.missed == 0 && d.unsaved.is_empty() {
                return;
            }
        }
        self.update(|tx| {
            write_events(tx.dir, &mut tx.data);
            tx.events = true;
            tx.dirs.insert("");
            if tx.data.unwritten.is_empty() && tx.data.missed > 0 {
                let n = std::mem::take(&mut tx.data.missed);
                tx.event(
                    "log.missed",
                    "",
                    "",
                    format!("{n} events were not recorded: the disk was full"),
                );
            }
            while let Some(((kind, id), bytes)) = tx.data.unsaved.pop_first() {
                // A device's record may have changed since (its heartbeats).
                let bytes = match tx.data.devices.get(&id).filter(|_| kind == Device::KIND) {
                    Some(d) => {
                        tx.backlog.claim(&(kind, id.clone()));
                        record_bytes(d).unwrap_or(bytes)
                    }
                    None => bytes,
                };
                if write_whole(&tx.dir.join(kind).join(format!("{id}.json")), &bytes).is_err() {
                    tx.data.unsaved.insert((kind, id), bytes);
                    break;
                }
                tx.dirs.insert(kind);
            }
        });
        // Nobody waits for an answer here.
        take_unsettled();
    }

    /// Event lines and records only memory has (a full disk).
    pub fn unwritten(&self) -> usize {
        let d = self.data.lock().unwrap_or_else(|p| p.into_inner());
        d.unwritten.len() + d.unsaved.len()
    }

    /// Sets the hook told about every record written (once).
    pub fn on_put(&self, hook: Box<PutHook>) {
        let _ = self.on_put.set(hook);
    }
}

/// The record kinds, as folder names.
pub const KINDS: [&str; 12] = [
    "tokens",
    "users",
    "enroll",
    "devices",
    "rollouts",
    "configs",
    "alert-rules",
    "alerts",
    "actions",
    "windows",
    "bulk-actions",
    "reports",
];

/// One member of a backup written to a spool file (faz-29/01): its name,
/// length and mode, and for a kind's records their count.
pub struct Spooled {
    pub name: String,
    pub len: u64,
    pub mode: u32,
    pub count: Option<usize>,
}

/// Counts what goes through to `w`.
struct Counted<'a> {
    w: &'a mut dyn Write,
    n: u64,
}

impl Write for Counted<'_> {
    fn write(&mut self, b: &[u8]) -> std::io::Result<usize> {
        let k = self.w.write(b)?;
        self.n += k as u64;
        Ok(k)
    }

    fn flush(&mut self) -> std::io::Result<()> {
        self.w.flush()
    }
}

fn table_json<T: Record>(
    d: &mut Data,
    w: &mut dyn Write,
    out: &mut Vec<Spooled>,
) -> Result<(), String> {
    let mut c = Counted { w, n: 0 };
    serde_json::to_writer(&mut c, &*T::table(d)).map_err(|e| e.to_string())?;
    c.write_all(b"\n").map_err(|e| e.to_string())?;
    out.push(Spooled {
        name: format!("records/{}.json", T::KIND),
        len: c.n,
        mode: 0o600,
        count: Some(T::table(d).len()),
    });
    Ok(())
}

impl Store {
    /// A consistent copy of the state (faz-22/05), taken under the lock:
    /// each kind's records from memory as one `records/<kind>.json` (an
    /// object by id), the event logs and the server key, written one
    /// after another to `w` (faz-29/01: a spool file, not memory; some
    /// 100 MB at 20 000 devices). Devices appear with their latest
    /// heartbeat even when its record was not written yet (D-151).
    pub fn backup_spool(&self, w: &mut dyn Write) -> Result<Vec<Spooled>, String> {
        let mut out = Vec::new();
        // faz-30/05: one hold writes the small tables, takes the device
        // ids and opens the event files (their lengths fixed there; an
        // open handle survives a rotation's rename). The devices, most of
        // the bytes, follow a chunk a hold, so a heartbeat waits for one
        // chunk at most (whole: ~100 ms at 10 000 devices, x86).
        let mut small = Vec::new();
        let (ids, events) = {
            let mut g = self.data.lock().unwrap_or_else(|p| p.into_inner());
            let d = &mut *g;
            table_json::<Token>(d, &mut small, &mut out)?;
            table_json::<crate::users::User>(d, &mut small, &mut out)?;
            table_json::<EnrollToken>(d, &mut small, &mut out)?;
            let ids: Vec<String> = d.devices.keys().cloned().collect();
            out.push(Spooled {
                name: format!("records/{}.json", Device::KIND),
                len: 0,
                mode: 0o600,
                count: None,
            });
            table_json::<crate::rollouts::Rollout>(d, &mut small, &mut out)?;
            table_json::<crate::configs::ConfigSet>(d, &mut small, &mut out)?;
            table_json::<crate::alerts::AlertRule>(d, &mut small, &mut out)?;
            table_json::<crate::alerts::Alert>(d, &mut small, &mut out)?;
            table_json::<crate::actions::Action>(d, &mut small, &mut out)?;
            table_json::<crate::windows::Window>(d, &mut small, &mut out)?;
            table_json::<crate::actions::Bulk>(d, &mut small, &mut out)?;
            table_json::<crate::monthly::Frozen>(d, &mut small, &mut out)?;
            let mut events = Vec::new();
            for p in event_files(&self.dir) {
                let f = File::open(&p).map_err(|e| format!("{}: {e}", p.display()))?;
                let len = f
                    .metadata()
                    .map_err(|e| format!("{}: {e}", p.display()))?
                    .len();
                let name = p.file_name().and_then(|n| n.to_str()).unwrap_or("");
                events.push((name.to_string(), f, len));
            }
            (ids, events)
        };
        // The tables in their order, the devices in their place: the same
        // `{"id":{...},...}` as one `serde_json::to_writer` of the table.
        let mut at = 0usize;
        for s in out.iter_mut() {
            if s.name == format!("records/{}.json", Device::KIND) {
                let (len, count) = self.devices_json(&ids, w)?;
                s.len = len;
                s.count = Some(count);
            } else {
                let n = s.len as usize;
                w.write_all(&small[at..at + n]).map_err(|e| e.to_string())?;
                at += n;
            }
        }
        // The event logs as they were under the lock: later lines are
        // appended past `len` and not copied.
        for (name, f, len) in events {
            let got = std::io::copy(&mut (&f).take(len), w).map_err(|e| format!("{name}: {e}"))?;
            if got != len {
                return Err(format!("{name}: {got} of {len} bytes"));
            }
            out.push(Spooled {
                name,
                len,
                mode: 0o600,
                count: None,
            });
        }
        for (name, mode) in [("server.key", 0o600), ("server.pub", 0o644)] {
            match fs::read(self.dir.join(name)) {
                Ok(b) => {
                    w.write_all(&b).map_err(|e| format!("{name}: {e}"))?;
                    out.push(Spooled {
                        name: name.to_string(),
                        len: b.len() as u64,
                        mode,
                        count: None,
                    });
                }
                Err(e) if e.kind() == std::io::ErrorKind::NotFound => {}
                Err(e) => return Err(format!("{name}: {e}")),
            }
        }
        Ok(out)
    }
}

impl Store {
    /// The devices of `ids` still enrolled, as a JSON object by id, a
    /// [`BACKUP_CHUNK`] a lock hold; answers its length and count.
    fn devices_json(&self, ids: &[String], w: &mut dyn Write) -> Result<(u64, usize), String> {
        let mut c = Counted { w, n: 0 };
        let mut count = 0;
        let mut buf = Vec::with_capacity(1 << 20);
        c.write_all(b"{").map_err(|e| e.to_string())?;
        for chunk in ids.chunks(BACKUP_CHUNK) {
            buf.clear();
            {
                let g = self.data.lock().unwrap_or_else(|p| p.into_inner());
                for id in chunk {
                    let Some(dev) = g.devices.get(id) else {
                        continue;
                    };
                    if count > 0 {
                        buf.push(b',');
                    }
                    serde_json::to_writer(&mut buf, id).map_err(|e| e.to_string())?;
                    buf.push(b':');
                    serde_json::to_writer(&mut buf, dev).map_err(|e| e.to_string())?;
                    count += 1;
                }
            }
            c.write_all(&buf).map_err(|e| e.to_string())?;
            let_others_in();
        }
        c.write_all(b"}\n").map_err(|e| e.to_string())?;
        Ok((c.n, count))
    }
}

/// Between two holds of the lock in a loop over the fleet. The mutex is
/// not fair: taken again at once, it leaves whoever waits for it waiting
/// for the whole loop (measured: 38 ms for a backup's 20 000 devices, each
/// hold under 4 ms, and yielding the CPU does not help; faz-38/03).
pub(crate) fn let_others_in() {
    std::thread::sleep(std::time::Duration::from_micros(200));
}

/// Devices a backup writes under one hold of the store lock (faz-30/05):
/// ~2.5 ms at 256 (x86).
pub const BACKUP_CHUNK: usize = 256;

impl Tx<'_> {
    /// Writes a record to disk, then to memory.
    pub fn put<T: Record>(&mut self, r: T) -> Result<(), String> {
        let id = r.id().to_string();
        if !valid_id(&id) {
            return Err(format!("bad id {id:?}"));
        }
        let bytes = record_bytes(&r)?;
        let key = (T::KIND, id.clone());
        self.backlog.claim(&key);
        write_whole(&self.dir.join(T::KIND).join(format!("{id}.json")), &bytes)?;
        self.backlog.lock().owed.written(&key, r.batch());
        self.dirs.insert(T::KIND);
        self.data.unsaved.remove(&(T::KIND, id.clone()));
        self.touched.push((T::KIND, id.clone()));
        T::table(&mut self.data).insert(id, r);
        Ok(())
    }

    /// [`Tx::put`] for what the server noticed by itself (an alert, an
    /// expiry): when the disk is full memory has it all the same and the
    /// disk gets it later, or the server would notice it anew each second.
    pub fn keep<T: Record + Clone>(&mut self, r: T) {
        let id = r.id().to_string();
        let bytes = record_bytes(&r);
        if self.put(r.clone()).is_err() && valid_id(&id) {
            if let Ok(b) = bytes {
                self.data.unsaved.insert((T::KIND, id.clone()), b);
                self.touched.push((T::KIND, id.clone()));
                T::table(&mut self.data).insert(id, r);
            }
        }
    }

    /// A device record that only repeats what the device itself reported
    /// (last seen, status, version): to memory now, to disk soon and without
    /// the lock, so the fleet does not wait for this fsync (faz-38/03). A
    /// crash before that leaves the older record, which the device's next
    /// heartbeat brings up to date. Anything the server promised (pins,
    /// revocation, configuration) goes through [`Tx::put`]. Nobody is told
    /// through the hook: the device itself brought the news.
    pub fn put_later(&mut self, d: Device) -> Result<(), String> {
        self.later(d)
    }

    /// The same for an action that was sent. Lost in a crash, it is sent
    /// again, and the agent carries out each one once.
    pub fn sent_later(&mut self, a: Action) -> Result<(), String> {
        self.later(a)
    }

    /// Only the kinds [`Store::write_later`] knows.
    fn later<T: Record>(&mut self, r: T) -> Result<(), String> {
        let id = r.id().to_string();
        if !valid_id(&id) {
            return Err(format!("bad id {id:?}"));
        }
        let mut g = self.backlog.lock();
        if !g.on {
            drop(g);
            return self.put(r);
        }
        g.wait_for(vec![(T::KIND, id.clone())]);
        drop(g);
        self.backlog.news.notify_all();
        T::table(&mut self.data).insert(id, r);
        Ok(())
    }

    /// Changes many devices as one: in memory at once, durable as a whole
    /// when [`Store::update`] returns (its fsync is after the lock, see
    /// [`Settle`]), the records written after that. On an error nothing is
    /// changed.
    pub fn patch(&mut self, groups: Vec<Group>) -> Result<(), String> {
        let b = Batch {
            groups,
            ..Batch::default()
        };
        self.batch(b, false)
    }

    /// [`Tx::patch`], durable before this returns: for a record written
    /// after it that relies on it.
    pub fn patch_first(&mut self, groups: Vec<Group>) -> Result<(), String> {
        let b = Batch {
            groups,
            ..Batch::default()
        };
        self.batch(b, true)
    }

    /// The same for many new actions.
    pub fn add_actions(&mut self, actions: Vec<Action>) -> Result<(), String> {
        let b = Batch {
            actions,
            ..Batch::default()
        };
        self.batch(b, false)
    }

    fn batch(&mut self, mut b: Batch, sync: bool) -> Result<(), String> {
        let n = b.actions.len() + b.groups.iter().map(|g| g.devices.len()).sum::<usize>();
        // Without the writer's thread (a command, a test), or for one:
        // a file each.
        if n < 2 || !self.backlog.lock().on {
            for g in b.groups {
                for id in &g.devices {
                    if let Some(mut d) = self.data.devices.get(id).cloned() {
                        g.patch.apply(&mut d);
                        self.put(d)?;
                    }
                }
            }
            return b.actions.into_iter().try_for_each(|a| self.put(a));
        }
        b.seq = self.data.batch + 1;
        crate::journal::write(self.dir, &b, sync)?;
        self.data.batch = b.seq;
        self.dirs.insert(crate::journal::DIR);
        let seq = b.seq;
        let keys = b.apply(&mut self.data, false);
        self.touched.extend(keys.iter().cloned());
        self.backlog.lock().owed.add(seq, &keys);
        if !sync {
            self.batches.push(seq);
        }
        self.queue.extend(keys);
        Ok(())
    }

    /// Whether a batch's file is left: a new record of it that is removed
    /// now would come back after a crash.
    pub fn batch_left(&self) -> bool {
        !self.backlog.lock().owed.none()
    }

    pub fn remove<T: Record>(&mut self, id: &str) -> Result<Option<T>, String> {
        if !valid_id(id) {
            return Ok(None);
        }
        let key = (T::KIND, id.to_string());
        self.backlog.claim(&key);
        let p = self.dir.join(T::KIND).join(format!("{id}.json"));
        match fs::remove_file(&p) {
            Ok(()) => {
                self.dirs.insert(T::KIND);
            }
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => {}
            Err(e) => return Err(format!("{}: {e}", p.display())),
        }
        self.backlog.lock().owed.written(&key, u64::MAX);
        self.data.unsaved.remove(&key);
        Ok(T::table(&mut self.data).remove(id))
    }

    /// Appends an event to the log file and to memory. A failed append is
    /// reported on stderr only: events must never block a change.
    pub fn event(&mut self, kind: &str, device: &str, actor: &str, message: impl Into<String>) {
        self.event_on(kind, device, actor, message, Vec::new());
    }

    /// An event about many devices at once (faz-31/04).
    pub fn event_on(
        &mut self,
        kind: &str,
        device: &str,
        actor: &str,
        message: impl Into<String>,
        devices: Vec<String>,
    ) {
        self.event_with(kind, device, actor, message, devices, Changes::new())
    }

    /// [`Tx::event_on`] with each device's label changes (faz-32/03).
    pub fn event_with(
        &mut self,
        kind: &str,
        device: &str,
        actor: &str,
        message: impl Into<String>,
        devices: Vec<String>,
        changes: Changes,
    ) {
        let e = Event {
            devices,
            changes,
            time: now(),
            kind: kind.into(),
            device: device.into(),
            actor: actor.into(),
            message: message.into(),
            // The first line of a new log starts the chain from zeros.
            prev: if self.data.last_event.is_empty() {
                "0".repeat(64)
            } else {
                self.data.last_event.clone()
            },
        };
        self.events = true;
        self.durable_event |= !actor.is_empty();
        if self.data.event_lines == 0 {
            self.dirs.insert(""); // a new file: its name too
        }
        if self.data.unwritten.len() >= UNWRITTEN_MAX {
            // Outside the chain, which has no gap: counted, and said so in
            // it once there is space.
            self.data.missed += 1;
        } else {
            let line = serde_json::to_string(&e).unwrap_or_default();
            self.data.last_event = edgeslot_tool::audit::line_hash(&line);
            self.data.event_lines += 1;
            self.data.unwritten.push_back(line + "\n");
            write_events(self.dir, &mut self.data);
        }
        self.data.events.push_back(e);
        if self.data.events.len() > EVENTS_IN_MEMORY {
            self.data.events.pop_front();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn tmp(name: &str) -> PathBuf {
        let d = std::env::temp_dir().join(format!("es-fleet-store-{name}-{}", std::process::id()));
        let _ = fs::remove_dir_all(&d);
        d
    }

    fn device(id: &str, version: &str) -> Device {
        serde_json::from_value(serde_json::json!({
            "id": id, "name": id, "public_key": "", "enrolled": 1, "version": version}))
        .unwrap()
    }

    fn on_disk(dir: &Path, id: &str) -> Option<Device> {
        let b = fs::read(dir.join("devices").join(format!("{id}.json"))).ok()?;
        Some(serde_json::from_slice(&b).unwrap())
    }

    #[test]
    fn what_a_power_cut_left_at_the_logs_end_is_set_aside() {
        let dir = tmp("log-cut");
        let s = Store::open(&dir).unwrap();
        for i in 0..3 {
            s.update(|tx| tx.event("t", "", "ada", format!("event {i}")));
        }
        assert_eq!(s.repair_events(), Ok(None));
        let f = dir.join(EVENTS_FILE);
        let whole = fs::read(&f).unwrap();
        for (n, tail) in [
            &b"{\"time\":17"[..],
            &[0; 5000][..],
            b"\0\0\0\n{\"time\":1}\n",
        ]
        .into_iter()
        .enumerate()
        {
            for old in fs::read_dir(&dir).unwrap().flatten() {
                if old.file_name().to_string_lossy().contains("cut-") {
                    fs::remove_file(old.path()).unwrap();
                }
            }
            fs::write(&f, [&whole[..], tail].concat()).unwrap();
            let s = Store::open(&dir).unwrap();
            assert_eq!(s.repair_events(), Ok(Some(tail.len() as u64)), "{n}");
            assert_eq!(s.repair_events(), Ok(None));
            s.update(|tx| tx.event("t", "", "ada", "after"));
            let text = fs::read_to_string(&f).unwrap();
            let lines: Vec<&str> = text.lines().collect();
            assert_eq!(lines.len(), 5);
            assert_eq!(s.event_head().0, 5);
            assert!(lines[3].contains("log.repaired"));
            for w in lines.windows(2) {
                let e: Event = serde_json::from_str(w[1]).unwrap();
                assert_eq!(e.prev, edgeslot_tool::audit::line_hash(w[0]));
            }
            let kept = fs::read_dir(&dir)
                .unwrap()
                .flatten()
                .find(|e| e.file_name().to_string_lossy().starts_with("events.cut-"));
            assert_eq!(fs::read(kept.unwrap().path()).unwrap(), tail);
        }
        // A line changed by hand is left for verification to find.
        let edited = [&whole[..], b"not json\n", &whole[..]].concat();
        fs::write(&f, &edited).unwrap();
        assert_eq!(Store::open(&dir).unwrap().repair_events(), Ok(None));
        assert_eq!(fs::read(&f).unwrap(), edited);
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn events_wait_for_space_in_order_and_the_chain_holds() {
        let dir = tmp("log-full");
        let s = Store::open(&dir).unwrap();
        s.update(|tx| tx.event("t", "", "ada", "before"));
        assert_eq!(take_unsettled(), None);
        // /dev/full answers every write as a full disk does.
        let (log, aside) = (dir.join(EVENTS_FILE), dir.join("aside"));
        fs::rename(&log, &aside).unwrap();
        std::os::unix::fs::symlink("/dev/full", &log).unwrap();
        s.update(|tx| tx.event("t", "", "", "nobody asked"));
        assert_eq!(take_unsettled(), None);
        s.update(|tx| tx.event("t", "", "ada", "full"));
        assert!(take_unsettled().is_some(), "confirmed without its event");
        s.retry_writes();
        assert_eq!((s.unwritten(), take_unsettled()), (2, None));
        assert!(s.sync_log().is_err());
        // The head and the log agree meanwhile.
        assert_eq!(s.event_head().0, 3);
        s.read(|d| assert_eq!(d.events.len(), 3));
        // More than memory keeps: counted.
        s.data.lock().unwrap().missed = 7;
        fs::remove_file(&log).unwrap();
        fs::rename(&aside, &log).unwrap();
        s.retry_writes();
        assert_eq!(s.unwritten(), 0);
        s.sync_log().unwrap();
        let (text, count, last) = s.event_log();
        let text = String::from_utf8(text).unwrap();
        let lines: Vec<&str> = text.lines().collect();
        assert_eq!((count, lines.len()), (4, 4));
        assert!(lines[3].contains("7 events were not recorded"));
        assert_eq!(last, edgeslot_tool::audit::line_hash(lines[3]));
        for w in lines.windows(2) {
            let e: Event = serde_json::from_str(w[1]).unwrap();
            assert_eq!(e.prev, edgeslot_tool::audit::line_hash(w[0]));
        }
        assert_eq!(Store::open(&dir).unwrap().event_head(), (4, last));
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn what_the_server_noticed_is_kept_until_it_can_be_written() {
        let dir = tmp("keep");
        let s = Store::open(&dir).unwrap();
        let gone = dir.join("gone");
        fs::rename(dir.join("devices"), &gone).unwrap();
        s.update(|tx| tx.keep(device("a", "1")));
        s.update(|tx| tx.keep(device("b", "1")));
        assert!(s.update(|tx| tx.put(device("c", "1"))).is_err());
        s.read(|d| assert_eq!(d.devices.keys().collect::<Vec<_>>(), ["a", "b"]));
        assert_eq!(s.unwritten(), 2);
        // Changed and removed meanwhile: the newest state counts.
        s.data
            .lock()
            .unwrap()
            .devices
            .insert("a".into(), device("a", "2"));
        s.update(|tx| tx.remove::<Device>("b")).unwrap();
        fs::rename(&gone, dir.join("devices")).unwrap();
        s.retry_writes();
        assert_eq!(s.unwritten(), 0);
        assert_eq!(on_disk(&dir, "a").unwrap().version, "2");
        assert!(on_disk(&dir, "b").is_none() && on_disk(&dir, "c").is_none());
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn a_change_is_settled_before_update_returns() {
        let dir = tmp("settle");
        let s = Store::open(&dir).unwrap();
        s.backlog.lock().on = true;
        let state = |s: &Store| (s.settle.want().ticket, *s.settle.done.lock().unwrap());
        // What a device tells, and events of nobody's doing, wait for nothing.
        s.update(|tx| tx.event("first", "", "ada", "the file is new"));
        assert_eq!(state(&s), (1, 1));
        s.update(|tx| {
            tx.put_later(device("a", "1")).unwrap();
            tx.event("device.offline", "a", "", "gone");
        });
        assert_eq!(state(&s), (1, 1));
        s.update(|tx| tx.put(device("a", "2"))).unwrap();
        s.update(|tx| tx.remove::<Device>("a")).unwrap();
        s.update(|tx| tx.event("x", "", "ada", "by a person"));
        assert_eq!(state(&s), (4, 4));
        assert!(s.settle.want().dirs.is_empty() && !s.settle.want().events);
        // Side by side: everyone returns settled.
        std::thread::scope(|sc| {
            for t in 0..8 {
                let s = &s;
                sc.spawn(move || {
                    for i in 0..20 {
                        s.update(|tx| tx.put(device(&format!("d{t}-{i}"), "1")))
                            .unwrap();
                    }
                });
            }
        });
        assert_eq!(state(&s), (164, 164));
        // A failure is counted and stays to be done.
        s.flush();
        fs::rename(dir.join("devices"), dir.join("gone")).unwrap();
        let t = s.settle.note(&["devices"].into(), false);
        assert!(s.settle.settle(&dir, t).is_err());
        fs::rename(dir.join("gone"), dir.join("devices")).unwrap();
        assert!(s.settle.want().dirs.contains("devices"));
        s.update(|tx| tx.put(device("a", "3"))).unwrap();
        assert!(s.settle.want().dirs.is_empty());
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn a_record_put_later_never_lands_on_a_newer_one() {
        let dir = tmp("later");
        let s = Store::open(&dir).unwrap();
        // Without the writer's thread: written at once.
        s.update(|tx| tx.put_later(device("a", "1"))).unwrap();
        assert_eq!(on_disk(&dir, "a").unwrap().version, "1");

        s.backlog.lock().on = true;
        s.update(|tx| {
            for (id, v) in [("a", "2"), ("a", "3"), ("b", "1"), ("c", "1")] {
                tx.put_later(device(id, v)).unwrap();
            }
        });
        assert_eq!(s.backlog(), (3, 0));
        assert_eq!(on_disk(&dir, "a").unwrap().version, "1");
        assert_eq!(s.read(|d| d.devices["a"].version.clone()), "3");
        // Revoked and removed before the writer comes to them.
        s.update(|tx| {
            let mut a = tx.data.devices["a"].clone();
            a.revoked = true;
            tx.put(a).unwrap();
            tx.remove::<Device>("b").unwrap();
        });
        assert!(on_disk(&dir, "a").unwrap().revoked);
        assert_eq!(s.backlog().0, 1);
        s.flush();
        assert_eq!(s.backlog(), (0, 0));
        assert!(on_disk(&dir, "a").unwrap().revoked);
        assert!(on_disk(&dir, "b").is_none());
        assert!(on_disk(&dir, "c").is_some());

        // A write under way holds the change of the same device back, and
        // only that one.
        s.update(|tx| tx.put_later(device("c", "old"))).unwrap();
        let ((_, id), _, old) = s.take_next().unwrap();
        s.update(|tx| tx.put(device("d", "1"))).unwrap();
        let done = std::sync::atomic::AtomicBool::new(false);
        std::thread::scope(|sc| {
            sc.spawn(|| {
                s.update(|tx| tx.put(device("c", "new"))).unwrap();
                done.store(true, std::sync::atomic::Ordering::SeqCst);
            });
            std::thread::sleep(std::time::Duration::from_millis(50));
            assert!(!done.load(std::sync::atomic::Ordering::SeqCst));
            write_atomic(&dir.join("devices").join("c.json"), &old.unwrap()).unwrap();
            assert_eq!(id, "c");
            s.backlog.lock().busy = None;
            s.backlog.news.notify_all();
        });
        assert_eq!(on_disk(&dir, "c").unwrap().version, "new");
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn the_writer_and_changes_side_by_side_end_with_the_newest() {
        let dir = tmp("later-race");
        let s = std::sync::Arc::new(Store::open(&dir).unwrap());
        let w = std::sync::Arc::clone(&s);
        std::thread::spawn(move || w.write_later());
        while !s.backlog.lock().on {
            std::thread::yield_now();
        }
        std::thread::scope(|sc| {
            for t in 0..4 {
                let s = &s;
                sc.spawn(move || {
                    for i in 0..100 {
                        s.update(|tx| {
                            let id = format!("d{}", i % 3);
                            let n = tx.data.devices.get(&id).map_or(0, |d| d.last_seen);
                            let mut d = device(&id, "1");
                            d.last_seen = n + 1;
                            if (i + t) % 5 == 0 {
                                tx.put(d).unwrap();
                                let disk = on_disk(tx.dir, &id).unwrap();
                                assert_eq!(disk.last_seen, n + 1);
                            } else {
                                tx.put_later(d).unwrap();
                            }
                        });
                    }
                });
            }
        });
        s.flush();
        for id in ["d0", "d1", "d2"] {
            let mem = s.read(|d| d.devices[id].clone());
            assert_eq!(on_disk(&dir, id).unwrap(), mem);
        }
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn a_failed_later_write_is_counted() {
        let dir = tmp("later-fail");
        let s = Store::open(&dir).unwrap();
        s.backlog.lock().on = true;
        s.update(|tx| tx.put_later(device("a", "1"))).unwrap();
        fs::remove_dir_all(dir.join("devices")).unwrap();
        s.flush();
        assert_eq!(s.backlog(), (0, 1));
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn lines_are_counted_without_the_empty_ones() {
        let d = tmp("lines");
        fs::create_dir_all(&d).unwrap();
        let f = d.join("x");
        assert_eq!(lines_in(&f), 0);
        for (text, n) in [("", 0), ("\n\n", 0), ("a\n\nb\n", 2), ("a\nb", 2)] {
            fs::write(&f, text).unwrap();
            assert_eq!(lines_in(&f), n, "{text:?}");
        }
        fs::remove_dir_all(&d).unwrap();
    }

    #[test]
    fn records_and_events_survive_a_restart() {
        let d = tmp("reload");
        let s = Store::open(&d).unwrap();
        let t = Token {
            id: "t1".into(),
            name: "ops".into(),
            sha256: "ab".into(),
            created: 1,
            last_used: 0,
            role: Default::default(),
            scope: Default::default(),
            expires: 0,
            rotated: 0,
            previous: None,
            expired_noted: false,
        };
        s.update(|tx| {
            tx.put(t.clone()).unwrap();
            tx.put(Token {
                id: "t2".into(),
                ..t.clone()
            })
            .unwrap();
            tx.remove::<Token>("t2").unwrap();
            tx.event("token.create", "", "test", "made t1");
        });
        fs::write(d.join("tokens").join("t3.tmp"), "{half").unwrap();
        drop(s);
        let s = Store::open(&d).unwrap();
        s.read(|data| {
            assert_eq!(data.tokens.len(), 1);
            assert_eq!(data.tokens["t1"], t);
            assert_eq!(data.events.len(), 1);
            assert_eq!(data.events[0].kind, "token.create");
        });
        assert!(!d.join("tokens").join("t3.tmp").exists());
        fs::remove_dir_all(&d).unwrap();
    }

    /// Another process's token is picked up from disk, but a flood of
    /// misses reads the disk at most once per [`RELOAD_EVERY`], and a
    /// reload never brings back a token revoked meanwhile.
    #[test]
    fn reloads_are_throttled_and_never_undo_a_revoke() {
        let d = tmp("throttle");
        let s = Store::open(&d).unwrap();
        let other = Store::open(&d).unwrap();
        let t = Token {
            id: "t1".into(),
            name: "ops".into(),
            sha256: "ab".into(),
            created: 1,
            last_used: 0,
            role: Default::default(),
            scope: Default::default(),
            expires: 0,
            rotated: 0,
            previous: None,
            expired_noted: false,
        };
        other.update(|tx| tx.put(t.clone())).unwrap();
        assert_eq!(s.reload::<Token>(), Ok(true));
        assert!(s.read(|d| d.tokens.contains_key("t1")));
        assert_eq!(s.reload::<Token>(), Ok(false));
        // Revoked here while reloads keep coming: it stays revoked.
        let flood = std::thread::scope(|sc| {
            let h = sc.spawn(|| {
                let mut n = 0;
                for _ in 0..2000 {
                    n += usize::from(s.reload::<Token>().unwrap());
                }
                n
            });
            s.update(|tx| tx.remove::<Token>("t1")).unwrap();
            h.join().unwrap()
        });
        assert!(flood <= 1, "{flood} reloads");
        std::thread::sleep(RELOAD_EVERY);
        assert_eq!(s.reload::<Token>(), Ok(true));
        assert!(!s.read(|d| d.tokens.contains_key("t1")));
        fs::remove_dir_all(&d).unwrap();
    }

    #[test]
    fn ids_become_file_names_only_when_safe() {
        for ok in ["a", "dev-01", "x_9"] {
            assert!(valid_id(ok), "{ok}");
        }
        for bad in ["", "../x", "A", "a/b", ".", &"a".repeat(65)] {
            assert!(!valid_id(bad), "{bad}");
        }
        let d = tmp("ids");
        let s = Store::open(&d).unwrap();
        let r = s.update(|tx| {
            tx.put(Token {
                id: "../evil".into(),
                name: String::new(),
                sha256: String::new(),
                created: 0,
                last_used: 0,
                role: Default::default(),
                scope: Default::default(),
                expires: 0,
                rotated: 0,
                previous: None,
                expired_noted: false,
            })
        });
        assert!(r.is_err());
        fs::remove_dir_all(&d).unwrap();
    }
}
