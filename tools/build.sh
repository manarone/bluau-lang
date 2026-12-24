#!/bin/sh
# Builds the commands into build/. Pass names (bluau-ast bluau) to build only those.
set -eu
cd "$(dirname "$0")/.."
. tools/env.sh
mkdir -p build
all="
bluau
bluau-analyze
bluau-ast
bluau-bytecode
bluau-compile
bluau-reduce
bluau-vm
"
# shellcheck disable=SC2086
[ $# -gt 0 ] || set -- $all
# The interpreter gets its code aligned to cache lines, see tools/clang-aligned. It is measured on x86-64 only.
aligned=
if [ -z "${BLOOD_CC:-}" ] && [ "$(uname -m)" = x86_64 ]; then
    if echo 'define void @f() { ret void }' | clang -x ir -c -falign-loops=64 -mllvm -align-all-nofallthru-blocks=6 -o /dev/null - 2>/dev/null; then
        aligned=$PWD/tools/clang-aligned
    else
        echo "build: no clang that can align the interpreter, so bluau and bluau-vm take about 6% more cycles" >&2
    fi
fi
for bin in "$@"; do
    case $bin in
        bluau) entry=luau.cli.run.main ;;
        replay) entry=luau.cli.replay.main ;; # tests/golden against the real type checker
        builtin-image) entry=luau.cli.builtin_image.main ;; # for tools/builtin_image.sh
        bluau-*) entry=luau.cli.${bin#bluau-}.main ;;
        *) entry= ;;
    esac
    if [ -z "$entry" ] || [ ! -d "cli/$(echo "$entry" | cut -d. -f3)" ]; then
        echo "build: unknown command $bin (upstream's luau-NAME is bluau-NAME here)" >&2; exit 2
    fi
    case $bin in
        bluau | bluau-vm)
            BLOOD_CC="${BLOOD_CC:-$aligned}" blood build "$entry" -o "build/$bin"
            [ "$(uname -m)" = x86_64 ] || continue
            # The binary is correct either way, so this only says so.
            status=0
            report=$(tools/check-dispatch.py "build/$bin" 2>&1) || status=$?
            report=$(printf '%s\n' "$report" | grep -m1 -e '<- runs' -e 'NOT CHECKED' || printf '%s\n' "$report" | tail -1)
            case $status in
                0) ;;
                1) echo "build: SLOW LAYOUT, don't compare cycles with this build: $report" >&2 ;;
                *) echo "build: nobody knows whether build/$bin has a slow layout: $report" >&2 ;;
            esac ;;
        *) blood build "$entry" -o "build/$bin" ;;
    esac
done
