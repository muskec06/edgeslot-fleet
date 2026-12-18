#!/usr/bin/env bash
# Release files of the fleet server (was the fleet part of the public
# repository's release.sh, faz-34/01): the signed edgeslot-fleet slot, the
# plain edgeslotd binaries install_fleet.sh checks that slot with, the
# installer, the license and SHA256SUMS over everything.
#
# Usage: bash scripts/release_fleet.sh --key <name.key> [--out dist-fleet]
#            [--targets "t1 t2"] [--runtime-dist <dir>] [--repro]
#   --runtime-dist: the public repository's release folder (scripts/release.sh)
#   of the same version, merged in so devices install from the server; its
#   SHA256SUMS is checked first.
#   --repro: build a second time in another target folder and compare the
#   binaries byte for byte; a difference fails (faz-35/03).
#   The version is the server's crate version and must equal the runtime's.
#   A second --key also signs the slot (a release key handover, faz-36/02).
set -euo pipefail
cd "$(dirname "$0")/.."

key="" out="dist-fleet" runtime_dist="" repro=0 signs=() pubs=()
targets="x86_64-unknown-linux-musl aarch64-unknown-linux-musl armv7-unknown-linux-musleabihf"
while [ $# -gt 0 ]; do
    case "$1" in
        --key) [ -n "$key" ] || key="$2"; signs+=(--sign "$2"); pubs+=("${2%.key}.pub"); shift 2 ;;
        --out) out="$2"; shift 2 ;;
        --targets) targets="$2"; shift 2 ;;
        --runtime-dist) runtime_dist="$2"; shift 2 ;;
        --repro) repro=1; shift ;;
        *) echo "release_fleet: unknown option $1" >&2; exit 2 ;;
    esac
done
[ -f "$key" ] || { echo "release_fleet: --key <name.key> is required" >&2; exit 2; }
case "$out" in "" | / | . | ..) echo "release_fleet: bad --out $out" >&2; exit 2 ;; esac

arch_of() {
    case "$1" in
        x86_64-*) echo x86_64 ;;
        aarch64-*) echo aarch64 ;;
        armv7-*) echo armv7 ;;
        i686-*) echo i686 ;;
        *) echo "release_fleet: unknown target $1" >&2; exit 2 ;;
    esac
}

version=$(cargo pkgid -p edgeslot-fleet | sed 's/.*[#@]//')
EDGESLOT_COMMIT=$(git rev-parse --short=12 HEAD 2>/dev/null || echo unknown)
export EDGESLOT_COMMIT
export RUSTFLAGS="--remap-path-prefix=$PWD=edgeslot-fleet --remap-path-prefix=${CARGO_HOME:-$HOME/.cargo}=cargo"
tdir=target/dist-build
build() {  # build <target-dir>
    for t in $targets; do
        CARGO_TARGET_DIR="$1" cargo build -q --release --locked --target "$t" \
            -p edgeslot-fleet -p edgeslotd --bin edgeslot-fleet --bin edgeslotd
    done
}
build "$tdir"
CARGO_TARGET_DIR="$tdir" cargo build -q --release --locked -p edgeslotd --bin edgeslotd
es="$tdir/release/edgeslotd"  # host build, to pack

rm -rf -- "$out"
mkdir -p "$out"
if [ -n "$runtime_dist" ]; then
    (cd "$runtime_dist" && sha256sum -c --quiet SHA256SUMS)
    ls "$runtime_dist"/edgeslotd-"$version"-* >/dev/null 2>&1 ||
        { echo "release_fleet: $runtime_dist is not version $version" >&2; exit 1; }
    find "$runtime_dist" -maxdepth 1 -type f ! -name SHA256SUMS -exec cp {} "$out/" \;
fi

work=$(mktemp -d)
trap 'rm -r -- "$work"' EXIT
mkdir -p "$work/fleet"
printf 'name = "edgeslot-fleet"\nversion = "%s"\nexec = "edgeslot-fleet"\n' "$version" >"$work/fleet/slot.toml"
bins=()
for t in $targets; do
    a=$(arch_of "$t")
    cp "$tdir/$t/release/edgeslotd" "$out/edgeslotd-$version-$a"
    bins+=(--bin "$tdir/$t/release/edgeslot-fleet")
done
"$es" pack "$work/fleet" -o "$out/edgeslot-fleet-$version.slot" "${bins[@]}" "${signs[@]}" >/dev/null
for pub in "${pubs[@]}"; do
    [ -f "$pub" ] && cp "$pub" "$out/"
done
cp scripts/install_fleet.sh "$out/install_fleet.sh"
cp LICENSE "$out/LICENSE-edgeslot-fleet"
(cd "$out" && rm -f SHA256SUMS && sha256sum -- * >SHA256SUMS)
if [ "$repro" = 1 ]; then
    build target/dist-build-2
    diffs=0
    for t in $targets; do
        for b in edgeslot-fleet edgeslotd; do
            if ! cmp -s "$tdir/$t/release/$b" "target/dist-build-2/$t/release/$b"; then
                echo "release_fleet: $t/$b differs between the two builds" >&2
                diffs=$((diffs + 1))
            fi
        done
    done
    echo "release_fleet: reproducibility: $diffs differing binaries"
    [ "$diffs" = 0 ] || exit 1
fi
echo "release_fleet: $out (edgeslot-fleet $version, commit $EDGESLOT_COMMIT)"
