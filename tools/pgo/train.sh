#!/bin/bash
# Runs instrumented commands on the training set and merges what they counted into one profile.
#
#   tools/pgo/train.sh BIN_DIR OUT.profdata
#
# BIN_DIR has bluau, bluau-compile, bluau-ast and bluau-analyze, built with `blood build --pgo generate`. tools/build.sh
# --release does that. The training set is scripts/ and must not contain programs that the benchmarks measure.
#
# Every workload counts the same in the profile, however long it runs. Otherwise the loop of the interpreter, with its
# billions of steps, would make the parser and the type checker look like code that hardly ever runs.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
[ $# -eq 2 ] || { sed -n '2,5p' "$0" | sed 's/^# \{0,1\}//' >&2; exit 2; }
bin=$(cd "$1" && pwd)
out=$(realpath "$2")
raw=$(mktemp -d)
trap 'rm -rf "$raw"' EXIT
workloads=()

# run WORKLOAD STATUS COMMAND...: a profile is useless if the command failed, so any other status stops the training
run() {
    local workload=$1 expected=$2 status=0
    shift 2
    [[ " ${workloads[*]-} " == *" $workload "* ]] || workloads+=("$workload")
    LLVM_PROFILE_FILE="$raw/$workload.%m.profraw" "$bin/$1" "${@:2}" >/dev/null 2>"$raw/stderr" </dev/null || status=$?
    [[ ",$expected," == *",$status,"* ]] || { echo "train: status $status from $*" >&2; head -5 "$raw/stderr" >&2; exit 1; }
}

sources=("$here"/scripts/*.luau)
[ -z "${PGO_SOURCES:-}" ] || read -ra more <<<"$PGO_SOURCES"
for f in "${sources[@]}"; do
    run interpret 0 bluau --no-codegen "$f"
    run machine-code 0 bluau --codegen "$f"
    run machine-code 0 bluau "$f" # compiles what turns out to be hot
done
# bluau is built without LTO, so it can't use what the other commands count in the parser and the compiler. This makes it load all
# scripts without running them.
for f in "${sources[@]}"; do printf 'local function _()\n%s\nend\n' "$(<"$f")"; done >"$raw/load.luau"
for _ in 1 2 3; do run load 0 bluau --no-codegen "$raw/load.luau"; done
for f in "${sources[@]}" ${more[@]+"${more[@]}"}; do
    run compile 0 bluau-compile --null --only-parse "$f"
    for flags in "--null -O1" "--null -O2" "--binary -O2 -g2" "--text -O1"; do
        # shellcheck disable=SC2086
        run compile 0 bluau-compile $flags "$f"
    done
    for flags in "--codegennull --target=x64" "--codegennull --target=a64" "--codegenasm --target=x64"; do
        # shellcheck disable=SC2086
        run codegen 0 bluau-compile $flags -O2 -t1 "$f"
    done
    run ast 0 bluau-ast "$f"
    # status 1: the file has type errors
    run check 0,1 bluau-analyze -j1 "$f"
    run check 0,1 bluau-analyze -j1 --mode=strict "$f"
    run check-old 0,1 bluau-analyze -j1 --solver=old "$f"
done
run check 0,1 bluau-analyze -j4 "${sources[@]}"
run check-old 0,1 bluau-analyze -j4 --solver=old "${sources[@]}"

cd "$raw"
largest=0
declare -A total
for w in "${workloads[@]}"; do
    llvm-profdata merge -o "$w.profdata" "$w".*.profraw
    total[$w]=$(llvm-profdata show "$w.profdata" | awk '/^Total count:/ { print $3 }')
    [ "${total[$w]}" -gt 0 ] || { echo "train: $w counted nothing" >&2; exit 1; }
    [ "${total[$w]}" -le "$largest" ] || largest=${total[$w]}
done
inputs=()
for w in "${workloads[@]}"; do inputs+=("-weighted-input=$(((largest + total[$w] / 2) / total[$w])),$w.profdata"); done
[ -z "${PGO_KEEP:-}" ] || cp ./*.profdata "$PGO_KEEP"
llvm-profdata merge -o "$out" "${inputs[@]}"
