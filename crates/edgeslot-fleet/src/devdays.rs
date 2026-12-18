//! Each device's last [`DAYS`] UTC days (faz-33/03): seconds counted,
//! seconds online, outages and the longest offline run, so a site's
//! monthly report can name the devices that pulled it down. A fixed ring
//! a device, some 250 bytes: 10 000 devices ≈ 3 MB.
//!
//! Seconds are kept in units of two (u16: a whole day is 43 200).

use std::collections::HashMap;

use serde_json::{json, Value};

use crate::daily::{date, pct, DAY, MAX_STEP};
use crate::metrics::{Dec, Enc};

/// Days kept per device: a month and the days around it.
pub const DAYS: usize = 35;

/// Devices listed in a site's report.
pub const WORST: usize = 20;

#[derive(Debug, Clone, PartialEq)]
pub struct DevDays {
    /// The newest day held; slot `day % DAYS`.
    pub last: u32,
    /// Seconds counted, in twos (the device enrolled, the server running).
    pub secs: [u16; DAYS],
    /// Seconds online, in twos.
    pub online: [u16; DAYS],
    /// Times it went offline.
    pub outages: [u8; DAYS],
    /// The longest offline run seen in the day, minutes.
    pub longest: [u16; DAYS],
    /// The offline run going on now, seconds (memory only).
    pub run: u32,
}

impl Default for DevDays {
    fn default() -> Self {
        DevDays {
            last: 0,
            secs: [0; DAYS],
            online: [0; DAYS],
            outages: [0; DAYS],
            longest: [0; DAYS],
            run: 0,
        }
    }
}

/// Boxed: the map's spare slots hold a pointer, not a ring.
pub type DevMap = HashMap<String, Box<DevDays>>;

/// One day of one device, as stored and summed.
#[derive(Debug, Clone, Copy, Default, PartialEq)]
pub struct Day {
    pub secs: u16,
    pub online: u16,
    pub outages: u8,
    pub longest: u16,
}

impl DevDays {
    /// Moves the ring on to `day`, clearing the days it passes.
    fn roll(&mut self, day: u32) -> usize {
        if day > self.last {
            let gap = (day - self.last) as usize;
            for k in 1..=gap.min(DAYS) {
                let i = (self.last as usize + k) % DAYS;
                self.secs[i] = 0;
                self.online[i] = 0;
                self.outages[i] = 0;
                self.longest[i] = 0;
            }
            self.last = day;
        }
        day as usize % DAYS
    }

    /// The day `day`, if the ring still holds it.
    pub fn get(&self, day: u32) -> Option<Day> {
        if day > self.last || self.last - day >= DAYS as u32 {
            return None;
        }
        let i = day as usize % DAYS;
        Some(Day {
            secs: self.secs[i],
            online: self.online[i],
            outages: self.outages[i],
            longest: self.longest[i],
        })
    }

    pub(crate) fn set(&mut self, day: u32, d: Day) {
        if day + DAYS as u32 <= self.last {
            return;
        }
        let i = self.roll(day);
        self.secs[i] = d.secs;
        self.online[i] = d.online;
        self.outages[i] = d.outages;
        self.longest[i] = d.longest;
    }
}

/// Counts `step` seconds (at most [`MAX_STEP`]) ending at `time` for a
/// device, online or not.
pub fn add(d: &mut DevDays, time: u64, step: u64, online: bool) {
    add_span(d, time, step.min(MAX_STEP), online);
}

/// Counts `step` seconds as they are, for a history made up at once (the
/// demo's backfill) on steps longer than a sample.
pub fn add_span(d: &mut DevDays, time: u64, step: u64, online: bool) {
    let i = d.roll((time / DAY) as u32);
    // A step of 31 s counts 16: both sides alike, so the share holds.
    let half = step.div_ceil(2) as u16;
    d.secs[i] = d.secs[i].saturating_add(half);
    if online {
        d.online[i] = d.online[i].saturating_add(half);
        d.run = 0;
    } else {
        d.run = d.run.saturating_add(step as u32);
        d.longest[i] = d.longest[i].max((d.run / 60).min(u16::MAX as u32) as u16);
    }
}

/// The device went offline at `time`.
pub fn add_outage(d: &mut DevDays, time: u64) {
    let i = d.roll((time / DAY) as u32);
    d.outages[i] = d.outages[i].saturating_add(1);
}

/// The devices' days from `from` on: count, then per device its id, the
/// day count and each day (u32 day, four u16).
pub(crate) fn put(e: &mut Enc, map: &DevMap, from: u32) {
    let mut ids: Vec<&String> = map.keys().collect();
    ids.sort();
    e.u32(ids.len() as u32);
    for id in ids {
        let d = &map[id];
        let first = from.max((d.last + 1).saturating_sub(DAYS as u32));
        let days: Vec<(u32, Day)> = (first..=d.last)
            .filter_map(|k| {
                d.get(k)
                    .filter(|x| x.secs > 0 || x.outages > 0)
                    .map(|x| (k, x))
            })
            .collect();
        e.str(id);
        e.u32(days.len() as u32);
        for (k, x) in days {
            e.u32(k);
            e.u16(x.secs);
            e.u16(x.online);
            e.u16(x.outages.into());
            e.u16(x.longest);
        }
    }
}

/// Reads what [`put`] wrote into `map`: a day read replaces the one held.
pub(crate) fn read(
    d: &mut Dec,
    map: &mut DevMap,
    keep: impl Fn(&str) -> bool,
) -> Result<(), String> {
    for _ in 0..d.count(6)? {
        let id = d.str()?;
        let n = d.count(12)?;
        let mut days = Vec::with_capacity(n);
        for _ in 0..n {
            let day = d.u32()?;
            let x = Day {
                secs: d.u16()?,
                online: d.u16()?,
                outages: d.u16()?.min(u8::MAX.into()) as u8,
                longest: d.u16()?,
            };
            days.push((day, x));
        }
        if keep(&id) {
            let e = map.entry(id).or_default();
            for (day, x) in days {
                e.set(day, x);
            }
        }
    }
    Ok(())
}

impl Day {
    fn is_zero(&self) -> bool {
        *self == Day::default()
    }

    /// `self - base`, field by field, when no field went down.
    fn minus(&self, base: &Day) -> Option<Day> {
        Some(Day {
            secs: self.secs.checked_sub(base.secs)?,
            online: self.online.checked_sub(base.online)?,
            outages: self.outages.checked_sub(base.outages)?,
            longest: self.longest.checked_sub(base.longest)?,
        })
    }

    fn plus(&self, d: &Day) -> Day {
        Day {
            secs: self.secs.saturating_add(d.secs),
            online: self.online.saturating_add(d.online),
            outages: self.outages.saturating_add(d.outages),
            longest: self.longest.saturating_add(d.longest),
        }
    }
}

/// What the history files hold of the recent days, per device (faz-35/02):
/// every device of the map at the last write, with its days from `lo` on.
/// A journal record carries only the change from it, and names the
/// snapshot it follows (`base`, the first bytes of its checksum) and its
/// place after it (`seq`, the next record's): replayed over another
/// snapshot or twice, a change would count twice.
#[derive(Debug, Default, Clone, PartialEq)]
pub struct Shadow {
    pub lo: u32,
    pub days: HashMap<String, Vec<(u32, Day)>>,
    pub base: u64,
    pub seq: u32,
}

impl Shadow {
    fn day(&self, id: &str, k: u32) -> Day {
        self.days
            .get(id)
            .and_then(|v| v.iter().find(|(d, _)| *d == k))
            .map_or_else(Day::default, |x| x.1)
    }
}

/// The map's recent days as the history files will hold them.
pub(crate) fn shadow(map: &DevMap, lo: u32) -> Shadow {
    let days = map
        .iter()
        .map(|(id, d)| {
            let first = lo.max((d.last + 1).saturating_sub(DAYS as u32));
            let v = (first..=d.last)
                .filter_map(|k| d.get(k).filter(|x| !x.is_zero()).map(|x| (k, x)))
                .collect();
            (id.clone(), v)
        })
        .collect();
    Shadow {
        lo,
        days,
        base: 0,
        seq: 0,
    }
}

/// A journal record's device days (history format 5): the days from
/// `from` on as changes from `old`. Devices added since `old` are listed
/// first. For each day, the change most devices share is written once and
/// applies to every device the reader holds; a device whose day changed
/// otherwise (or a new one) is written with its whole day. 10 000 devices
/// online all along take a few bytes, where the whole days took ~310 KB.
pub(crate) fn put_changes(e: &mut Enc, map: &DevMap, old: &Shadow, from: u32) {
    let mut ids: Vec<&String> = map.keys().collect();
    ids.sort();
    let new: Vec<&&String> = ids
        .iter()
        .filter(|id| !old.days.contains_key(**id))
        .collect();
    e.u32(new.len() as u32);
    for id in &new {
        e.str(id);
    }
    let last = map.values().map(|d| d.last).max().unwrap_or(0);
    let first = from.min(last.saturating_add(1));
    e.u32(last.saturating_add(1) - first);
    for k in first..=last {
        let cur = |id: &str| map[id].get(k).unwrap_or_default();
        // The shadow lacks the day (it never should): whole days only.
        let mode = if k < old.lo {
            None
        } else {
            let mut n: HashMap<(u16, u16, u8, u16), usize> = HashMap::new();
            for id in ids.iter().filter(|id| old.days.contains_key(**id)) {
                if let Some(x) = cur(id).minus(&old.day(id, k)) {
                    *n.entry((x.secs, x.online, x.outages, x.longest))
                        .or_default() += 1;
                }
            }
            n.into_iter()
                .max_by(|a, b| a.1.cmp(&b.1).then(b.0.cmp(&a.0)))
                .map(|((secs, online, outages, longest), _)| Day {
                    secs,
                    online,
                    outages,
                    longest,
                })
        };
        e.u32(k);
        let mut rest: Vec<(&String, Day)> = Vec::new();
        for id in &ids {
            let x = cur(id);
            let member = old.days.contains_key(*id)
                && mode.is_some_and(|m| x.minus(&old.day(id, k)) == Some(m));
            if !member && (!x.is_zero() || old.days.contains_key(*id)) {
                rest.push((id, x));
            }
        }
        match mode {
            Some(m) => {
                e.u16(1);
                put_day(e, &m);
            }
            None => e.u16(0),
        }
        e.u32(rest.len() as u32);
        for (id, x) in rest {
            e.str(id);
            put_day(e, &x);
        }
    }
}

fn put_day(e: &mut Enc, x: &Day) {
    e.u16(x.secs);
    e.u16(x.online);
    e.u16(x.outages.into());
    e.u16(x.longest);
}

fn read_day(d: &mut Dec) -> Result<Day, String> {
    Ok(Day {
        secs: d.u16()?,
        online: d.u16()?,
        outages: d.u16()?.min(u8::MAX.into()) as u8,
        longest: d.u16()?,
    })
}

/// A journal record's device days as read, to apply in order.
#[derive(Debug, Default)]
pub(crate) struct Changes {
    new: std::collections::HashSet<String>,
    days: Vec<(u32, Option<Day>, HashMap<String, Day>)>,
}

/// Reads what [`put_changes`] wrote.
pub(crate) fn read_changes(d: &mut Dec) -> Result<Changes, String> {
    let mut c = Changes::default();
    for _ in 0..d.count(2)? {
        c.new.insert(d.str()?);
    }
    for _ in 0..d.count(10)? {
        let k = d.u32()?;
        let mode = match d.u16()? {
            0 => None,
            1 => Some(read_day(d)?),
            f => return Err(format!("device days: bad change kind {f}")),
        };
        let mut rest = HashMap::new();
        for _ in 0..d.count(10)? {
            let id = d.str()?;
            rest.insert(id, read_day(d)?);
        }
        c.days.push((k, mode, rest));
    }
    Ok(c)
}

impl Changes {
    /// Applies the record to `map`, which must hold what the history files
    /// held before it (the snapshot and the records before it, in order).
    pub(crate) fn apply(self, map: &mut DevMap, keep: impl Fn(&str) -> bool) {
        for (k, mode, rest) in self.days {
            if let Some(m) = mode {
                for (id, e) in map.iter_mut() {
                    if rest.contains_key(id) || self.new.contains(id) {
                        continue;
                    }
                    let x = e.get(k).unwrap_or_default().plus(&m);
                    if !x.is_zero() {
                        e.set(k, x);
                    }
                }
            }
            for (id, x) in rest {
                if keep(&id) {
                    let e = map.entry(id).or_default();
                    if !x.is_zero() {
                        e.set(k, x);
                    }
                }
            }
        }
        for id in self.new {
            if keep(&id) {
                map.entry(id).or_default();
            }
        }
    }
}

/// The `n` worst of `devices` (id, name) over the days `first..next`:
/// lowest online share first; devices with nothing counted are left out.
/// Also the first day any of them had counted.
pub fn worst<'a>(
    map: &DevMap,
    devices: impl Iterator<Item = (&'a str, &'a str)>,
    first: u32,
    next: u32,
    n: usize,
) -> (Vec<Value>, usize, Option<String>) {
    let mut rows: Vec<(f64, u64, Value)> = Vec::new();
    let mut from: Option<u32> = None;
    for (id, name) in devices {
        let Some(d) = map.get(id) else { continue };
        let (mut secs, mut online, mut outages, mut longest, mut days) =
            (0u64, 0u64, 0u64, 0u16, 0);
        for k in first..next {
            if let Some(x) = d.get(k).filter(|x| x.secs > 0) {
                secs += u64::from(x.secs);
                online += u64::from(x.online);
                outages += u64::from(x.outages);
                longest = longest.max(x.longest);
                days += 1;
                from = Some(from.map_or(k, |f| f.min(k)));
            }
        }
        if secs == 0 {
            continue;
        }
        let share = online as f64 / secs as f64;
        rows.push((
            share,
            outages,
            json!({"id": id, "name": name, "online": pct(online, secs),
                   "offline_hours": ((secs - online) as f64 / 1800.0 * 10.0).round() / 10.0,
                   "outages": outages, "longest_outage_min": longest, "days": days}),
        ));
    }
    let total = rows.len();
    rows.sort_by(|a, b| {
        a.0.total_cmp(&b.0)
            .then(b.1.cmp(&a.1))
            .then_with(|| a.2["name"].as_str().cmp(&b.2["name"].as_str()))
    });
    rows.truncate(n);
    (
        rows.into_iter().map(|r| r.2).collect(),
        total,
        from.map(date),
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_ring_keeps_35_days_and_a_round_trip_is_the_same() {
        let mut d = DevDays::default();
        let day0 = 20_000u32;
        for k in 0..40u64 {
            let t = (u64::from(day0) + k) * DAY + 3600;
            add(&mut d, t, 30, k % 2 == 0);
            if k == 39 {
                add_outage(&mut d, t);
            }
        }
        assert_eq!(d.last, day0 + 39);
        assert!(d.get(day0 + 4).is_none(), "five days fell out");
        assert_eq!(d.get(day0 + 5).unwrap().secs, 15);
        assert_eq!(d.get(day0 + 38).unwrap().online, 15);
        assert_eq!(
            d.get(day0 + 39).unwrap(),
            Day {
                secs: 15,
                online: 0,
                outages: 1,
                longest: 0
            }
        );
        // A long offline run: minutes, across samples.
        for k in 0..20u64 {
            add(
                &mut d,
                (u64::from(day0) + 39) * DAY + 7200 + k * 30,
                30,
                false,
            );
        }
        assert_eq!(d.get(day0 + 39).unwrap().longest, 10);
        let mut map = DevMap::new();
        map.insert("d1".into(), Box::new(d.clone()));
        let mut e = Enc(Vec::new());
        put(&mut e, &map, 0);
        let mut back = DevMap::new();
        read(&mut Dec(&e.0), &mut back, |_| true).unwrap();
        let b = &back["d1"];
        for k in day0..=day0 + 39 {
            assert_eq!(b.get(k), d.get(k), "day {k}");
        }
        // From a day on: only those days.
        let mut e = Enc(Vec::new());
        put(&mut e, &map, day0 + 38);
        let mut part = DevMap::new();
        read(&mut Dec(&e.0), &mut part, |id| id != "x").unwrap();
        assert_eq!(part["d1"].get(day0 + 37).map_or(0, |x| x.secs), 0);
        assert_eq!(part["d1"].get(day0 + 39), d.get(day0 + 39));
    }

    /// Journal records of changes (faz-35/02): replayed in order onto
    /// what the files held, they give back every device's days exactly,
    /// through new and deleted devices, outages, revoked (uncounted)
    /// devices and midnight; and a fleet online all along costs bytes, not
    /// a line per device.
    #[test]
    fn changes_replay_to_the_same_days() {
        let day0 = 20_000u64;
        let mut map = DevMap::new();
        for i in 0..200u64 {
            let mut d = DevDays::default();
            add(&mut d, day0 * DAY + 3600, 30, i % 7 != 0);
            map.insert(format!("d{i:03}"), Box::new(d));
        }
        // What the snapshot held.
        let mut disk = map.clone();
        let mut old = shadow(&map, 0);
        let mut quiet = 0;
        for round in 0..12u64 {
            let now = day0 * DAY + 80_000 + round * 1200; // crosses midnight
            for (i, (id, d)) in map.iter_mut().enumerate() {
                if id == "d005" {
                    continue; // revoked: not counted
                }
                for s in 0..10 {
                    add(d, now + s * 30, 30, (i as u64 + round) % 23 != 0);
                }
                if i % 50 == round as usize {
                    add_outage(d, now);
                }
            }
            if round == 3 {
                let mut d = DevDays::default();
                add(&mut d, now, 30, true);
                map.insert("new1".into(), Box::new(d));
                map.insert("new0".into(), Box::new(DevDays::default()));
            }
            if round == 5 {
                map.remove("d010");
            }
            let from = (now.saturating_sub(600) / DAY) as u32;
            let mut e = Enc(Vec::new());
            put_changes(&mut e, &map, &old, from);
            if round == 1 {
                quiet = e.0.len();
            }
            let alive = |id: &str| map.contains_key(id);
            let c = read_changes(&mut Dec(&e.0)).unwrap();
            c.apply(&mut disk, alive);
            disk.retain(|id, _| map.contains_key(id));
            old = shadow(&map, from.saturating_sub(1));
            assert_eq!(disk.len(), map.len(), "round {round}");
            for (id, d) in &map {
                for k in (day0 as u32 - 1)..=(day0 as u32 + 1) {
                    assert_eq!(disk[id].get(k), d.get(k), "round {round}, {id}, day {k}");
                }
            }
        }
        // 200 devices, ~9 with another change: far below a line each (~23 B).
        assert!(quiet < 200 * 23 / 4, "{quiet} bytes");
    }
}
