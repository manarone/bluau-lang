#!/bin/bash
# Instructions and cycles of the hot loops here and of matrixmult against upstream's interpreter, for each binary given.
#
#   tests/perf/loops/measure.sh [BINARY...]     default: build/bluau
#
# For each binary: interpreted, then with --codegen. Checks that the output is upstream's, also in edges.luau. `measure` has to be on the
# PATH (it prints instructions and cycles in millions). Prints the least cycles of RUNS (default 8) alternating runs.
set -euo pipefail
cd "$(dirname "$0")/../../.."
. tools/env.sh
up=$LUAU_REF/build/luau
[ $# -gt 0 ] || set -- build/bluau
for b in "$@"; do
    for mode in --no-codegen --codegen; do
        cmp -s <("$up" tests/perf/loops/edges.luau 2>&1) <("$b" $mode tests/perf/loops/edges.luau 2>&1) || echo "$b $mode: OUTPUT OF edges.luau DIFFERS"
    done
done
for f in "$LUAU_REF/bench/tests/matrixmult.lua" tests/perf/loops/{arithmetic,fields,calls}.luau; do
    declare -A cycles=() instr=()
    run() { read -r i c _ < <(measure -n 1 "${@:2}" "$f"); instr[$1]=$i; [ -n "${cycles[$1]:-}" ] && awk "BEGIN{exit !(${cycles[$1]} <= $c)}" || cycles[$1]=$c; }
    for ((r = 0; r < ${RUNS:-8}; r++)); do
        run up "$up"
        run "up --codegen" "$up" --codegen
        for b in "$@"; do run "$b" "$b" --no-codegen; run "$b --codegen" "$b" --codegen; done
    done
    echo "$(basename "$f")"
    for k in "up --codegen" $(printf '%s\n' "$@"); do
        for m in "" " --codegen"; do
            n=$k$m; [ -n "${cycles[$n]:-}" ] || continue
            awk -v n="$n" -v i="${instr[$n]}" -v c="${cycles[$n]}" -v ui="${instr[up]}" -v uc="${cycles[up]}" 'BEGIN{printf "  %-40s %5.2fx instructions  %5.2fx cycles\n", n, i / ui, c / uc}'
        done
    done
done
