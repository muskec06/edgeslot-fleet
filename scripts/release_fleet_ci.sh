#!/usr/bin/env bash
# The fleet release build as CI runs it (faz-35/03): the public repository's
# release folder at the pinned commit (its scripts/release_ci.sh), then
# scripts/release_fleet.sh with it merged in, one key for both, each built
# twice and compared, every slot opened with the public key alone,
# SHA256SUMS checked. .github/workflows/release.yml runs this; check.sh
# runs it for one target. Nothing is published: the folder is the result.
#
# Usage: bash scripts/release_fleet_ci.sh [--out dist-fleet] [--targets "t1 t2"]
#            [--no-repro] [--key <name.key>] [--next-key <name.key>] [--tag <vX.Y.Z>] [--public <dir>]
#   Key as in edgeslot:scripts/release_ci.sh: --key, else the
#   EDGESLOT_RELEASE_KEY secret and EDGESLOT_RELEASE_PUB, else a throwaway
#   key (UNSIGNED.txt in the folder). During a release key handover a second
#   key signs too: --next-key, or EDGESLOT_RELEASE_NEXT_KEY with
#   EDGESLOT_RELEASE_NEXT_PUB (edgeslot:docs/SECURITY.md, "Release keys").
#   --public: the public source (default: scripts/public_src.sh, the pin).
#   --targets: the public build gets the same ones (default: the server's three).
set -euo pipefail
cd "$(dirname "$0")/.."

out="dist-fleet" targets="x86_64-unknown-linux-musl aarch64-unknown-linux-musl armv7-unknown-linux-musleabihf"
repro=1 key="" next="" tag="" public=""
while [ $# -gt 0 ]; do
    case "$1" in
        --out) out="$2"; shift 2 ;;
        --targets) targets="$2"; shift 2 ;;
        --no-repro) repro=0; shift ;;
        --key) key="$2"; shift 2 ;;
        --next-key) next="$2"; shift 2 ;;
        --tag) tag="$2"; shift 2 ;;
        --public) public="$2"; shift 2 ;;
        *) echo "release_fleet_ci: unknown option $1" >&2; exit 2 ;;
    esac
done
case "$out" in "" | / | . | ..) echo "release_fleet_ci: bad --out $out" >&2; exit 2 ;; esac
version=$(cargo pkgid -p edgeslot-fleet | sed 's/.*[#@]//')
if [ -n "$tag" ] && [ "$tag" != "v$version" ]; then
    echo "release_fleet_ci: tag $tag is not v$version" >&2
    exit 1
fi
[ -n "$public" ] || public=$(bash scripts/public_src.sh)
[ -f "$public/scripts/release_ci.sh" ] ||
    { echo "release_fleet_ci: $public has no scripts/release_ci.sh (pin too old?)" >&2; exit 1; }

work=$(mktemp -d)
trap 'rm -r -- "$work"' EXIT
mkdir -m 700 "$work/key" "$work/trust"
signed=1
if [ -n "$key" ]; then
    if [ ! -f "$key" ] || [ ! -f "${key%.key}.pub" ]; then
        echo "release_fleet_ci: $key and ${key%.key}.pub are needed" >&2
        exit 2
    fi
elif [ -n "${EDGESLOT_RELEASE_KEY:-}" ]; then
    [ -n "${EDGESLOT_RELEASE_PUB:-}" ] ||
        { echo "release_fleet_ci: EDGESLOT_RELEASE_KEY without EDGESLOT_RELEASE_PUB" >&2; exit 2; }
    key=$work/key/edgeslot-release.key
    (umask 077 && printf '%s\n' "$EDGESLOT_RELEASE_KEY" >"$key")
    printf '%s\n' "$EDGESLOT_RELEASE_PUB" >"$work/key/edgeslot-release.pub"
else
    signed=0
    echo "release_fleet_ci: no EDGESLOT_RELEASE_KEY: signing with a throwaway key (not for devices)"
    (cd "$public" && cargo build -q --release --locked -p edgeslotd --bin edgeslotd)
    "$public/target/release/edgeslotd" keygen "$work/key/edgeslot-ci-throwaway" \
        --comment "throwaway CI key, not for devices" >/dev/null
    key=$work/key/edgeslot-ci-throwaway.key
fi
cp "${key%.key}.pub" "$work/trust/"
trusts=("$work/trust")
if [ -z "$next" ] && [ -n "${EDGESLOT_RELEASE_NEXT_KEY:-}" ]; then
    [ -n "${EDGESLOT_RELEASE_NEXT_PUB:-}" ] ||
        { echo "release_fleet_ci: EDGESLOT_RELEASE_NEXT_KEY without EDGESLOT_RELEASE_NEXT_PUB" >&2; exit 2; }
    next=$work/key/edgeslot-release-next.key
    (umask 077 && printf '%s\n' "$EDGESLOT_RELEASE_NEXT_KEY" >"$next")
    printf '%s\n' "$EDGESLOT_RELEASE_NEXT_PUB" >"$work/key/edgeslot-release-next.pub"
fi
if [ -n "$next" ]; then
    [ "$signed" = 1 ] || { echo "release_fleet_ci: a next key without a release key" >&2; exit 2; }
    if [ ! -f "$next" ] || [ ! -f "${next%.key}.pub" ]; then
        echo "release_fleet_ci: $next and ${next%.key}.pub are needed" >&2
        exit 2
    fi
    mkdir -m 700 "$work/trust-next"
    cp "${next%.key}.pub" "$work/trust-next/"
    trusts+=("$work/trust-next")
fi

# The public release (the runtime devices install from the server).
pargs=(--key "$key" --out "$work/runtime-dist" --targets "$targets")
[ "$repro" = 1 ] || pargs+=(--no-repro)
[ -z "$tag" ] || pargs+=(--tag "$tag")
[ -z "$next" ] || pargs+=(--next-key "$next")
bash "$public/scripts/release_ci.sh" "${pargs[@]}"
rm -f "$work/runtime-dist/UNSIGNED.txt"
(cd "$work/runtime-dist" && rm -f SHA256SUMS && sha256sum -- * >SHA256SUMS)

fargs=(--key "$key" --out "$out" --targets "$targets" --runtime-dist "$work/runtime-dist")
[ -z "$next" ] || fargs+=(--key "$next")
[ "$repro" = 0 ] || fargs+=(--repro)
bash scripts/release_fleet.sh "${fargs[@]}"

if find "$out" -name '*.key' | grep -q .; then
    echo "release_fleet_ci: a .key file in $out" >&2
    exit 1
fi
es="$public/target/release/edgeslotd"
[ -x "$es" ] || (cd "$public" && cargo build -q --release --locked -p edgeslotd --bin edgeslotd)
n=0
for s in "$out"/*.slot; do
    i=0
    for t in "${trusts[@]}"; do
        "$es" unpack "$s" "$work/u$n-$i" --trust "$t" >/dev/null 2>"$work/err" ||
            { echo "release_fleet_ci: $s (key $((i + 1))): $(cat "$work/err")" >&2; exit 1; }
        i=$((i + 1))
    done
    n=$((n + 1))
done
if [ "$signed" = 0 ]; then
    printf '%s\n' "Signed with a throwaway CI key (no EDGESLOT_RELEASE_KEY secret):" \
        "for trying the files, not for devices or servers." >"$out/UNSIGNED.txt"
    (cd "$out" && rm -f SHA256SUMS && sha256sum -- * >SHA256SUMS)
fi
(cd "$out" && sha256sum -c --quiet SHA256SUMS)
echo "release_fleet_ci: $n slots verified, $(if [ "$signed" = 1 ]; then echo signed; else echo UNSIGNED; fi), $out/"
