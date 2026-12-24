# Edgeslot Fleet

`edgeslot-fleet` is the fleet server: devices enroll with it, report their
health, and take their desired state (channel, pinned versions, and later
rollouts and configuration) from it. Operators use its API and web panel.
It is one static binary with its state in a folder (D-138).

Status: server core, operator API, device enrollment and signed heartbeats
the agent side and the web panel (faz-18/02–05).

## Running

```
edgeslot-fleet admin token --data /var/lib/edgeslot-fleet --name admin   # prints a token once
edgeslot-fleet serve --listen 127.0.0.1:8640 --data /var/lib/edgeslot-fleet
```

The server speaks plain HTTP/1.1. In production put it behind a TLS
reverse proxy ("TLS in front of the server" below) and expose only that. The first line it
prints on stdout names the address it listens on (`--listen 127.0.0.1:0`
picks a free port).

Limits: request header 16 KiB, body 1 MiB, bodies only with
`Content-Length` (no chunked uploads), keep-alive with a 15 s idle timeout.
One thread reads every connection without blocking and hands only whole
requests to the `--workers` threads, so slow or idle clients hold none
of them: a request must arrive within 30 s of its first byte, at most
10 000 connections are open and 64 MiB of unfinished requests buffered
at once. A handler that panics answers 500 and keeps its thread. See
docs/SECURITY.md for the threat model.

### Installing the server

From the release files (scripts/release_fleet.sh output, with the runtime release of edgeslot:scripts/release.sh merged in; faz-34/01):

<!-- vm-check fleet-server -->
```sh
RELEASE=https://releases.example/edgeslot-fleet/0.1.1
FLEET=https://fleet.example
REPO=https://repo.example/edge/
curl -fsSLO "$RELEASE/install_fleet.sh"
curl -fsSLO "$RELEASE/edgeslot-release.pub"
sudo sh install_fleet.sh --from "$RELEASE" --key edgeslot-release.pub \
    --public-url "$FLEET" --repo "$REPO" --repo-key repo.pub
```

`$REPO` is the package repository the devices pull from (edgeslot:docs/REPO.md) and
`repo.pub` the key its packages are signed with (not needed when that is
the release key); a device cannot be installed from a server started
without `--repo` (install.sh stops with "the fleet server names no package
repository"). The first admin token is printed once: sign in to the panel
with it.

It checks `edgeslotd` and `edgeslot-fleet-<version>.slot` against
`SHA256SUMS`, then has that `edgeslotd` check the slot's signature
against the release key (without `--key`, the single `.pub` of the
release: compare its fingerprint with a second source); a slot signed by
another key or a changed file installs nothing. It installs
`/usr/local/bin/edgeslot-fleet`, a system user `edgeslot-fleet`,
`/var/lib/edgeslot-fleet` (mode 700) with the release files in `dist/`
(so devices install from the server), and the unit
`/etc/systemd/system/edgeslot-fleet.service` (`--listen`, default
127.0.0.1:8640; `--repo`, `--repo-key`). On a new data folder it prints
the first admin token once. Run again with a newer release it replaces
the binary and keeps the data, the token and the unit (unless a setting
is given again). `--uninstall` keeps the data; `--uninstall --purge`
removes it. `--prefix <dir>` installs under another root without users or
services (scripts/test_install_fleet.sh runs in `bash scripts/check.sh`).
`edgeslot-fleet --version` and `/info` name the release's commit.
Under a real systemd (Debian 12 VM, scripts/vm_fleet_init.py, faz-35/01):
the service starts, survives a reboot, comes back after SIGKILL
(`Restart=always`), serves a device's one-command install in the same
machine, upgrades with a backup of an unmarked folder and is removed by
`--uninstall --purge` with its user.

### TLS in front of the server

The server itself speaks plain HTTP on 127.0.0.1; devices and browsers
reach it as `https://<name>` through a proxy on the same machine. With a
public name and ports 80 and 443 reachable from the internet,
packaging/Caddyfile.example is meant to be enough: Caddy gets and renews
the certificate, and devices trust it already (not tried here: it needs
the internet). The rest of this section is
nginx from Debian, with a certificate from any source or from a CA of
your own (a closed network). `--public-url` of the server and `FLEET` of
the devices are then `https://` plus that name, which the devices must be
able to resolve.

**A CA of your own** (skip it with a certificate from a public CA). Once,
best on a machine other than the server, because whoever has
`fleet-ca.key` can pose as any https site to every device that trusts it:

<!-- vm-check fleet-ca -->
```sh
openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -days 3650 \
    -subj "/CN=Edgeslot fleet CA" -addext keyUsage=critical,keyCertSign,cRLSign \
    -keyout fleet-ca.key -out fleet-ca.crt
```

The server's certificate, 90 days (for an address instead of a name write
`IP:` for `DNS:`). With the CA on another machine, copy `fleet.key` and
`fleet.crt` to the server and run the last line there:

<!-- vm-check fleet-cert -->
```sh
NAME=fleet.example
openssl req -new -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes \
    -subj "/CN=$NAME" -keyout fleet.key -out fleet.csr
printf 'subjectAltName=DNS:%s\nextendedKeyUsage=serverAuth\n' "$NAME" >fleet.ext
openssl x509 -req -in fleet.csr -CA fleet-ca.crt -CAkey fleet-ca.key -CAcreateserial \
    -days 90 -extfile fleet.ext -out fleet.crt
sudo install -D -m 600 -t /etc/nginx/tls fleet.key fleet.crt
```

**nginx**, on the server's machine:

<!-- vm-check fleet-tls -->
```sh
NAME=fleet.example
sudo apt-get install -y nginx
sudo tee /etc/nginx/sites-available/edgeslot-fleet >/dev/null <<EOF
server {
    listen 80;
    listen [::]:80;
    server_name $NAME;
    return 301 https://\$host\$request_uri;
}
server {
    listen 443 ssl;
    listen [::]:443 ssl;
    server_name $NAME;
    ssl_certificate /etc/nginx/tls/fleet.crt;
    ssl_certificate_key /etc/nginx/tls/fleet.key;
    access_log off;
    location / {
        proxy_pass http://127.0.0.1:8640;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host \$host;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_set_header X-Forwarded-For \$remote_addr;
    }
}
EOF
sudo ln -sf ../sites-available/edgeslot-fleet /etc/nginx/sites-enabled/edgeslot-fleet
sudo sed -i -e 's/^worker_processes .*/worker_processes auto; worker_rlimit_nofile 20000;/' \
    -e 's/worker_connections [0-9]*;/worker_connections 10000;/' /etc/nginx/nginx.conf
sudo nginx -t
sudo systemctl reload-or-restart nginx
```

The `sed` raises Debian's limit of 768 connections per worker: every
device holds one waiting request, which is two connections in nginx. With
the default, 383 devices could wait per worker (one a CPU core), and past
that nginx refused heartbeats too, so most of the fleet showed as offline.
As written above, 5000 devices ran without an error on 4 cores: nginx took
about 30 % of one core and 155 MB (280 MB for a moment after a reload), the
heartbeat's p99 was 51 to 55 ms instead of 9 ms without a proxy. A reload cuts
nobody off; a restart cuts every waiting device off once
(`scripts/tls_load.py`, `results/2026-12-23-tls-load.json`, `results/2026-12-23-wait-turns.json`; x86, a
heartbeat every 30 s, the load generator on the same machine; not a
board). `access_log off` because every wait is a line: 0.9 GB a day with
1000 devices, 3.9 GB with 5000; nginx's error log stays, and the server
itself logs a device's heartbeats and waits only when they fail. The two `X-Forwarded`
headers make the session cookie `Secure` and count failed logins per
client instead of per proxy.

**Devices** trust a public CA already. With your own, copy `fleet-ca.crt`
(never the `.key`) to the device before the install command; browsers
that open the panel need it too:

<!-- vm-check fleet-device-ca -->
```sh
sudo install -D -m 644 fleet-ca.crt /usr/local/share/ca-certificates/edgeslot-fleet-ca.crt
sudo update-ca-certificates
```

The agent uses the system's `curl`, so the system's trust store is all it
needs. A device that does not trust the certificate refuses the server
and keeps running what it has.

**Renewal.** Nothing renews a certificate of your own CA by itself, and an
expired one cuts every device off until it is replaced: plugins keep
running, and each device comes back on its own at its next round (`--every`,
300 s by default). Repeat the certificate block
well before the 90 days end, then `sudo systemctl reload nginx`; the
devices need nothing, because they trust the CA and not the certificate.
The server warns in time ("Watching the certificate" below);
`openssl x509 -enddate -noout -in /etc/nginx/tls/fleet.crt` prints the
end by hand. With certbot, point the two
`ssl_certificate` lines at `/etc/letsencrypt/live/<name>/` and reload nginx
from its deploy hook (certbot is not tried here: it needs the internet).
The device clock matters as well: a board without a battery clock must
have the time (NTP) before https works. Over plain http, or once the
certificate is accepted, a wrong clock is no obstacle: the server names its
own time, signed, and the agent goes on with that (faz-40/00).

**Watching the certificate** (faz-38/01). With an https `--public-url`
the server reads the certificate at that address once a day (every hour
while an alert is open, every minute once it has expired or cannot be
read) with the system's `curl`, whoever issued it. A built-in alert
(`tls.expiring`, no rule needed) opens 21 days before the end, is raised
again 7 days before and at the end, even when it was silenced, and closes
when a renewed certificate is served. A certificate made for a shorter
life warns later: in its last quarter and its last twelfth, so one that
is renewed at a third of its life (certbot, Caddy) never opens it unless
the renewal fails. It goes to the webhooks of every enabled rule without a
label selector (monthly reports aside); with none, it shows on the Alerts
page only. The page also shows the date, `/api/v1/info` has it as `tls`
(`expires`, `stage` 0 to 3, `read`, `error`) and `/metrics` as
`edgeslot_fleet_tls_certificate_expiry_seconds`.

The server must reach its own public name for this. When that fails for
a day, a second alert says so (`tls.unread`). Where the name does not
resolve on the server's machine or the router does not lead back in, a
line in `/etc/hosts` is enough: `127.0.0.1 fleet.example`.

These blocks run in the VM of scripts/vm_first_user.py (faz-37/01): a
device installs and enrolls over https, refuses the server while its
certificate is expired, and reports again after the renewal; the server's
alert opens and closes with it.

### Upgrading

Stop the server, replace the binary (install_fleet.sh with the newer
release does both) and start it. The data folder names its format in
`data-format.json` (faz-34/02): a newer server opening an older folder
(or one from before the file existed, format 0) first writes a backup to
`<data>/upgrade-backups/<time>-from-format-<n>.esfb` (the last two are
kept; `edgeslot-fleet admin restore <file> --data <new folder>` takes
it), then marks the folder and says so on stderr. A server older than
the folder's format refuses it, in `serve` and the admin commands, before
it writes anything, naming the version that wrote it: going back means
restoring that backup with the old binary. Servers from before faz-34/02
do not read the file, so do not start one on an upgraded folder.
Server and devices need not change on the same day: 0.1.0 devices work
with this server and devices of this version with a 0.1.0 server
(updates, rollouts, configurations, bulk actions, field data), and a
device goes forward and back on its own folders. `python3
scripts/version_change.py` (faz-41/00) tries all of it with the binaries
of release 0.1.0, a killed server and the way back included.
`python3 scripts/release_update.py` (faz-41/02) does it with the release
files: `install.sh` over 0.1.0, the agent and the runtime updating
themselves from the channel and by rollout, broken versions that go back.
`python3 scripts/upgrade_check.py` runs the whole path from the phase 30
server to this one (built from the public repository's history,
EDGESLOT_PUBLIC, default ../edgeslot).

Release files in CI (faz-35/03): the `release` workflow (by hand or a
`v*` tag) runs `bash scripts/release_fleet_ci.sh`: the public runtime
release at the pinned commit (cargo's checkout of it,
scripts/public_src.sh) and this server's files, each built twice and
compared, every slot opened with the public key alone, SHA256SUMS
checked; the folder is uploaded as the `edgeslot-fleet-dist` artifact and
no GitHub Release is made. The key: the `EDGESLOT_RELEASE_KEY` secret (the
`.key` file's text) and the `EDGESLOT_RELEASE_PUB` variable (the `.pub`
file's text); without them a throwaway key and `UNSIGNED.txt`. check.sh
runs the same script for x86_64 and installs a server and a device
(`install.sh --fleet`) from its output.

As a service: packaging/edgeslot-fleet.service (its own user, a state
directory, systemd hardening) and packaging/Caddyfile.example (Caddy gets
the certificate and passes `X-Forwarded-Proto`). Back up the data folder:
it holds the records, the event log and `server.key`, whose public half
the devices trust for configuration.

## Installing a device

Start the server with the release files (scripts/release_fleet.sh output) and
the repository its devices pull from:

```
edgeslot-fleet serve ... --repo https://repo.example/edge/ --trust /etc/edgeslot/trusted \
    --dist /var/lib/edgeslot-fleet/dist [--dist-repo URL] [--dist-channel stable]
```

It then serves, without sign-in, `GET /install.sh` (edgeslot:scripts/install.sh, pinned copy in crates/edgeslot-fleet/dist/),
`GET /dist/<file>`, `GET /dist/keys/<name>.pub` (the `--trust` keys) and
`GET /dist/fleet.env` (`repo=`, `channel=`, `key=` lines; `--dist-repo`
when devices reach the repository under another address; keys listed in
the trust folder's `revoked` file are neither named nor served, faz-36/02). The Enrollment
page then shows one command per token:

<!-- vm-check fleet-device -->
```sh
FLEET=https://fleet.example
TOKEN=ese_...
SERVER_KEY=0123abcd...
curl -fsSL "$FLEET/install.sh" | sudo sh -s -- \
  --fleet "$FLEET" --enroll-token "$TOKEN" --server-key "$SERVER_KEY" --name gw-01
```

(`TOKEN` and `SERVER_KEY` filled in by the page: the token shown once,
the hex of the server's `server.pub`.)

The marked blocks of this file and of edgeslot:README.md (Install) run as
they stand, by an ordinary user with sudo, on a fresh Debian 12 VM:
scripts/vm_first_user.py changes only their variable lines (faz-36/01).

install.sh picks the architecture, checks every file against SHA256SUMS
and the runtime slot against the release signature, trusts the
repository keys the server names, installs the runtime and the agent
(each as a signed slot under `/var/lib/edgeslot/runtime`, so both update
themselves),
runs a first round (which enrolls the device) and sets up both services:
systemd with `Delegate=yes` for edgeslotd (cgroup v2 plugin limits),
OpenRC, or a printed command. The enrollment token is written to
`/etc/edgeslot/agent.env` (mode 600; systemd `EnvironmentFile`, OpenRC
`/etc/conf.d/edgeslot-agent`), never into the unit. `--prefix DIR`
installs into a folder (for images): the units are written, not enabled.
The release key comes with the release files (trust on first use); check
its fingerprint against a second source.

## Releases

`serve --repo <url|folder|oci://registry/ns> --trust <dir>` makes the server
read the same signed repository index the devices read, every
`--repo-every` seconds (default 30), verifying its signature with the keys
in `--trust` (default `/etc/edgeslot/trusted`). A bad or missing index keeps
the last good one and shows the error. Demo mode without `--repo` builds a
small signed repository of its own (`<data>/demo-repo`).

## Rollouts

A rollout moves one package version through the devices a label
selector picks (`{"site": "izmir"}`; empty: all), in waves: `canary`
devices first (those labelled `ring=canary` lead), then each cumulative
percentage in `steps` (default 25, 50, 100). A device takes part by the
version being pinned for it; the agent installs it, `edgeslotd run`
health-checks it and rolls it back on the device if it fails.

| Field | Default | Meaning |
| --- | --- | --- |
| `soak` | 60 | seconds the version must run before the device counts as healthy; a heartbeat sent after them has to confirm it |
| `max_restarts` | 0 | restarts allowed during the soak |
| `max_failures` | 1 | failed devices that halt the rollout |
| `timeout` | 600 | seconds to install; an online device has failed then, and so has one that got the new pin in a heartbeat answer and went silent; one offline since before is skipped |
| `deadline` | timeout + 3 × soak + 600 | seconds after its update by which a device must be healthy; past it the device is `timed_out`, a failure (one kept on trial forever, one silent since the update, ...); an online device that runs it and only has its next heartbeat to send is waited for. A pause does not count |
| `ignore_windows` | false | pin devices outside their maintenance window too (an urgent fix); admins only (403 otherwise) |
| `window_wait` | 0 | seconds a device may wait for its maintenance window; past it the device is `skipped` (not a failure, event `rollout.window_skipped`) and the wave goes on; 0: it waits as long as it takes |

A device fails when it reports the version among its rolled-back ones, or
the plugin is `failed`/`backoff` on it, or restarts more than allowed, or
does not install in time (while online, or silent since it was sent the
update), or is not healthy by the deadline
(`timed_out`). A wave is finished when each of its
devices is healthy, skipped, failed or timed out; then the next one starts. When the
failures reach `max_failures` the rollout halts and every device it
touched is pinned back to the version it ran before (`rolled_back`). When
the last wave finishes the rollout is `done`: its devices keep the pin to
the new version, and failed ones are pinned back. One active rollout per
package. The server cannot tell an update that cuts devices off from a site
that lost its network in the middle of a wave: both count as failures.
Raise `max_failures` where links are unreliable.
Events: `rollout.create`, `rollout.wave`,
`rollout.device_failed`, `rollout.halted`, `rollout.done`,
`rollout.pause|resume|abort|rollback`.

With `serve --require-approval` (faz-26/03, four eyes) a new rollout is
`proposed`: nothing is pinned until an admin other than the one who made
it approves (`approved_by`, `approved`); the proposer may withdraw it and
any admin may reject it (it ends `aborted`, with the reason). An admin's
own rollout needs another admin too, and so does an urgent one
(`ignore_windows`). Approval reads again what the targets run and are
pinned to, for a rollback. A proposal counts as the package's active
rollout. Pause, abort and rollback need no approval: they only stop
things. The panel shows the policy (`require_approval` in `/info`):
"Propose rollout", and Approve / Reject / Withdraw on the rollout. Events
`rollout.approve`, `rollout.reject`; `/metrics` counts
`edgeslot_fleet_rollouts{state="proposed"}`.

The runtime (`edgeslotd`) and the agent (`edgeslot`) roll out the same
way (faz-23/02), to the devices that report them as slots (installed with
`--runtime-root`, as install.sh does; others are left out, and a selector
with none is refused). The server waits for the device's own check first:
a new runtime or agent is on trial until the device kept it (`update` `ok`
for that version in the heartbeat's `runtime`), and only then the soak
starts. One the device rolled back fails the device, as for a plugin.

| Method and path | Answer |
| --- | --- |
| `POST /api/v1/rollouts/preview` `{"package","selector","canary","steps"}` | matching devices, wave sizes, their current versions |
| `POST /api/v1/rollouts` `{"package","version","selector","canary","steps","soak","max_restarts","max_failures","timeout","deadline"}` | 201 the rollout; 400 unknown version (with `--repo`) or no devices; 409 another active rollout of the package |
| `GET /api/v1/rollouts` | newest first, with counts per device state; past 100 the oldest ended one is removed (the event log keeps what it did) |
| `GET /api/v1/rollouts/<id>` | with every target: wave, state, previous version, detail, name |
| `POST /api/v1/rollouts/<id>/pause\|resume\|abort\|rollback` | the rollout; 409 when the state does not allow it |
| `POST /api/v1/rollouts/<id>/approve\|reject` `{"note"}` | a proposed rollout (`serve --require-approval`); approve: an admin other than its proposer (403 `own_proposal`), reject: any admin or the proposer (withdraw); 409 when it is not proposed |

### Maintenance windows

On an industrial site an update may only happen at agreed times (faz-24/04).
A window is a label selector, weekly ranges and a fixed UTC offset (no time
zone database: no daylight saving; change the offset if the site does).
A device that no window selects is always open; one that some windows select
is open while any of them is. Outside its window:

- a rollout does not pin it: the target stays pending with the detail
  "waiting for its maintenance window" (count `waiting_window`, panel
  "Waiting for window"); it is not a failure, its install timeout has not
  started, and its wave waits for it. Event `rollout.waiting` once per device.
  A rollout with `ignore_windows` (admin) pins at once; one with
  `window_wait` skips a device whose window has not opened in time.
- a new configuration revision is listed in the heartbeat answer without
  its content, so the agent keeps the file it has; inside the window the
  content follows as usual. The set shows such a device as
  `waiting_window` (counts and device list).

`GET /api/v1/devices/<id>` carries `windows` (each that selects it:
`id`, `name`, `open`, `opens_in`) and `window_open`; the panel's device
page says when held updates can go.

Pins set by hand, channels and remote actions are not held: they are an
operator's explicit choice. A range whose end is not after its start runs
past midnight and belongs to the day it starts (`fri 22:00–04:00` is open on
Saturday 03:00, not on Friday 03:00). Creating or deleting a window needs
an admin; events `window.create`, `window.delete`. Windows are a record kind
(`windows/`), in backups like the others.

| Method and path | Answer |
| --- | --- |
| `GET /api/v1/windows` | each window with `open` now, `opens_in` (seconds, within a week) and the number of devices it selects |
| `POST /api/v1/windows` `{"name","selector","offset":"+03:00","slots":[{"days":["mon","tue"],"start":"22:00","end":"04:00"}]}` | 201 the window; 400 with the reason (days `mon`…`sun` or 0–6, times `HH:MM`, `24:00` as an end, offset −12:00…+14:00) |
| `DELETE /api/v1/windows/<id>` | 204 |

## Concepts

| Name | Meaning |
| --- | --- |
| operator | a person or script with an API token (`esf_` + 64 hex digits; only its SHA-256 is stored) |
| device | one board running `edgeslotd` and `edgeslot agent`, known by its Ed25519 public key |
| enrollment token | made by an operator; lets devices join, with an expiry, a use count and labels |
| label | `key=value` on a device; groups for rollouts and configuration are label selectors |
| release | a package version in a repository channel (the existing pull model) |
| rollout | a release moving through device groups in waves, halted automatically on failures (Faz 19) |
| config | a versioned, signed set of plugin settings for a group (Faz 19) |
| event | an append-only record: who did what, to which device, when |

## State

`--data DIR` holds one JSON file per record (`tokens/`, later `devices/`,
`enroll/`, ...) written atomically (temporary file, fsync, rename), and
`events.jsonl`, append-only; the newest 5000 events stay in memory. Past
8 MiB the log rotates to `events.1.jsonl` (older ones move up; four are
kept), and exports read every one of them.
An answer to a change means it survives a power cut (faz-39/00, 40/02):
the change and the event about it are fsynced first, as described below,
and nobody else waits for that: with a disk whose every fsync takes 200 ms
the longest heartbeat was 17 to 39 ms (0.4 to 27 s before; 10 000 devices,
x86, `scripts/slow_fsync.py`; board: not measured). An event of
nobody's doing (a device went offline) reaches the disk within about half a minute;
after a cut the log's end may be half written, and the server moves that
end to `events.cut-<time>.jsonl`, notes it as `log.repaired` and goes on
with a chain that verifies. `serve` holds a lock on
`DIR/serve.lock`: one server a folder. `admin token` and `admin user` take
it too; while a server runs they leave the change in `DIR/inbox/`, the
server makes it within a second like any other change, and the command
waits for that (15 s at most, then it says that nothing was changed). A
password set this way signs the user out everywhere.

**Changes** (faz-39/02, 40/02). A change is first written to the end of a
file in `batches/`: a line for a record, a removal, a rollout's changed
targets or one change to many devices (labels of a selection or an import,
a rollout's wave and its rollback, a bulk action). Changes made at the
same time share the file and its fsync. The records' own files are written
after the answer, one by one and without holding heartbeats back, and the
file in `batches/` is removed when the last one is. After a crash the
server makes the changes from it again, in order, so a change to many is
on every device or on none. The folders of a running server may therefore
be a moment behind: a copy made by hand needs `batches/` too (backups have
the records as they are). A server from before this (0.1.0) would drop
them, so the folder is data format 3 and such a server refuses it (see
"Upgrading": the way back is the backup taken at the upgrade). While a
request waits for the disk it does not count as one of the
`--workers`. An outage takes devices offline and opens alerts in parts. On x86,
10 000 devices: the longest heartbeat meanwhile was 4 to 11 s before and
is under 0.1 s (`scripts/many_records.py`; board: not measured).

**Out of reach** (faz-41/01). A device whose network is gone for days runs
on and is back by itself within a round: the newest configuration and
version left for it arrive, field data goes on (what it measured meanwhile
is not kept), an action older than ten minutes has expired and is not
carried out, and a rollout made meanwhile counts it as skipped (offline).
One alert stands for the whole time. 20 % of packets lost only slows it
down (`scripts/long_outage.py`, x86; board: not measured).

**A full disk** (faz-39/01). The server keeps running, starts, answers
heartbeats and shows everything. A change it cannot write is refused with
500 `store` and is not made; 500 `not_durable` means it is made but not
safely on disk (a removal whose event has no room). Operators can still
sign in. Events that do not fit wait in memory in their order (10 000;
beyond that they are counted in a `log.missed` event), so the chain has
no gap, and what the server notices by itself (an alert, a rollout's next
step) waits there too; both are written within a second or so of there
being space. A server stopped before that loses them, never what it
confirmed. While events wait, the log is not exported or anchored.
`/readyz` answers 503. A built-in alert (`disk.low`, no rule needed)
opens when less than a tenth of the disk (at most 1 GB) is free, is
raised when less than a thirtieth (at most 200 MB) is, and goes where the
certificate's does; the Alerts page, `/api/v1/info` (`disk`) and
`/metrics` show the free space.

**No inodes, or read-only** (faz-40/01). Both are treated as a full disk,
by the server and on a device; `disk.low` counts inodes as well (a tenth,
at most 50 000; a thirtieth, at most 5000) and opens at once when the disk
is read-only, as the kernel makes it after an error in the file system. A
running server goes on answering; started on such a disk it says so and
ends: check the disk (`fsck`), mount it again, start it. On a device the
plugin runs on and starts, without its log; the agent keeps reporting; the
update comes once the disk is well. `scripts/bad_disk.py` tests all four.
`scripts/disk_full.py` tests both sides on small real disks.

`scripts/net_faults.py` (faz-40/00) puts a bad network and wrong clocks
between a real agent and the server, and has 1000 and 5000 devices return
at once after an outage.

What the server keeps in memory is bounded and full after a day of samples
a device: `scripts/long_run.py` (faz-39/03) runs a fleet of 1000 on a clock
30 times as fast, a server whose clock jumps through two years of months,
and a real device beside them, and fails when memory, open files or threads
still grow after that.

Every event line carries `prev`, the SHA-256 of the line before it
(faz-26/04). `GET /api/v1/events/export` (admin; the Activity page's
"Signed log") gives the whole log as written and a last line
`{"export": {"count", "last", "time", "server_key", "signature"}}` signed
by the server key over `edgeslot fleet events v1\n` +
`count\nlast\ntime`. Check it anywhere:

```
edgeslot verify-events edgeslot-fleet-events-<time>.jsonl --server-key <hex of server.pub>
```

A changed, removed or inserted line, or a cut end, fails it (see
docs/SECURITY.md for what it does not cover). The export is read under
the store lock: up to 40 MiB of log, a rare admin action.

Anchors (faz-27/04): `serve --audit-anchor-every <s> [--audit-anchor-url
<webhook>]...` signs the log's head the same way every `<s>` seconds
(minimum 10) when something was logged since the last one: one line
`{"anchor": {"count", "last", "time", "server_key", "signature"}}` on
stdout and a webhook message `{"text", "anchor"}` through the alert queue
(same retries, same address checks, Slack/Teams formats; event
`audit.anchor`). The count is kept in memory, the log is not read. Keep
the anchors outside the server (a log collector, a chat channel), then:

```
edgeslot verify-events export.jsonl --server-key <hex> --anchor a1.json --anchor a2.json
```

An anchor file is that line, or an earlier export. Each must be signed by
the key and its line must still be in the export, no later than its place
then; an anchor older than every kept line is reported rotated out, and at
least one anchor must be checked.

Seeing it work (faz-28/04): `/api/v1/info` has `audit_anchor` (`every`,
`last_time`, `failed`; for an admin also `last_count`, `last_head`,
`targets`, `sent`), the Activity page shows it in an "Audit trail" box
(and an "Audit" filter), and `/metrics` has
`edgeslot_fleet_audit_anchor_last_time_seconds` and
`edgeslot_fleet_audit_anchor_failed`. An anchor given up after every
attempt opens a built-in alert (`audit.anchor_failed`, no rule needed,
shown on the Alerts page; not sent to a webhook: that is what failed); the
next anchor that arrives resolves it.

Audit report (faz-29/04): `GET /api/v1/audit/report?from=&to=` (admin;
Unix seconds, default the whole kept log; `format=csv` for CSV; the
Activity page's "Audit report", its period the time filter) reads the
log and pairs each four-eyes proposal (rollout, configuration revision,
bulk action) with its decision: kind, id, subject, proposer, approver or
rejecter, `approved`/`rejected`/`withdrawn`/`pending`, wait in seconds. A
proposal made or decided in the period counts. `summary` has the counts,
median and longest wait, `four_eyes_violations` (approved by its own
proposer: the server refuses it, so 0 unless the log says otherwise),
failed sign-ins (`session.failed`) and refused requests
(`access.denied`); `anchor` the anchoring state; `head` the log's head
taken before reading, signed like an export (`{"export": {...}}`). Saved
as a file, the report is an anchor: `edgeslot verify-events EXPORT
--anchor report.json` shows that a later export still holds every line it
counted. Each report is logged (`audit.report`), after its head. The CSV
puts the period, the head and the counts in `#` lines before the rows.

### Backup and restore

```
EDGESLOT_FLEET_TOKEN=esf_... edgeslot-fleet admin backup -o fleet.tar --url http://127.0.0.1:8640
edgeslot-fleet admin backup -o fleet.tar --data DIR        # a stopped server
edgeslot-fleet admin backup -o fleet.tar --url ... --no-history   # without history.bin
edgeslot-fleet admin restore fleet.tar --data NEWDIR       # empty or missing
```

A backup is taken by the running server (`GET /api/v1/backup`, admin
only): one hold of its lock writes every table but the devices and fixes
the event logs' lengths, then the devices follow 256 a hold (faz-30/05),
so each device is whole and as of its own chunk: one enrolled during the
backup is in the next one. Devices appear with their latest heartbeat
even when their file was not rewritten yet. `--data` reads a folder directly and refuses one a server
is running on. The file (mode 0600) is a plain archive: `BACKUP.json`
(format, server version, time, record counts), `records/<kind>.json` (each
kind's records by id), the event logs, `server.key` and `server.pub`,
`history.bin` (below; a fresh snapshot from a running server, the file and
its journal `history.log` from a stopped one; left out with
`--no-history`), then `SHA256SUMS`
over everything. It holds the server key (devices trust
configuration it signs) and token hashes: keep it like the data folder.
Restore checks every sum and refuses a newer format or a backup of a
newer edgeslot-fleet before writing anything, then writes the folder and
opens it to compare the counts. Devices keep their keys and ids: they
report to the restored server without enrolling again (at the same URL,
or after their `--fleet` is changed).

### History file

Device metrics, field data history and the fleet history chart live in
memory. A snapshot of them is `<data>/history.bin`: `ESFHIST1`, a format
number, the payload's length, the payload (little-endian rings) and its
SHA-256. Format 3 (faz-32/02) adds the daily availability counts after the
fleet samples: per UTC day and per value of `--history-by` (and the whole
fleet) the device-seconds counted, online and with a problem, the seconds
measured and the devices that went offline; 400 days kept, about 1.07 MB
for 64 sites (+6–9 ms a snapshot, a journal record carries the last two
days, 2.7 KB; `cargo run -p edgeslot-fleet --release --example daily_size`,
x86). A sample counts for the time since the one before, at most 60 s:
hours the server was down are not counted as offline but lower
`measured`. Formats 1 and 2 are still read. Every 5 minutes (`serve --history-every SECS`; 0: only when
stopping) the server appends to `<data>/history.log` only what changed
since its last write, a record sealed the same way (`ESFJRNL1`); it takes
a new snapshot, which empties the journal, when the journal passes half
the snapshot (and 1 MB) and when it gets SIGTERM or SIGINT. The next start
reads the snapshot, then replays the journal up to its first damaged
record (a write cut short), keeping the history of devices still
enrolled. Format 5 (faz-35/02, data format 2) journals only what changed
in the devices' own days: per day the most common change once and the
devices that changed otherwise; each record names the snapshot it
follows (the first 8 bytes of its checksum) and its place after it, so
a record is never applied twice, nor over a newer snapshot after a stop
between writing the snapshot and emptying the journal (such records are
skipped and the start line says so). Format 4 records are still read. A
damaged or foreign snapshot is logged ("starting without
history") and the server starts empty. A server killed without a signal
loses at most the last interval. The rings are copied 32 devices at a
time under the lock and encoded after it is let go (faz-27/01), so a
heartbeat waits for the history well under a millisecond (0.24 ms per
hold, 10 000 devices, x86).

With every ring full, 10 000 devices with 8 keys: a snapshot is 198 MB
(1.3 s to write), a journal record 5.7 MB (95 ms), reading both 1.3 s;
the 5-minute writes add up to about 4.8 GB a day instead of 57 GB, and
the longest lock hold is 4.3 ms instead of 163 ms (x86,
`results/2026-12-10-fleet-history-journal.json`). Under load
(`scripts/history_load.py`: a day of history for 10 000 devices, 10 000
more sending signed heartbeats every 30 s, one 4-CPU x86 machine shared
with the load generator), heartbeat p99 was 1.9 ms with no history write
and 26.3 ms with a write every 10 s, 30 times the default (p50 0.47 ms
both, longest lock hold 9 ms, one 294 MB snapshot in 2.7 s among them;
`results/2026-12-11-fleet-history-load.json`).

The writer thread runs under SCHED_IDLE (faz-26/01): it takes only CPU
time nothing else wants, and goes back to the normal policy for the save
at shutdown (an unprivileged server may not be allowed to; that save then
runs idle). Trials separated the cause: without fsync or without writing
at all (encoding only) p99 stayed 17–39 ms, nice 19 did not help, SCHED_IDLE
did. Same run, 180 s: p99 1.0 ms quiet, 24.6 ms with a write every 10 s at
normal priority, 10.9 ms idle (longest lock hold 9 ms, which is about what
a heartbeat still waits; `results/2026-12-11-fleet-history-load-2.json`,
x86, load generator on the same 4 CPUs). Trials:
`python3 scripts/history_load.py --trials normal,nice,nosync,dry`.

What was left was the lock (faz-27/01): an idle writer preempted while
holding it kept heartbeats waiting. With 32 devices a hold and only a
copy made under it, same run, 180 s: p99 1.43 ms quiet, 1.75 ms with a
write every 10 s (idle), 1.42 ms at normal priority; worst 42 ms instead
of 373 ms (`results/2026-12-11-fleet-history-load-3.json`, x86). Encoding
takes ~30 % longer (copies). The default 300 s was not measured
separately.

The snapshot is written to `history.tmp` as it is encoded (faz-28/01):
the checksum is taken on the way and the length goes into the header at
the end, so at most a chunk and 1 MiB of encoded bytes are in memory. A
device that leaves while it is written is written with nothing (a load
keeps only enrolled devices). Same file as before, byte for byte. Same
run, 10 000 devices: the server's peak while writing 569 MB = its memory
after, 19 MB over the run without writes (before: 1.13 GB, the whole file
and its sealed copy); the 294 MB snapshot takes 3.0 s instead of 2.4 s
(`results/2026-12-12-fleet-history-load-4.json`, x86).

A backup is written the same way (faz-29/01): under the lock, the
records and event logs go to an unlinked spool file in the data folder;
then the snapshot to another; both are streamed into the archive (sums
taken on the way), itself an unlinked file the answer is sent from. Same
run, 10 000 devices sending and 10 000 with history, a 310 MB backup
every 30 s: the server's peak 562 MB, 12 MB over the run without backups
(`results/2026-12-12-fleet-backup-rss.json`, x86). The data folder needs
room for about two backups while one is taken. Spooling the records in
one hold of the lock made the longest heartbeat answer 141 ms; written
a chunk of devices a hold (faz-30/05) it is 37.6 ms against 39.0 ms
without backups, p99 1.6 / 1.3 ms, the server 13 MB over the quiet run
(`results/2026-12-13-backup-chunks.json`, x86). An offline backup
(`--data`) checks and streams `history.bin` from its file. The audit
report and other reads of the event log open the files under the lock
and read them after it, decoding only lines that can match: 1 000 000
events in 190 ms, +6 MB, no wait for writers, where decoding every line
under the lock held it 356 ms (`examples/audit_scan.rs`, x86).

A heartbeat alone rewrites its device's file at most every 5 minutes (a
new version, a plugin problem or coming back online writes at once), so
after a server restart `last_seen` may be up to 5 minutes old until the
next heartbeat. That write happens just after the answer and without the
lock (faz-38/03): a crash in between leaves the older, whole record, and
the device's next heartbeat brings it up to date. What an operator or the
server itself decides (pins, labels, revocation, configuration, tokens) is
on disk before it is answered, and an older record never replaces a newer
one; a test kills the server amid both (`tests/serve.rs`), and
`scripts/power_cut.py` cuts the power of a VM with the server and a device
in it, on a disk that loses what was not flushed.
`edgeslot_fleet_records_waiting` and `edgeslot_fleet_record_write_errors`
show the queue and the writes that failed.

Loops over the whole fleet (samples, backups, the history snapshot) read
256 devices a hold and pause 0.2 ms between holds: without the pause a
waiting heartbeat could wait for the whole loop. The longest heartbeat
answer while a 310 MB backup is taken every 30 s, 10 000 devices sending
and 10 000 with history: 12-20 ms in three runs, 41-52 ms before
(`results/2026-12-23-record-after-lock.json`, x86; board: not measured).

### Scale

`python3 scripts/fleet_scale.py` measures one server (the shipped musl
binary) against `N` simulated devices: signed heartbeats over real HTTP,
one connection each, spread over the 30 s interval, with a panel asking
every 5 s for what an open panel shows (`--panel-full`: the whole device
list, as before faz-22/03); it reads the server's RSS,
CPU and disk writes from `/proc`. The load generator is
`crates/edgeslot-fleet/examples/fleet_load.rs`. Results:
`results/2026-12-09-fleet-scale.json` (x86 cloud VM, 4 CPUs, generator on
the same machine; not a board). No panel page loads the whole device
list: the device page asks for 100 rows at a time, sorted and filtered on
the server; the overview asks for the five devices that need attention;
selectors are counted on the server; events and alerts carry their
device's name. With 10 000 devices an open panel fetches about 32 KB per
5 s instead of 3 MB, and the heartbeat p99 is 7 ms instead of 22 ms
(`results/2026-12-09-fleet-panel.json`, x86).

### Monitoring the server

`GET /metrics` answers in the Prometheus text format (0.0.4) with a
bearer token of any role; `serve --metrics-listen 127.0.0.1:9640` also
serves `/metrics`, `/healthz` and `/readyz` without a token on a second
address meant for the local host or network (anything else is 404 there).
Metrics, all prefixed `edgeslot_fleet_`:

| Metric | What |
| --- | --- |
| `http_requests_total{class,code}` | requests answered; `class` is `device` (agent calls, enroll, install), `api`, `panel` or `other` (probes), `code` the status family (`2xx`...) |
| `http_request_duration_seconds{class}` | histogram, 1 ms to 2.5 s; a waiting agent counts until it is parked |
| `http_connections` | connections open and not being answered (keep-alive, a request arriving) |
| `waiting_agents` | agents waiting for work (long poll) |
| `devices{state}` | `online`, `offline`, `revoked` |
| `problem_devices` | devices with a failing plugin |
| `rollouts{state}` | `running`, `paused`, `done`, `rolled_back`, `aborted` |
| `alerts_open`, `webhooks_queued` | open alerts; notifications waiting to be sent |
| `pending_approvals{kind="rollout"\|"config"\|"bulk"}` | proposals waiting for an admin (faz-28/03) |
| `audit_anchor_last_time_seconds`, `audit_anchor_failed` | the last signed head taken (0: none since the start); deliveries given up (faz-28/04) |
| `tls_certificate_expiry_seconds` | when the certificate at an https `--public-url` ends (Unix time, 0: not read yet; absent without one; faz-38/01) |
| `resident_memory_bytes` | the server's RSS |
| `disk_free_bytes`, `disk_total_bytes` | the disk the data folder is on (faz-39/01) |
| `unwritten` | events and records only memory has because the disk is full |
| `last_backup_time_seconds` | the last `admin backup --url` (Unix time, 0: none on record) |
| `start_time_seconds`, `info{version}` | when it started; its version |

The request counters start at 0 with each start. `/metrics` reads the
state when asked: 14 ms median with 10 000 simulated devices (x86, demo
load on the same machine; not a board).

```yaml
# prometheus.yml
scrape_configs:
  - job_name: edgeslot-fleet
    scrape_interval: 30s
    metrics_path: /metrics
    authorization:
      credentials_file: /etc/prometheus/edgeslot-fleet.token  # a viewer token
    static_configs:
      - targets: ["fleet.example.com:8640"]
```

```yaml
# rules.yml
groups:
  - name: edgeslot-fleet
    rules:
      - alert: EdgeslotFleetManyDevicesOffline
        expr: edgeslot_fleet_devices{state="offline"} / ignoring(state) (edgeslot_fleet_devices{state="online"} + ignoring(state) edgeslot_fleet_devices{state="offline"}) > 0.2
        for: 10m
      - alert: EdgeslotFleetNoRecentBackup
        expr: time() - edgeslot_fleet_last_backup_time_seconds > 2 * 86400
        for: 1h
```

## Operator API

Every `/api/v1/*` request needs `Authorization: Bearer <token>` or the
panel's `esf_session` cookie. A change (anything but GET) made with the
cookie must also carry `X-Edgeslot-Panel: 1`, which a page on another site
cannot set (403 `csrf` otherwise). Answers are JSON;
errors are `{"error": {"code": "...", "message": "..."}}` with a matching
status. API answers carry `Cache-Control: no-store`.

| Method and path | Answer |
| --- | --- |
| `GET /healthz` | `ok` (no token) |
| `GET /readyz` | `ready`, or 503 when the data folder takes no write or its `serve.lock` is gone (no token) |
| `GET /metrics` | the server's own metrics in the Prometheus text format; any token or session (a viewer's will do) |
| `GET /api/v1/info` | name, version, `commit` (the release's, else `unknown`), `api` (1), time, started, uptime |
| `GET /api/v1/events?limit=N` | newest first, default 100, each with its device's `device_name`; filters `kind` (comma-separated prefixes such as `device.,config.update`), `device`, `actor`, `since`, `until` (Unix time), `q` (text in the message) |
| `GET /api/v1/events?format=csv\|json&...` | every matching event on disk (rotated logs too, at most 100 000), newest first, as a download; CSV columns `time,utc,kind,device,actor,message` (a value starting with `= + - @` gets a `'`) |
| `GET /api/v1/audit/report?from=&to=&format=csv` | admin: proposals paired with their decisions, counts, failed sign-ins, anchoring state and the signed head (faz-29/04) |
| `GET /api/v1/groups?by=<label>` | devices per value of the label (default `site`): devices, online, degraded, runtime versions, channels, plugins; the label keys in use |
| `GET /api/v1/events` | a bulk change is one `device.bulk` event: the list gives `device_count` (the ids stay in the log and the export: `devices` in JSON, space-separated in the CSV `device` column); `?device=ID` and a device's page find it by any of its devices; a scoped caller sees it when one of its devices is in it, counted and worded for its own devices only (`... on 3 of your device(s)`, no selector) (faz-31/04); an import's per-device changes are left out of the list (`change_count`, its own devices for a scoped caller), a device's page shows its own (`change`), the JSON and signed exports carry them all (faz-32/03) |
| `POST /api/v1/devices/bulk` `{"selector"\|"devices"\|"rows", "labels","remove_labels","channel"}` | changes every device the selector picks (`{}`: all), the listed ids, or each of `rows` (`[{"device": id or name, "labels"}]`, at most 10 000: the Groups page's CSV import) with its own labels; 200 `{"changed","devices","unknown"}`; an unchanged device is not written; one `device.bulk` event names every changed device in its `devices` field (faz-31/04; before: an event per device). An import's event also keeps, in `changes`, each device's changed label keys with their value before and after (`{id: {key: [before, after]}}`, null: not set), in the hash chain; a line holds at most 1 MiB, a larger import is written as several `device.bulk` events (`..., part 2 of 3`) (faz-32/03). A scoped caller: only its devices (others are `unknown`), a selector must hold its scope, and no label its scope names may be set or removed (403 `out_of_scope`) (faz-30/02) |
| `GET /api/v1/backup` | admin: the state as a backup archive (see Backup and restore); `?history=0` leaves `history.bin` out |
| `GET /api/v1/tokens` | id, name, role, scope, created, last_used, `expires` (0: never), `expired`, `rotated`, `previous_until` (never the token) |
| `POST /api/v1/tokens` `{"name","role","scope"?,"expires_in_days"?}` | 201 `{"id","name","role","scope","expires","token"}`: the token is shown once; role defaults to admin; `scope` (labels) only for operator and viewer tokens (400 `scoped_admin`); `expires_in_days` 1–3650, none: never (faz-30/03) |
| `POST /api/v1/tokens/<id>/rotate` `{"grace_hours"?,"expires_in_days"?}` | 200 with a new `token`, shown once; the old secret keeps working `grace_hours` (0–24, default 0); an expiring token gets its lifetime again from now unless `expires_in_days` says otherwise; event `token.rotate` |
| `DELETE /api/v1/tokens/<id>` | 204; a token cannot delete itself (409) |
| `POST /api/v1/session` `{"token"}` or `{"user","password","code"?}` | the panel's login: sets the `esf_session` cookie (HttpOnly, SameSite=Strict, 12 h; Secure behind HTTPS via `X-Forwarded-Proto`); a user with two-factor sign-in gets 403 `totp_required` without `code`, 401 `wrong_code` with a wrong or used one; 429 after 10 failed logins a minute from an address, 10 wrong passwords a minute for a user name from one address, 100 for a user name from all addresses, or 10 wrong two-factor codes a minute for a user name |
| `DELETE /api/v1/session` | clears the cookie and ends a user session |
| `GET /api/v1/users` | name, role, created, last_login, totp, recovery_left (admin) |
| `POST /api/v1/users` `{"name","role","password","scope"?}` | 201 (admin); name `[a-z0-9_-]{1,32}`, password 10-256 characters; `scope` not for admins |
| `PATCH /api/v1/users/<name>` `{"role"?,"password"?,"scope"?}` | 200 (admin); signs the user out; the last admin keeps the role (409); `{}` scope: the whole fleet |
| `DELETE /api/v1/users/<name>` | 204 (admin); not yourself, not the last admin (409) |
| `POST /api/v1/users/me/password` `{"old","new"}` | 204 for any signed-in user; signs out everywhere |
| `POST /api/v1/users/me/2fa` `{"password"}` | 200 `{secret, uri}`: a new TOTP secret (base32) and its `otpauth://` link, not on until confirmed; 409 already on |
| `POST /api/v1/users/me/2fa/confirm` `{"code"}` | 200 `{recovery_codes}` (ten, shown once): on; the user's other sessions end; 400 wrong code |
| `POST /api/v1/users/me/2fa/recovery` `{"code"}` | 200 `{recovery_codes}`: new ones, a current code needed |
| `POST /api/v1/users/me/2fa/disable` `{"password","code"}` | 204 off (a recovery code counts); 409 under `--require-2fa` |
| `GET /api/v1/users/me/sessions`, `GET /api/v1/users/<name>/sessions` (admin) | `{user, sessions: [{id, opened, last_used, expires, addr, via, agent, current}]}`, newest first; `current` marks the caller's own; 409 `no_sessions` for an API token (faz-31/03) |
| `DELETE /api/v1/users/me/sessions[/<id>]`, `DELETE /api/v1/users/<name>/sessions[/<id>]` (admin) | `{closed}`: one session, or all of them (own: all but the caller's); 404 unknown id |
| `DELETE /api/v1/users/<name>/2fa` | 204 (admin): off for that user (a lost phone); signs them out |
| `GET /api/v1/history?since=T` | fleet counts sampled every 30 s, last 24 h (kept in `history.bin`) |
| `GET /api/v1/history?group=V` | with `serve --history-by KEY`: the same counts of the devices whose label KEY is V (faz-30/01); a caller scoped to `KEY=V` alone gets this without asking |
| `GET /api/v1/sites` | with `serve --history-by KEY`: per value of KEY `{value, devices, online, offline, problems, online_share_24h, chart, worst}`; `chart` is 96 points of 15 min (null: no sample), `problems` counts online devices with a failed plugin, `worst` the 5 longest offline then failing; sorted by offline, problems, share; a caller scoped to `KEY=V` alone gets only V (faz-31/01) |
| `GET /api/v1/sites/report?month=YYYY-MM[&format=csv\|frozen][&site=V]` | with `--history-by KEY`: the month's report from the daily counts (faz-32/02): `sites` `[{value, online, problems, outages, offline_device_hours, device_hours, worst_day: {date, online}, days, measured}]` (percentages), `fleet` (the same for every device; null for a scoped caller), `months` with data, `from`/`to`; default the current month (UTC); 400 `bad_month`; a caller scoped to `KEY=V` gets V alone; CSV one row per site and `(all devices)`; a month that is over comes from its frozen copy (faz-33/02): `frozen` `{time, json_sha256, csv_sha256, intact}` (null while the month runs), the CSV of an unscoped caller is the frozen file as written; `format=frozen` the frozen JSON as written (403 for a scoped caller, 404 `not_frozen` while the month runs) |

A month is frozen once it is over (faz-33/02): five minutes into the next
month (UTC) the server's tick writes the month's report once, JSON and
CSV as served, as a record (`reports/sites-YYYY-MM.json` in the data
folder, in backups) and records both SHA-256 in the audit chain, event
`sites.report` ("2026-11: 4 site value(s), fleet online 93.55 %;
sites-2026-11.json sha256 …, sites-2026-11.csv sha256 …"). Later counts
do not move it; a restart does not freeze it again; frozen months stay
after the daily counts' 400 days. `intact` says whether the stored copy
still has the digests taken when it was frozen; the chain is the proof
for a customer: download the file, export the signed events, and compare:

    curl -s -H "Authorization: Bearer $TOKEN" -o sites-2026-11.csv \
      "$SERVER/api/v1/sites/report?month=2026-11&format=csv"
    sha256sum sites-2026-11.csv
    curl -s -H "Authorization: Bearer $TOKEN" -o events.jsonl "$SERVER/api/v1/events/export"
    edgeslot verify-events events.jsonl && grep '"sites.report"' events.jsonl

A site's devices (faz-33/03): with `site=V` the answer adds `site`
`{value, devices: [{id, name, online, offline_hours, outages,
longest_outage_min, days}], counted, from, kept_days}`: the 20 devices
now labelled V with the lowest online share in the month, from each
device's own last 35 UTC days (seconds counted and online, times it
went offline, the longest offline run; a run that began before counts
whole). They are kept in `history.bin` (format 4 and later; formats 1–3
still read) and are not part of the frozen copy. A caller scoped to another
value gets 404. Cost at 10 000 devices (x86, `cargo run -p
edgeslot-fleet --release --example device_days`): +3.4 MB memory,
history.bin +4.4 MB (+34 ms a snapshot), a journal record +310 KB in
format 4 and 2.5 KB in format 5 (below), a site's list 1.3 ms
(`results/2026-12-14-site-devices.json`,
`results/2026-12-18-journal-device-days.json`). The panel
opens them under a site's row of the monthly report.

Demo (`--demo --history-by site`, x86): the two backfilled months frozen
on start, both files matching the event, the chain intact
(`results/2026-12-14-sites-report-frozen.json`).
| `GET /api/v1/releases` | the repository (`serve --repo`): url, index serial, fetched/checked, error; per package its versions (channels, arches, size, `running` on n devices, `rolled_back` on n) |
| `POST /api/v1/releases/refresh` | reads the index now (409 without `--repo`) |
| `GET /api/v1/approvals` | proposals waiting for an admin, oldest first: `{kind, id, subject, by, since, selector, page}` (faz-28/03; the panel's "awaiting approval" badge and page) |
| `GET /api/v1/summary` | devices, online, offline, revoked, problem_devices, degraded (online with a failing plugin), plugins, plugins_online, top_labels (the 10 most used `{key, value, devices}`), versions (runtime), agents (agent versions, `""` from agents before faz-23/01), trusted_keys (devices per release key id, `""`: agents that do not report them), key_errors (devices that could not apply the repository's key list), arches, alerts_open, approvals_pending, `last_24h` (rollouts, completed, rolled_back, config_changes, config_rollbacks, alerts) |
| `GET /api/v1/devices?q=&state=&label=k=v&selector=&runtime=&agent=&trusts=&lacks=&sort=&offset=&limit=&counts=1` | `{devices, total, counts?}`. `runtime`, `agent`: that version exactly. `trusts`, `lacks`: a release key id the device's last heartbeat lists, or does not. `q`: name or id contains it, or `key=value` matches a label (case-insensitive). `selector`: `k=v,k2=v2`, every label exactly. `state`: `online`, `offline`, `revoked`, `problem` (a failing plugin), `healthy`, `degraded` (online with a failing plugin), `attention` (degraded or offline), `active` (not revoked); none: all. `sort`: `status` (degraded, offline, healthy, revoked, then name) or `name`; none: by id. Then `offset`/`limit` (default: all); `total` counts the matches. `counts=1` adds `{active, healthy, degraded, offline, revoked}` for the same `q`/`selector`/`label` before `state` |
| `GET /api/v1/device-names` | `{names: {id: name}}` for pickers (about 40 bytes a device) |
| `GET /api/v1/devices/<id>` | one device with its last heartbeat (`status`); lists also carry `mem_trend` (memory of the last hour, one value a minute) |
| `GET /api/v1/devices/<id>/preview?plugin=&key=&span=1h\|6h\|24h` | `{step, span, plugin, key, points:[{time, value}]}`: a preview number every 300 s (default 24 h); the device's `preview_history` lists the `[plugin, key]` pairs kept; `&format=csv`: the last 24 h as `time,utc,value` |
| `GET /api/v1/devices/<id>/metrics?span=1h\|6h\|24h` | `{step, span, points:[{time, mem_kb, restarts, running, problems}]}`: 60 s points up to 6 h, 300 s points for 24 h; `restarts` counts the interval's plugin restarts; server memory, kept in `history.bin` over a restart (16 bytes a point, ~10 KB a device) |
| `GET /api/v1/devices/<id>/events` | that device's events, newest first |
| `PATCH /api/v1/devices/<id>` `{"name","labels","channel","pins"}` | the changed device; any field may be left out |
| `POST /api/v1/devices/<id>/revoke` | 204; the device's requests get 403 from now on |
| `DELETE /api/v1/devices/<id>` | 204; forgets it (it can enroll again with a valid token) |
| `GET /api/v1/enroll-tokens` | id, name, labels, created, created_by, expires, uses_left, used |
| `POST /api/v1/enroll-tokens` `{"name","labels","expires_in","uses"}` | 201 `{"id","name","token"}` (`ese_...`, shown once) |
| `DELETE /api/v1/enroll-tokens/<id>` | 204 |

Labels: keys and values of 1–63 characters from `a-z A-Z 0-9 . _ - /`.

### Users and roles

Each operator signs in with a user name and password
(`edgeslot-fleet admin user NAME --role admin` reads it from stdin; then
the panel's "Users & access" page). Passwords are stored as
PBKDF2-HMAC-SHA256 (600 000 rounds, 16-byte salt; a hash from before with
fewer is renewed at the next sign-in); user sessions live in
memory, so a restart signs everybody out. API tokens stay for scripts and
carry a role too (tokens made before roles are admin tokens).

Sessions (faz-31/03): each user session records when it was opened and
last used (to 30 s), the client address, the browser and how it was
opened (password, password + code, recovery code, single sign-on). Your
account page lists your own sessions with "Sign out everywhere else"; on
"Users & access" an admin sees each user's count of open sessions, opens
the list and closes one or all of them (`session.close` in the log). A
closed session's cookie is refused at its next request. Changing a user's
role or scope, resetting their second factor or password, and deleting
them all close their sessions at once; every request also reads the
role and scope from the user record, so nothing old is kept. A session
lasts 12 h; single sign-on ones `--oidc-session-hours` (1–168, default
12), and when one ends the panel goes back to the provider by itself
(once a minute at most), so a person the provider no longer maps is out
within that time.

| Role | May |
| --- | --- |
| viewer | every `GET` except users and tokens |
| operator | also every change: devices, groups, rollouts, configuration, enrollment tokens |
| admin | also users and API tokens |

Two-factor sign-in (faz-23/03): a user turns it on in the panel's
account page with any TOTP authenticator app (RFC 6238: SHA-1, 6 digits,
30 s, one step of drift each way), scanning the QR code the page draws
from the `otpauth://` link (web/qr.js: byte mode, level M, versions 1–10,
SVG, no dependency; `node scripts/qr_test.js`) or typing the setup key; a code signs in once (replays are
refused) and ten recovery codes, kept as SHA-256, sign in once each.
`serve --require-2fa` lets a user without it reach only `GET /info` and
`users/me/...` (403 `2fa_required` elsewhere), so the panel shows only the
setup; API tokens are not affected. An admin turns it off for a user in
"Users & access"; with no admin left, `admin user NAME --reset-2fa` on
the server (a password set there otherwise keeps it). Events: `user.2fa`.

Scopes (faz-29/03): an operator or viewer, user or API token, can be
limited to the devices whose labels hold every pair of a scope, as a site
team that runs only its own gateways (`admin user NAME --role operator
--scope site=izmir`, `admin token --scope ...`, or `scope` in the users
and tokens API, or the Scope field in "Users & access"). Admins are never
scoped. A scoped caller sees only those devices (list, names, summary,
groups; another one answers 404), and only the rollouts, configuration
sets, bulk actions, approvals, alert rules and maintenance windows whose
selector holds its scope, and the alerts of its devices; a new one, a
rollout preview or a bulk action must hold it too (403 `out_of_scope`
otherwise). The activity log shows the events of its devices and its own
actions; export (`format`) and enrollment stay closed (403
`out_of_scope`), as does any route not made scope-aware. The fleet
history is closed too, unless the server counts it by the one label the
scope names (`serve --history-by site` and a scope `site=izmir`): then
`GET /history` is that site's curve (faz-30/01). With `--history-by`
every sample also counts devices per value of the label: at most 64
values, the smallest beyond 63 summed as `(other)`; x86, 10 000 devices
over 64 sites: 0.3 ms a sample, a day of it ~6 MB of memory and ~3.9 MB
in `history.bin` (format 2 and later; older files are still read). The panel
hides those pages and shows the scope under the account name. `GET /info`
shows the caller's
`scope`; scope changes are logged in `user.update`.

Token lifetime (faz-30/03): a token can expire (`expires_in_days`, or
`admin token --expires-days N`; the panel offers 30, 90 (default) or 365
days, or never). An expired token answers 401 `token_expired`, a rotated
secret past its grace 401 `token_rotated`; the expiry is logged once
(`token.expired`). From its last week on a token opens a built-in alert
(`token.expiring`, no rule needed, on the Alerts page, not sent to a
webhook) that closes when it is rotated, extended or deleted. Rotating
("Rotate" in "Users & access") gives a new secret and can keep the old
one working up to 24 hours, so scripts switch without a gap.

A refused request answers 403 `forbidden` and logs `access.denied`;
failed logins log `session.failed`. Behind a reverse proxy on the same
machine the limit counts the last `X-Forwarded-For` address.

### Single sign-on (OpenID Connect)

The panel can sign people in through the organisation's identity
provider (Azure AD / Entra ID, Google, Keycloak, Okta: any OpenID Connect
provider that signs ID tokens with RS256):

    edgeslot-fleet serve --public-url https://fleet.example \
      --oidc-issuer https://login.example/tenant/v2.0 --oidc-client-id <id> \
      --oidc-secret-file /etc/edgeslot/oidc-secret --oidc-map /etc/edgeslot/oidc-map.json \
      [--oidc-label "Corp SSO"] [--oidc-session-hours 2]

Register `<public-url>/api/v1/oidc/callback` as the redirect URI. The map
says which claim of the ID token grants what; the first rule that matches
wins, and a person no rule matches cannot sign in:

    {"claim": "groups", "rules": [
      {"value": "fleet-admins", "role": "admin"},
      {"value": "izmir-ops", "role": "operator", "scope": {"site": "izmir"}}],
     "name_claim": "preferred_username"}

The sign-in page shows "Sign in with <label>" next to the password form;
local users and API tokens keep working. The flow is the authorization
code flow with PKCE (S256), `state` and `nonce`; the server checks the ID
token's signature against the provider's keys (`jwks_uri`, cached, fetched
again for an unknown key id at most once a minute) and its `iss`, `aud`
(`azp` when there are several), `exp`, `iat` (60 s of clock skew) and
`nonce`. The user name comes from `name_claim`, else `preferred_username`,
else the part of `email` before the @ (lower case, other characters as
`-`). The user is kept as a local record marked SSO: it has no password
(password sign-in and password resets are refused), the provider owns the
second factor (`--require-2fa` does not apply), and its role and scope
are set again from the map at every sign-in, so change them in the
provider, not in the panel. A local user of the same name is never taken
over. Every sign-in, refusal and role change is in the activity log
(`session.login`, `session.failed`, `user.create`, `user.update`).
`GET /api/v1/sso` (no sign-in) says whether the button is shown.
For tests and demos, `python3 scripts/mock_idp.py` is a fake provider
signed with the public test key: never point a real server at it.

### Alerts

A rule watches one condition on the devices its label selector picks and
opens an alert once the condition has held for `minutes`:

| Kind | Condition |
| --- | --- |
| `device.offline` | no heartbeat (since the last one; default 5 min) |
| `device.disk` | less than `percent` (1–90, default 10) of the disk the plugins are on, or of its inodes, is free, or it is read-only; by the last heartbeat, also of a device gone offline since (faz-40/01) |
| `device.memory` | less than `percent` (default 10) of the memory is free (`MemAvailable`) |
| `plugin.problem` | a plugin `failed` or in `backoff` on an online device |
| `rollout.halted` | health checks halted and rolled back a rollout (24 h, or until a newer rollout of the package) |
| `config.failed` | a device refused the current revision of a configuration |
| `config.halted` | a configuration rolled out in waves halted (a device refused it or its plugin crashed) |
| `approval.pending` | a proposal (rollout, configuration revision, bulk action) waits for a second admin (`serve --require-approval`; the selector must be among the proposal's own; resolves as soon as it is decided; faz-28/03) |
| `sites.report` | not an alert: each frozen monthly site report goes to the rule's webhooks once (`{text, message, url, state: "report", report, json_sha256, csv_sha256}`); a selector of one value of the `--history-by` label sends that value's row alone, any other selector is refused (400 `bad_selector`; 400 `no_groups` without `--history-by`); faz-33/02 |

A `device.disk` or `device.memory` alert ends a tenth above its mark, so
that it does not flap. The device needs an agent newer than 0.1.0 for
inodes and read-only; free space and memory 0.1.0 sends too.

An alert resolves after its condition has been gone for 2 minutes (one
page for a flapping device; `approval.pending` at once). Opening and resolving each POST to the
rule's webhooks. A target may name its format with a prefix
(`slack:https://…`, `teams:https://…`, `generic:https://…`); without one,
`hooks.slack.com` is Slack, `outlook.office.com`, `*.webhook.office.com`,
`*.logic.azure.com` and `*.powerplatform.com` are Teams, anything else is
generic JSON `{"text","message","state":"open|resolved","rule","alert","url"}`.
Slack gets `{"text"}` with an "Open in Edgeslot" link; Teams gets an
Adaptive Card 1.4 (FIRING/RESOLVED title, message, kind and subject facts,
an Open button). `url` points at the device, rollout or configuration in
the panel when the server runs with `--public-url https://…` (also in
`GET /api/v1/info` as `public_url`); without it messages carry no link.
A resolved message says what came back ("… is back online (alert open
12 min)"). Not yet tried against the real Slack/Teams services. https goes through the
system `curl` like package downloads. A failed post is retried after 5,
10 and 20 s, then given up; `alert.sent` / `alert.failed` record each.
"Silence" (`POST /alerts/<id>/ack`) stops further posts until the alert
resolves. A rule without webhooks shows in the panel only. Viewers see
only the scheme and host of a webhook URL. A target that resolves to
this machine (loopback), a link-local address (cloud metadata,
169.254.169.254) or a multicast one is refused, when the rule is saved
and again before each post; private networks are allowed. The post goes
to the address that check passed, not to whatever the name answers a
moment later (DNS rebinding); https still checks the certificate against
the name. A receiver on the server's own machine needs
`serve --allow-local-webhooks`.

| Route | |
| --- | --- |
| `GET /api/v1/alerts` | `open`, the last 100 `closed` (each with `device_name`), `rules` (with `open` counts) |
| `POST /api/v1/alert-rules` `{"name","kind","minutes","selector","targets"}` | 201 (operator) |
| `PATCH /api/v1/alert-rules/<id>` `{"enabled"}` | 200 (operator) |
| `DELETE /api/v1/alert-rules/<id>` | 204; its open alerts close quietly |
| `POST /api/v1/alert-rules/<id>/test` | 202: a test message to each webhook |
| `POST /api/v1/alerts/<id>/ack` | 200: silenced, by whom |

### Remote actions

`POST /api/v1/devices/<id>/actions` `{"action":"restart-plugin","plugin"}`
(operator) queues a restart: 201 the action; 404 no such device or plugin
not installed on it; 409 a restart of that plugin is already on its way or
the device is revoked; 400 another action. `GET .../actions` lists the
last 20 (`state`: `queued`, `sent`, `done`, `failed`, or `expired` after
10 minutes). The heartbeat answer carries the open ones
(`"actions":[{"id","action","plugin"}]`), so a request reaches the device
with its next heartbeat, at once when it waits at the server (below). The agent writes the slot's `restart.stamp`
(the action id); edgeslotd restarts that plugin when the stamp changes,
whatever its state (crash-looping or given up included), and the agent
waits up to 15 s for another pid in `run.json`, then reports, signed:
`POST /api/v1/devices/<id>/actions/result`
`{"results":[{"id","state":"done"|"failed","result"}]}`. Results are kept in
`<cache>/fleet-actions.json` (the last 50), so a lost report is sent again
and never restarts twice. Events: `action.request`, `action.done`,
`action.failed`. Only the plugin's process restarts; nothing is written to
field devices.

Bulk actions (faz-28/02): `POST /api/v1/actions`
`{"action":"restart-plugin","plugin","selector":{label: value},"note"}`
(operator) picks the devices the selector names (none: all) that are not
revoked and have the plugin, at most 20 000: 201 the bulk action (`id`
`b...`, `targets`); 404 `no_device` when none. It makes one action a
device at once (state `sent`), skipping one with a restart of that plugin
already on its way (`skipped`); the actions carry `bulk`. With `serve
--require-approval` it is `proposed` and asks no device until an admin
other than its proposer approves (`POST /api/v1/actions/<id>/approve|reject`
`{"note"}`, the rules of rollouts and configs; reject by the proposer is a
withdrawal, state `rejected`). Devices are picked when it is made and
checked again when it goes out. `GET /api/v1/actions` lists the last 50
with counts per state; `GET /api/v1/actions/<id>` adds a row a device.
Maintenance windows do not hold restarts back, bulk or not (a restart is
not an update). Events `bulk.request`, `bulk.approve`, `bulk.reject`; the
last 200 are kept (`<data>/bulk-actions/`), and open device actions are
never pruned. Panel: Devices → "Bulk action" (the label part of the search
is the selector), Actions page with Approve / Reject / Withdraw.

### Live logs

`POST /api/v1/devices/<id>/logs` `{"plugin","after"?}` (operator) opens a
watch on a plugin's log, or keeps it open, and answers the lines after
the cursor `after`: `{"lines":[[n,text]...],"next","state"}` with state
`waiting`, `live`, `stale`, `offline` or `error`. The panel asks every
2 s; a watch nobody asked about for 60 s closes. Lines live in the
server's memory only (the last 2000 per watch).

The device's heartbeat answer lists the open watches
(`"logs":[{"plugin","lines"}|{"plugin","offset"}]`). The agent reads
`<state-dir>/<plugin>/plugin.log` (`--state-dir`, default
`$EDGESLOT_STATE_DIR` or `/var/lib/edgeslot`, edgeslotd's) and posts it,
signed like a heartbeat, to `POST /api/v1/devices/<id>/logs/upload`
`{"logs":[{"plugin","offset","data","reset"?,"error"?}]}`: first the last
200 lines, then what follows the offset, at most 64 KiB a time; a log
shorter than the offset was rotated and is read from its start. The
answer names the watches still open and `every` (2 s): the agent keeps
uploading until none is left or its next round is due.

## Device identity

- On its first run the agent makes an Ed25519 key pair
  (`/etc/edgeslot/device.key`, mode 600; the same key file format as
  package signing keys) and enrolls with an enrollment token:
  `POST /api/v1/enroll` `{"token","public_key","name","arch","version"}`
  answers 201 `{"device","channel"}`. The device id is `d` and the first
  12 hex digits of the SHA-256 of the public key's hex text. The same key
  enrolling again (a reinstall) gets 200 and the same id without spending
  a use; an unknown, expired or used-up token gets 401 `enroll_token`.
- Every later request is signed: headers `X-Edgeslot-Device` (id),
  `X-Edgeslot-Time` (Unix seconds), `X-Edgeslot-Nonce` (8–64 letters and
  digits, new for every request) and `X-Edgeslot-Signature` (hex), an
  Ed25519 signature over `edgeslot fleet request v1\n` followed by
  `<method>\n<path>\n<time>\n<nonce>\n<sha256 hex of the body>`
  (`edgeslotd::sign::request_text`; a package or index signature can never
  pass as one). The server refuses a time more than 300 s from its own
  (401 `clock`), a bad signature or nonce (401 `signature`), an unknown
  device (404 `unknown_device`: enroll again) and a nonce that device used
  in the last 600 s (409 `replay`).
- The 401 `clock` answer carries the server's time for a board whose clock
  is wrong (no battery clock, no NTP): `X-Edgeslot-Time` and
  `X-Edgeslot-Time-Signature` (hex), an Ed25519 signature by the server key
  over `edgeslot fleet time v1\n` followed by `<device>\n<nonce>\n<time>`,
  the nonce being the refused request's. The agent checks it with the
  server key it keeps and sends its requests with that time from then on;
  it does not set the system clock. Over https the clock must still be
  right enough for the certificate to be valid.
- A revoked device gets 403 and stays listed.
- Devices only make outgoing requests (pull): they work behind NAT and
  firewalls and need no open port.

## Heartbeat

`POST /api/v1/devices/<id>/heartbeat`, signed, a JSON object:

```json
{"version": "0.1.0", "arch": "aarch64", "every": 10, "uptime": 3600, "mem_kb": 900,
 "plugins": [{"name": "meter", "version": "1.0.0", "state": "running", "restarts": 0, "last_exit": null}]}
```

`every` is the device's heartbeat interval in seconds. The answer is the
desired state: `{"device","channel","pins","labels","time"}`. A device is
offline after three missed intervals (at least 2 s each); a plugin whose
state is `failed` or `backoff` (edgeslotd's run.json) is a problem. Events: `device.online`,
`device.offline`, `device.version`, `plugin.problem`, `plugin.recovered`,
`device.key_error` (the device could not apply the repository's key list;
`trusted_keys` and `key_error` of the heartbeat are in `status`).
The device record is written to disk when something changes and at most
every 5 minutes otherwise.

`preview` (optional): `{plugin: {"values": {key: value}, "time"}}`, the
latest values of plugins that declare `[fleet] preview` (docs/MANIFEST.md),
`time` when the plugin wrote them. The server keeps the last one (32
plugins, 16 values each, numbers, booleans or strings up to 64
characters) and shows it as `preview` in `GET /api/v1/devices/<id>`; the
panel's device page has a "Live data" card (values older than three
heartbeat intervals are marked stale). The numbers also have a short
history in server memory (and in `history.bin`): one value every five minutes for 24 hours, the
latest the plugin wrote in those minutes (a value the plugin did not write
again, its `time` unchanged, adds nothing), for the first 8 keys of a
device in plugin and key name order. Clicking such a value on the device
page opens its chart. 1.2 KB a key; 10 000 devices with 8 keys each take
about 150 MB more (x86, `results/2026-12-09-fleet-field-history.json`).
`...&format=csv` downloads a key's 24 hours as `time,utc,value`. Not a
time series database: 24 hours, no longer (the MQTT bridge carries field
data to systems built for that).

### Waiting for work

Between heartbeats an agent waits at the server:
`POST /api/v1/devices/<id>/wait` `{"timeout"?}`, signed like a heartbeat,
held up to 25 s and answered `{"wake":true}` as soon as there is
something for the device (a queued remote action, a log watch opened,
its record changed: pins, channel, labels, a rollout wave; any
configuration changed), else `{"wake":false}`. Woken, the agent runs a
round at once (at most one every 2 s); an agent that installed something
reports it at once too. So a restart asked in the panel reaches a device
with a 300 s heartbeat in about a second (0.55 s on x86 with edgeslotd).
A long wait ends at the device's own moment within every 25 s, taken from
its id, so devices that came back together (a server or proxy restarted) do
not all reconnect in the same second: with 5000 of them behind nginx that
made the heartbeat's p99 290 to 430 ms, against 51 to 55 ms spread out
(`results/2026-12-23-wait-turns.json`, x86).
A waiting connection holds no worker thread, only a socket (at most 4
per device: one more is answered at once): give the
server enough file descriptors (`LimitNOFILE=65536` in
packaging/edgeslot-fleet.service) and keep a reverse proxy's read timeout
above 25 s (nginx's default 60 s is fine). Measured: 5000 devices all
waiting, heartbeats p99 8 ms (results/2026-12-09-fleet-wait.json, x86).
An older server answers 404 and the agent sleeps as before.

## Agent

```
edgeslot agent --repo https://repo.example/edgeslot --fleet https://fleet.example \
    --enroll-token ese_... --every 60 --want meter
```

- `--fleet <url>`: the server (a path prefix of a reverse proxy is kept and
  signed). `--enroll-token` (or `EDGESLOT_ENROLL_TOKEN`) is needed only
  until the device is enrolled, and again if the server forgets it.
  `--device-key` defaults to `/etc/edgeslot/device.key`, made on the first
  run (mode 600). The device id is kept in the cache folder
  (`fleet-device`); the device name is `--device` or the host name.
- Every round: heartbeat first, then the update round with the answer:
  the server's channel (else `--channel`) and its pins (a pinned version
  is installed even when older than the running one; a version that
  failed on the device is still never installed again).
- When the server cannot be reached the agent keeps the last desired
  state (`fleet-desired.json` in the cache) and goes on updating from the
  repository; a revoked device gets 403 and changes nothing.
- The heartbeat body adds `disk_free_kb` and `disk_total_kb`: the disk
  the slots are on, or null.
- The heartbeat body adds `mem_total_kb`, `channel`, `failed` (versions
  rolled back here) and per plugin `rss_kb` and `update` (the slot's last
  update event) to the fields above. The runtime version is the
  `edgeslotd` slot's under `--runtime-root`, else the agent's own;
  `agent` is the agent's version (its `edgeslot` slot's, else the
  binary's). Neither slot is listed among the plugins; `runtime` has one
  entry per slot, `{"edgeslotd"|"edgeslot": {version, update, tried,
  reason}}` from its `update.json` (kept to these fields, short strings).
- The runtime and the agent update like packages (`--runtime-root`, a
  pin or rollout of `edgeslotd` or `edgeslot`); a new agent stays only once
  it reached this server (docs/PACKAGE.md).

## Configuration

A config set is one file for one plugin (`plugin`, `file`), sent to the
devices a label selector picks. Each change is a new revision; a
rollback is a new revision with an older one's content, so a device never
goes to a lower revision. Where several sets name the same plugin and
file for a device, the one with the most selector labels (then the
newest) is in effect.

Revisions are signed with the server's own Ed25519 key
(`<data>/server.key`, made on the first start), over
`edgeslot fleet config v1\n` + `id\nplugin\nfile\nrev\nsha256(content)`.
The enrollment answer and every heartbeat answer carry its public key as
`server_key`; the agent keeps the first one it sees
(`<cache>/fleet-server.pub`, trust on first use) and refuses files signed
by any other. To leave nothing to the first answer, pin it before the
first contact: `edgeslot agent --server-key <hex>` (`install.sh
--server-key`), the hex of the server's `server.pub`; a different key kept
already is an error. The Enrollment page puts it in every install line
(`POST /api/v1/enroll-tokens` answers `server_key` with the token,
faz-26/02), so a device installed from the panel trusts no other key from
its first contact on. An agent pointed at plain `http://` on another
machine warns at start: answers are not signed, so use https (a TLS proxy
in front of the server).

The heartbeat answer lists `configs`: `{id, plugin, file, rev, sha256,
signature}` for each set in effect, plus `content` while the device does
not report that revision yet. The agent checks the signature and digest,
writes `<root>/<plugin>/.config/<file>` atomically (folder 0750, file
0640, owned like the slot: no other plugin user can read it; the cached
heartbeat answer, which holds the content, is 0600) and rewrites the slot's
`config.stamp`; `edgeslotd run` sees the new stamp and restarts the
plugin, copying the slot's `.config/` files to `config/` in its work
folder (where it starts) each time it starts. The next heartbeat reports
`configs: {"<id>": {"plugin", "file", "rev", "state", "error"}}` with
state `applied`, `failed` (bad signature, changed server key, write
error) or `waiting` (the plugin is not installed yet). Files are text, at
most 64 KiB; the last 50 revisions are kept. A deleted set's file stays
on the devices.

### Label variables (faz-31/02)

A file may hold `${label:KEY}`: each device gets it with the value of its
own label KEY, so one set serves a line or a site whose devices differ by
an address or a name. `$${label:` writes `${label:` as it is; any other
`${...}` is left alone. Saving a revision with a broken variable (no
closing `}`, a key that is not a label key) answers 400 `bad_template`
with the line. The filled text is signed for each device (the same
signature over the filled content's digest; the agent is unchanged), under
the device revision `set revision + refills`: when a label the file uses
changes, the device's refill count goes up by one and it gets the new
text at its next heartbeat without a new revision of the set (event
`config.refill`); a label the file does not use changes nothing. The count
is kept with the device (`fills`) and never goes down, so revisions stay
increasing for the agent. The panel and the API show the set's revision,
the refills taken off. A device without one of the labels gets nothing
(it keeps the file it has) and its state is `missing_label`, the error
naming the key. Signatures are kept in memory per (set, device revision,
label values), so a heartbeat signs nothing unless a label changed. The
editor's "What a device gets" card fills the text being edited for a
device the selector picks (`POST /api/v1/configs/<id>/preview`). End to
end with real edgeslotd and agents: `python3 scripts/config_fill.py`
(`results/2026-12-13-config-fill.json`, x86).

A revision may be rolled out in waves (faz-32/01): `waves` (rising
cumulative percentages of the set's devices; 100 is added when missing,
at most 10) and `soak` (seconds) with the revision. The matching devices
are ranked when it becomes current, by a hash of set and device id; a
device the waves have not reached keeps the revision before (state
`waiting_wave`), one that starts to match later waits for the end. The
server's tick moves it on: once every reached device that is online has
applied it (those offline since before their wave and those without the plugin do
not hold it)
and each that applied it has sent a heartbeat `soak` seconds later, the
next wave starts (event `config.wave`), after the last one it is done
(`config.staged`). A device that was sent it and has not been heard of
since holds the wave (`silent` in the rollout); offline for 10 minutes
(past the soak, if it had applied it), it halts the rollout. A reached device that
refuses it, or whose plugin is `failed`/`backoff` or restarts more than
`max_restarts` (default 0) times after applying it, halts the rollout
(`config.halted`, alert kind `config.halted`): no further wave starts.
`POST configs/<id>/rollout {"action": "pause"|"resume"}` (resume counts
crashes afresh and no longer waits for the devices offline then); the way back is a rollback to the revision before, which
without `waves` reaches every device at once. A new revision while a
rollout is unfinished keeps the devices it had reached on the newest one
(`floor`) and the others on the same older revision. With label
variables the device revision stays `target + refills`. End to end with
real edgeslotd and agents, a plugin crashing in the second of three waves:
`python3 scripts/config_waves.py` (`results/2026-12-13-config-waves.json`,
x86).

With `serve --require-approval` (faz-27/03) a new set, a new revision and
a rollback are proposals too: the revision waits in `pending`, devices
keep the one in effect (a new set is in effect nowhere), and only an
admin other than its proposer approves it; the proposer may withdraw it
and any admin may reject it (a rejected new set is removed). One proposal
per set at a time (409 `pending`). Delete needs no approval: devices keep
their file. Events `config.approve`, `config.reject`. The rules are shared
with rollouts (`approval.rs`). Actions (restart, reboot, ...) stay without
approval: each names one device, there is no bulk path to guard.

What a revision changes (faz-33/01): `GET /api/v1/configs/<id>/diff`
compares two kept revisions line by line (longest common subsequence,
3 lines of context, a final newline ends the last line as in `diff -u`).
By default it is the revision waiting for approval, or else the current
one, against the revision before it, so an approver reads exactly what
they approve; revision 0 is the empty text. With `device=<id>` both
texts are filled with that device's labels: what it would get. The
`unified` field is ready for a terminal:

    curl -s -H "Authorization: Bearer $TOKEN" \
      "$SERVER/api/v1/configs/$ID/diff?device=$DEVICE" | jq -r .unified

The panel's Changes card shows the proposal first, and for a set with
label variables offers "as <device> gets it" (filled on the server). A
scoped caller reads only sets inside its scope (the set's rule).

| Method and path | Answer |
| --- | --- |
| `GET /api/v1/configs` | sets with their revision and counts per device state |
| `POST /api/v1/configs` `{"plugin","file","selector","content","name","note"}` | 201 the set (rev 1); 400 bad plugin/file name or selector; 413 too large |
| `GET /api/v1/configs/<id>` | with `revisions` (newest first), `keys` (the label variables used) and `devices` (`applied`, `pending`, `failed`, `missing_label`, `waiting_wave`, `overridden`, their revision and error) |
| `POST /api/v1/configs/<id>/preview` `{"device","content"?}` | `{device, name, keys, content, missing}`: `content` (default the newest revision) filled with the device's labels; `missing` names a label it lacks; 409 `not_selected` for a device the selector does not pick (faz-31/02) |
| `GET /api/v1/configs/<id>/diff?from=&to=&device=` | `{set, from, to (rev, sha256, created, created_by, note, pending), device, added, removed, same, hunks:[{old_start, old_lines, new_start, new_lines, lines:[[" "\|"-"\|"+", text]]}], unified}`; default `to` the pending or else current revision, `from` the kept one before it (0: empty text); 404 a revision not kept; 409 `not_selected`, `missing_label` (with `device`); 413 `too_large` when the differing part exceeds 1 M line pairs (faz-33/01) |
| `POST /api/v1/configs/<id>/revisions` `{"content","note","waves"?,"soak"?,"max_restarts"?}` | the set with the new revision and, with `waves`, its `rollout` (`waves`, `wave`, `state` running/paused/halted/done, `reach`, `total`, `prev`, `reason`, `waves_at`); 409 unchanged content; 400 `bad_waves` |
| `POST /api/v1/configs/<id>/rollout` `{"action"}` | `pause` a running rollout, `resume` a paused or halted one; 409 when there is none or it is in another state (faz-32/01) |
| `POST /api/v1/configs/<id>/rollback` `{"rev"}` | a new revision with that revision's content |
| `DELETE /api/v1/configs/<id>` | removes the set |
| `POST /api/v1/configs/<id>/approve\|reject` `{"note"}` | the pending revision (`serve --require-approval`); same rules as rollouts; 409 when none waits; reject of a new set answers `{"deleted"}` |

Events: `config.create`, `config.update`, `config.rollback`, `config.delete`,
`config.wave`, `config.staged`, `config.halted`, `config.pause`, `config.resume`.

## Web panel

`http://<server>/` serves the panel, built into the binary (no build step,
no CDN): overview (stat tiles, online history, fleet health, devices that
need attention, versions and architectures), sites (with
`serve --history-by site`: each site side by side, sorted by what needs
attention, with its online share over the last 24 h, a 15-minute chart on
the same 0–100% axis and its worst devices; a scoped account sees only its
own site; a monthly report: per site the online share of device time, the
share with a problem, outages, offline device-hours, the worst day and the
share of the month measured, with a month picker, CSV and a print layout;
a month that is over shows when it was frozen and its digests),
devices (search, state
filter), one device (plugins, desired state: name, channel, labels,
pinned versions; revoke, remove; activity, identity), releases,
rollouts (list with progress and success rate; a wizard with a live
preview of the matching devices, their versions and the wave plan; a
detail page with the wave timeline, a grid of every target device by
state, pause/resume/abort/roll back and the rollout's log), groups
(per label value, with bulk label and channel changes),
configuration (sets with how many devices applied them; a new-set form
with the devices it goes to; an editor that saves a new revision, the
revision history with a line diff against the current one and restore,
and each device's state), enrollment
tokens (with the agent command to copy) and the activity log (filters
by kind, device, operator, time and text; CSV and JSON export). Dark and light
themes. Its Content-Security-Policy allows nothing from other origins and
no inline script or style.

`edgeslot-fleet serve --demo 24` adds 24 simulated devices (keys under
`<data>/demo-keys`) that enroll and report through the same signed paths,
with a day of simulated history; the panel shows a banner while it is
on. Demo devices follow pins like the agent: they install a pinned
version 3–10 s later. `modbus-reader 1.5.0` is the demo's bad release:
it crash-loops, the device rolls it back after 25 s and reports it as
failed, so a rollout of it halts at the canary and rolls back;
`mqtt-bridge 2.2.0` is a good one that goes through every wave. Demo
devices report a config set as applied when they run its plugin (they do
not check signatures; the agent does), and refuse a file containing
`poll_ms = 0`. Screenshots: `node scripts/panel_shots.js <url> <token> <out-prefix> [scale] [theme]`.

`serve --demo N --story` adds a scripted six-minute story on top
(docs/DEMO.md): a good rollout, the bad release halting at the canaries,
the `kocaeli` site offline from 110 s to 220 s, a refused configuration
revision and its rollback. Its actions go through the operator API as
`demo`; `GET /api/v1/info` carries `story` (`chapter`, `chapters`,
`title`, `elapsed`, `next`, `next_in`) and the panel's banner shows it.
Recording: `node scripts/demo_video.js <url> <token> <out-dir>`.
