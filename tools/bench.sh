#!/bin/bash
# Times build/bluau against upstream's luau on upstream's benchmark scripts. Compare stdout with sample
# durations masked, stderr and exit status. JOBS=N runs N at once (default 1). FLAGS applies to both commands.
#
#   tools/bench.sh [PATTERN]      scripts whose path contains PATTERN, interpreted by both commands
#   tools/bench.sh --default ...     bluau as it is without flags: it compiles hot functions while the script runs
#   tools/bench.sh --files FILE...   an explicit subset, for splitting large runs
#   tools/bench.sh --native ...      machine code: both commands get --codegen, and bluau runs a third time without it
#
# Prints scripts whose output differs, the slowest scripts relative to upstream, and the geometric mean over the scripts
# that take upstream at least 50 ms. Times are whole processes. Exits 1 if any output differs.
set -uo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
. "$here/tools/env.sh"
. "$here/tools/bench-output.sh"
export OURS="$here/build/bluau"
[ -x "$OURS" ] || { echo "bench: $OURS missing; run tools/build.sh bluau" >&2; exit 2; }
[ -x "$LUAU_REF/build/luau" ] || { echo "bench: luau missing; run tools/oracle.sh" >&2; exit 2; }
export NATIVE= OWN=--no-codegen
if [ "${1:-}" = --native ]; then
    shift
    NATIVE=1; OWN=; FLAGS="--codegen ${FLAGS:-}"
elif [ "${1:-}" = --default ]; then
    shift
    OWN=
fi
export FLAGS
tmp=$(mktemp -d) || exit 1
trap 'rm -rf "$tmp"' EXIT
export tmp
one() {
    d=$(dirname "$1"); b=$(basename "$1"); f="$tmp/$BASHPID"
    read -ra flags <<<"${FLAGS:-}"
    t0=$(date +%s%N)
    (cd "$d" && timeout "${T:-120}" "$LUAU_REF/build/luau" "${flags[@]}" "$b") >"$f.a" 2>"$f.ae" </dev/null; rx=$?
    t1=$(date +%s%N)
    (cd "$d" && timeout "${T:-120}" "$OURS" "${flags[@]}" $OWN "$b") >"$f.b" 2>"$f.be" </dev/null; ry=$?
    t2=$(date +%s%N)
    s="DIFFERS($rx,$ry)"
    if [ "$rx" -eq "$ry" ] && [ "$rx" -lt 124 ] && cmp -s "$f.ae" "$f.be" &&
        mask_samples "$f.a" >"$f.ma" && mask_samples "$f.b" >"$f.mb" && cmp -s "$f.ma" "$f.mb"; then s=same; fi
    i=0
    if [ -n "$NATIVE" ]; then
        t2b=$(date +%s%N)
        (cd "$d" && timeout "${T:-120}" "$OURS" --no-codegen "$b") >/dev/null 2>&1 </dev/null
        i=$((($(date +%s%N) - t2b) / 1000000))
    fi
    echo "$s $(((t1 - t0) / 1000000)) $(((t2 - t1) / 1000000)) ${1#"$LUAU_REF"/bench/} $i"
}
export -f one mask_samples
files() {
    if [ "${1:-}" = --files ]; then
        shift
        [ "$#" -gt 0 ] || return 1
        printf '%s\n' "$@"
    else
        find "$LUAU_REF/bench" \( -name '*.luau' -o -name '*.lua' \) | sort | grep -F -- "${1:-}"
    fi
}
out="$tmp/results"
files "$@" | xargs -r -d '\n' -P "${JOBS:-1}" -n1 bash -c 'one "$1"' _ >"$out" || exit 2
grep -v '^same' "$out"
awk '$2 >= 50 {printf "%.2f %6d -> %6d ms  %s\n", $3 / $2, $2, $3, $4}' "$out" | sort -rn | head -"${TOP:-20}"
awk '$2 >= 50 {n++; l += log($3 / $2)} END {if (n) printf "bench: %d of %d scripts take upstream 50 ms or more; geometric mean %.2fx its time\n", n, NR, exp(l / n)}' "$out"
if [ -n "$NATIVE" ]; then
    awk '$5 >= 50 && $3 > $5 * 1.05 {printf "%.2f %6d -> %6d ms  %s\n", $3 / $5, $5, $3, $4}' "$out" | sort -rn | head -"${TOP:-20}" | sed '1i bench: slower than interpreted'
    awk '$5 >= 50 {n++; l += log($3 / $5)} END {if (n) printf "bench: %d scripts take the interpreter 50 ms or more; machine code takes %.2fx its time\n", n, exp(l / n)}' "$out"
fi
awk '$1=="same" {pass++} END {printf "bench: %d match, %d differ, %d files\n", pass, NR-pass, NR; exit pass!=NR}' "$out"
