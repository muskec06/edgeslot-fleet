#!/usr/bin/env bash
# Moves the runtime pin: edgeslotd and edgeslot-tool (git dependencies in
# crates/edgeslot-fleet/Cargo.toml) and the device installer the server
# serves (crates/edgeslot-fleet/dist/install.sh) always come from the same
# commit of the public repository.
#   bash scripts/sync_runtime.sh <commit>   pin and copy
#   bash scripts/sync_runtime.sh --verify   the copy matches the pin
set -euo pipefail
cd "$(dirname "$0")/.."
toml=crates/edgeslot-fleet/Cargo.toml
url=$(sed -n 's/^edgeslotd = { git = "\([^"]*\)".*/\1/p' "$toml")
cur=$(sed -n 's/^edgeslotd = { git = "[^"]*", rev = "\([0-9a-f]*\)".*/\1/p' "$toml")
if [ -z "$url" ] || [ -z "$cur" ]; then echo "sync_runtime: no git pin in $toml" >&2; exit 1; fi
rev=${1:?usage: sync_runtime.sh <commit>|--verify}
want=$cur
[ "$rev" = --verify ] || want=$rev
case "$want" in *[!0-9a-f]*|"") echo "sync_runtime: $want is not a commit id" >&2; exit 1 ;; esac
tmp=$(mktemp -d)
trap 'rm -r -- "$tmp"' EXIT
curl -fsSL "${url%.git}/raw/$want/scripts/install.sh" -o "$tmp/install.sh" 2>/dev/null ||
    curl -fsSL "https://raw.githubusercontent.com/${url#https://github.com/}/$want/scripts/install.sh" -o "$tmp/install.sh"
if [ "$rev" = --verify ]; then
    cmp -s "$tmp/install.sh" crates/edgeslot-fleet/dist/install.sh ||
        { echo "sync_runtime: dist/install.sh differs from $want" >&2; exit 1; }
    exit 0
fi
cp "$tmp/install.sh" crates/edgeslot-fleet/dist/install.sh
sed -i "s/rev = \"$cur\"/rev = \"$want\"/g" "$toml"
cargo update -q -p edgeslotd -p edgeslot-tool
echo "pinned $want"
