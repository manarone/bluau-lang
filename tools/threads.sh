#!/bin/bash
# Checks that the output of bluau-analyze doesn't depend on threads: not on how many there are, and not on their timing.
#
#   tools/threads.sh [BIN]          (default build/bluau-analyze)
#
# -j1 is the reference. -j2, -j8 and the default have to give the same bytes and exit status, each several times (REPEAT,
# default 3). Small inputs normally get one thread; BLUAU_THREADS_AT_ANY_SIZE=1 gives them the threads they are here to show. So does -j1 with BLUAU_SHUFFLE=SEED, which checks modules in another order (SEEDS, default "1 2 3"): a module
# then finds other modules in the store that it is checked in, which is what could make a difference with threads too, but
# without the luck that takes. Upstream isn't involved, so this finds what tools/parity.sh can't: there an order that varies
# upstream counts as unstable.
#
# The inputs are all scripts of upstream's bench/ in one command, those of them that require others one by one, the folders of
# tests/require, and generated projects (tests/perf/modules.py), with both solvers and both modes. ONLY=TEXT runs just the
# inputs whose name contains TEXT. Prints a line for each difference, and exits 1 if there is any.
set -u
here=$(cd "$(dirname "$0")/.." && pwd)
. "$here/tools/env.sh"
bin=${1:-$here/build/bluau-analyze}; case $bin in /*) ;; *) bin=$PWD/$bin ;; esac
[ -x "$bin" ] || { echo "threads: $bin missing; run tools/build.sh" >&2; exit 2; }
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
runs=0; bad=0; inputs=0

run() { # OUT ARGS...: stdout, stderr and exit status in one file
    local out=$1; shift
    "$bin" "$@" >"$out" 2>"$out.e" </dev/null; local status=$?
    { cat "$out.e"; echo "exit $status"; } >>"$out"
    runs=$((runs + 1))
}
check() { # WHAT ARGS...: against the reference
    local what=$1; shift
    run "$tmp/other" "$@"
    cmp -s "$tmp/ref" "$tmp/other" && return
    bad=$((bad + 1))
    echo "DIFFERS $name [$flags] $what: $(diff "$tmp/ref" "$tmp/other" | grep -c '^[<>]') lines"
    [ -z "${SHOW:-}" ] || diff "$tmp/ref" "$tmp/other" | head -"$SHOW" | cut -c1-300
}
compare() { # NAME FOLDER FILES...
    name=$1; [[ $name == *"${ONLY:-}"* ]] || return
    cd "$2" || exit 2; shift 2
    inputs=$((inputs + 1))
    for flags in "" "--mode=strict" "--solver=old" "--solver=old --mode=strict"; do
        # shellcheck disable=SC2086
        { run "$tmp/ref" $flags -j1 "$@"
          for seed in ${SEEDS:-1 2 3}; do BLUAU_SHUFFLE=$seed check "-j1, shuffled by $seed" $flags -j1 "$@"; done
          for ((i = 0; i < ${REPEAT:-3}; i++)); do
              for j in -j2 -j8; do BLUAU_THREADS_AT_ANY_SIZE=1 check "$j" $flags $j "$@"; done
              check default $flags "$@"
              BLUAU_SHUFFLE=$((i + 10)) check "-j8, shuffled by $((i + 10))" $flags -j8 "$@"
          done; }
    done
}

mapfile -t scripts < <(find "$LUAU_REF/bench" \( -name '*.luau' -o -name '*.lua' \) | sort)
compare bench / "${scripts[@]}"
for f in "$LUAU_REF"/bench/tests/vibemark67/*.lua*; do
    grep -q 'require("\./' "$f" && compare "$(basename "$f")" "$(dirname "$f")" "$(basename "$f")"
done
for d in "$LUAU_REF"/tests/require/*/; do compare "require/$(basename "$d")" "$d" .; done
for kind in chain star shared layers cycles; do
    python3 -I "$here/tests/perf/modules.py" $kind 60 "$tmp/$kind"
    compare "$kind" "$tmp/$kind" .
done
echo "threads: $inputs inputs, $runs runs, $bad differ"
[ "$bad" = 0 ]
