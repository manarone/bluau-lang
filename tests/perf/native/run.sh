#!/bin/bash
# Times the two kernels as machine code against upstream's and against C with the same checks: see docs/performance/native.md.
#
#   tests/perf/native/run.sh [BLUAU...]     more builds to compare; run it on a quiet core (`lb -x`)
set -eu
here=$(cd "$(dirname "$0")" && pwd); root=$(cd "$here/../../.." && pwd)
. "$root/tools/env.sh"
bound=$(mktemp); trap 'rm -f "$bound"' EXIT
# loads of handles and tags may not be assumed to survive stores of numbers
gcc -O2 -march=x86-64-v3 -ffp-contract=off -fno-tree-vectorize -fno-strict-aliasing -o "$bound" "$here/bound.c" -lm
# million instructions and cycles, the least of seven runs
row() { local name=$1; shift; printf '  %-34s' "$name"; measure -n 7 "$@" | awk '{printf "%8.0f M instructions %8.0f M cycles\n", $1, $2}'; }
builds() { row "upstream" "$LUAU_REF/build/luau" --codegen "$1"; for b in "$root/build/bluau" "${@:2}"; do row "$(basename "$b")" "$b" --codegen "$1"; done; }
echo "n-body, 1,000,000 steps"
row "by hand" "$bound" nbody 1000000
builds "$here/nbody.luau" "$@"
echo "spectral-norm, 1,000 rounds"
row "by hand, the call inlined" "$bound" inline 1000
row "by hand, with a small call frame" "$bound" called 1000
builds "$here/spectral.luau" "$@"
