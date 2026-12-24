#!/bin/sh
# Builds the commands. Pass names (bluau-ast bluau) to build only those.
#
#   tools/build.sh [NAME...]              into build/, for working on them and for measuring them
#   tools/build.sh --release [NAME...]    into build/release/, for using them: with link-time optimization where it helps
#
# After a small edit, the second takes 80 seconds of CPU for bluau-analyze, the first 9. See docs/performance/build.md.
set -eu
cd "$(dirname "$0")/.."
. tools/env.sh
dir=build release=
case "${1:-}" in
    --release)
        release=1 dir=build/release
        shift
        # Blood leaves link-time optimization out without a word if there is no ld.lld. BLUAU_LLD names a folder that has it.
        lld="${BLUAU_LLD:-$HOME/.cache/luau-blood-ref/llvm-tools/bin}"
        [ ! -x "$lld/ld.lld" ] || PATH="$lld:$PATH"
        if ! command -v ld.lld >/dev/null; then
            echo "build: no ld.lld (package lld, of the same version as clang), so there is no link-time optimization: the commands work, but compile and check about 10% slower" >&2
            release=
        fi ;;
    -*) sed -n '2,7p' tools/build.sh | sed 's/^# \{0,1\}//' >&2; exit 2 ;;
esac
mkdir -p "$dir"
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
            # no link-time optimization: with it, the interpreter executes 4 to 5% more instructions
            if [ "$bin" = bluau ] && [ -n "$aligned" ]; then
                # The functions that small scripts call come first, which saves those 2 to 4 MB of memory. tools/clang-aligned finds out
                # which ones they are when it links, which takes 2 seconds. Blood must not link without it, nor find nothing to do for
                # a bluau that something else has built.
                order=$PWD/$dir/order/bluau
                mkdir -p "$dir/order"
                if ! md5sum --status -c "$order.done" 2>/dev/null ||
                    [ -n "$(find tools/clang-aligned tools/order-functions.py tools/pgo/small tools/pgo/scripts -newer "$order.done")" ]; then
                    rm -f "$dir/bluau" "$order.done"
                fi
                BLUAU_ORDER=$order BLOOD_DIRECT_LD=0 BLOOD_CC=$aligned blood build "$entry" -o "$dir/bluau"
                if [ -e "$order.done" ]; then
                    md5sum "$dir/bluau" >"$order.done"
                else
                    why=$(grep -m1 -v "come first" "$order.log")
                    echo "build: bluau has its functions in no order, so small scripts take 2 to 4 MB more memory: $why" >&2
                fi
            else
                BLOOD_CC="${BLOOD_CC:-$aligned}" blood build "$entry" -o "$dir/$bin"
            fi
            [ "$(uname -m)" = x86_64 ] || continue
            # The binary is correct either way, so this only says so.
            status=0
            report=$(tools/check-dispatch.py "$dir/$bin" 2>&1) || status=$?
            report=$(printf '%s\n' "$report" | grep -m1 -e '<- runs' -e 'NOT CHECKED' || printf '%s\n' "$report" | tail -1)
            case $status in
                0) ;;
                1) echo "build: SLOW LAYOUT, don't compare cycles with this build: $report" >&2 ;;
                *) echo "build: nobody knows whether $dir/$bin has a slow layout: $report" >&2 ;;
            esac ;;
        bluau-analyze | bluau-ast | bluau-bytecode | bluau-compile) blood build "$entry" ${release:+--lto full} -o "$dir/$bin" ;;
        *) blood build "$entry" -o "$dir/$bin" ;;
    esac
done
