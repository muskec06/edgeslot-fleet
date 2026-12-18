#!/usr/bin/env bash
# Prints a folder holding the public repository's source at the pinned
# commit (faz-35/03): cargo's own checkout of the git dependency, copied
# once to target/public-src/<commit> so builds there leave cargo's copy
# alone. No second clone, in CI or here.
#   bash scripts/public_src.sh
set -euo pipefail
cd "$(dirname "$0")/.."
read -r rev manifest < <(cargo metadata --format-version 1 --locked | python3 -c '
import json, sys
for p in json.load(sys.stdin)["packages"]:
    if p["name"] == "edgeslotd" and (p.get("source") or "").startswith("git+"):
        print(p["source"].rsplit("#", 1)[1], p["manifest_path"])
        break
')
[ -n "${rev:-}" ] || { echo "public_src: edgeslotd is not a git dependency" >&2; exit 1; }
src=$(dirname "$(dirname "$(dirname "$manifest")")")
[ -f "$src/scripts/release.sh" ] || { echo "public_src: $src has no scripts/release.sh" >&2; exit 1; }
dst=$PWD/target/public-src/$rev
if [ ! -f "$dst/.complete" ]; then
    case "$dst" in */target/public-src/[0-9a-f]*) ;; *) exit 1 ;; esac
    [ ! -e "$dst" ] || rm -r -- "$dst"
    mkdir -p "$dst"
    cp -a "$src/." "$dst/"
    touch "$dst/.complete"
fi
# Copies of earlier pins go.
for old in "$PWD"/target/public-src/*; do
    [ "$old" = "$dst" ] || rm -r -- "$old"
done
echo "$dst"
