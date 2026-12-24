#!/bin/bash
# Compares a ported command with upstream's, file by file: stdout, stderr and exit status, byte for byte.
#
#   tools/parity.sh ast     [FILE...]            bluau-ast against luau-ast (JSON)
#   tools/parity.sh compile [FILE...]            bluau-compile --text (set FLAGS, e.g. FLAGS="-O2 -g2")
#   tools/parity.sh binary  [FILE...]            bluau-compile --binary
#   tools/parity.sh codegen [FILE...]           bluau-compile --codegen (e.g. FLAGS="--codegenasm --target=a64 -O2 -t1")
#   tools/parity.sh run     [FILE...]            bluau against luau. OURS_FLAGS are for bluau only: without any it compiles hot
#                                                functions, OURS_FLAGS=--no-codegen interprets, FLAGS=--codegen is for both
#   tools/parity.sh analyze [FILE...]            bluau-analyze (e.g. FLAGS="--solver=old --mode=strict")
#
# Without FILE it covers every .luau/.lua file in the upstream checkout. Prints one line per mismatch and
# a summary; exits 1 on any mismatch. LIMIT=N stops after N mismatches, SHOW=1 prints the first
# differing lines of each, T=SECONDS sets the time limit per file (default 20). A file on which
# upstream itself times out is skipped, and one that crashes it is listed: never imitate a crash. On a mismatch
# upstream runs again up to 25 times (32 for an analyzer stderr difference). Ours may match any of its answers. If
# upstream gives different answers across runs (timings, addresses, pointer-ordered output), the file counts as unstable.
# For --codegennull only the four elapsed times in the summary are masked.
# For bench_support.lua records we also require an exact comparison with only the sample durations masked.
set -u
here=$(cd "$(dirname "$0")/.." && pwd)
. "$here/tools/env.sh"
mode=${1:?usage: tools/parity.sh ast|compile|binary|codegen|run|analyze [FILE...]}; shift
flags=${FLAGS:-}; own=
case $mode in
    ast) ref="luau-ast"; ours="bluau-ast"; args="" ;;
    compile) ref="luau-compile"; ours="bluau-compile"; args="--text $flags" ;;
    binary) ref="luau-compile"; ours="bluau-compile"; args="--binary $flags" ;;
    codegen) ref="luau-compile"; ours="bluau-compile"; args="--codegen $flags" ;;
    run) ref="luau"; ours="bluau"; args="$flags"; own=${OURS_FLAGS:-} ;;
    analyze) ref="luau-analyze"; ours="bluau-analyze"; args="$flags" ;;
    *) echo "parity: unknown mode $mode" >&2; exit 2 ;;
esac
ref="$LUAU_REF/build/$ref"; ours="$here/build/$ours"
[ -x "$ref" ] || { echo "parity: $ref missing; run tools/oracle.sh" >&2; exit 2; }
[ -x "$ours" ] || { echo "parity: $ours missing; run tools/build.sh" >&2; exit 2; }
if [ $# -eq 0 ]; then
    mapfile -t files < <(find "$LUAU_REF" -path "$LUAU_REF/build" -prune -o \( -name '*.luau' -o -name '*.lua' \) -print | sort)
else
    files=("$@")
fi
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
pass=0; bad=0; skipped=0; unstable=0; crashed=0
mask_codegen_times() {
    local time='[0-9]+\.[0-9]{2}s'
    LC_ALL=C sed -E "1s/\\(read $time, parse $time, compile $time, codegen $time\\)$/(read #s, parse #s, compile #s, codegen #s)/" "$1"
}
same_output() {
    cmp -s "$1" "$2" && return 0
    [[ $mode == codegen && " $args " == *" --codegennull "* ]] || return 1
    mask_codegen_times "$1" >"$tmp/t1" && mask_codegen_times "$2" >"$tmp/t2" && cmp -s "$tmp/t1" "$tmp/t2"
}
run_ref() { # OUT FILE
    # shellcheck disable=SC2086
    (cd "$dir" && timeout "${T:-20}" "$ref" $args "$base") >"$1" 2>"$1e" </dev/null
}
. "$here/tools/bench-output.sh"
for f in "${files[@]}"; do
    dir=$(dirname "$f"); base=$(basename "$f")
    # shellcheck disable=SC2086
    (cd "$dir" && timeout "${T:-20}" "$ref" $args "$base") >"$tmp/a" 2>"$tmp/ae" </dev/null; ra=$?
    if [ $ra -eq 124 ]; then
        skipped=$((skipped + 1))
        [ "${SHOW:-0}" = 1 ] && echo "TIMEOUT upstream $f"
        continue
    fi
    if [ $ra -ge 132 ] && [ $ra -le 139 ]; then crashed=$((crashed + 1)); echo "CRASHED upstream (status $ra, ours not compared) $f"; continue; fi
    # shellcheck disable=SC2086
    (cd "$dir" && timeout "${T:-20}" "$ours" $args $own "$base") >"$tmp/b" 2>"$tmp/be" </dev/null; rb=$?
    if [ $ra -eq $rb ] && same_output "$tmp/a" "$tmp/b" && cmp -s "$tmp/ae" "$tmp/be"; then
        pass=$((pass + 1))
    else
        verdict=bad
        timed=false
        if [ "$mode" = run ] && grep -aq '^|><|.*||_||$' "$tmp/a"; then
            timed=true
            mask_samples "$tmp/a" >"$tmp/ma"
            mask_samples "$tmp/b" >"$tmp/mb"
        fi
        # Some analyzer diagnostics only change order once in dozens of runs.
        retries=25
        if [ "$mode" = analyze ] && [ "$ra" = "$rb" ] && cmp -s "$tmp/a" "$tmp/b"; then retries=32; fi
        for ((attempt=1; attempt<=retries; attempt++)); do
            run_ref "$tmp/c"; rc=$?
            if [ $rc -eq $rb ] && same_output "$tmp/c" "$tmp/b" && cmp -s "$tmp/ce" "$tmp/be"; then verdict=pass; break; fi
            if [ $rc -ne $ra ] || ! same_output "$tmp/a" "$tmp/c" || ! cmp -s "$tmp/ae" "$tmp/ce"; then verdict=unstable; fi
            if $timed && [ "$verdict" = unstable ] && [ $ra -eq $rc ] && cmp -s "$tmp/ae" "$tmp/ce"; then
                mask_samples "$tmp/c" >"$tmp/mc"
                if cmp -s "$tmp/ma" "$tmp/mc"; then
                    # Upstream changed only timings. Do not let that hide a crash,
                    # timeout, missing result, diagnostic, or other output change.
                    if [ $ra -ne $rb ] || ! cmp -s "$tmp/ae" "$tmp/be" || ! cmp -s "$tmp/ma" "$tmp/mb"; then verdict=bad; fi
                    break
                fi
            fi
            if [ "$attempt" -ge 5 ] && [ "$verdict" = unstable ]; then break; fi
        done
        if [ $verdict = pass ]; then pass=$((pass + 1)); continue; fi
        if [ $verdict = unstable ]; then
            unstable=$((unstable + 1))
            [ "${SHOW:-0}" = 1 ] && echo "UNSTABLE $f"
            continue
        fi
        bad=$((bad + 1)); echo "MISMATCH $f (exit $ra vs $rb)"
        if [ "${SHOW:-0}" = 1 ]; then diff -a "$tmp/a" "$tmp/b" | head -10; diff -a "$tmp/ae" "$tmp/be" | head -6; fi
        if [ -n "${LIMIT:-}" ] && [ $bad -ge "$LIMIT" ]; then break; fi
    fi
done
echo "parity $mode: $pass match, $bad differ, $unstable unstable, $skipped skipped (upstream timeout), $crashed crashed upstream, ${#files[@]} files"
[ $bad -eq 0 ]
