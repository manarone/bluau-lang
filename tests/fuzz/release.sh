#!/bin/bash
# release.sh SEED [SCALE]: the round that every release gets, on the binaries in $BLUAU_BUILD (default build/). SCALE 1 takes about an hour.
# All modes, whatever the change was: a mistake in `tostring` once went out because only the modes with machine code had been run.
# Extra sources for what changed go first: FIRST=texts,orders. FUZZ_WITHOUT=numeric leaves out a source that would only find what is known.
cd "$(dirname "$0")" || exit 1
seed=$1; k=${2:-1}; jobs=${JOBS:-6}
run() { # MODE SECONDS SOURCES VARIANTS
    echo "$(date +%H:%M) $1 ${3:-all sources}"
    python3 fuzz.py run "$1" --seed "$seed$5" --time $(($2 * k)) --jobs "$jobs" --reduce 30 --variants "${4:-1}" ${3:+--sources "$3"} 2>&1 | cut -c1-260 | tail -30
}
# mistakes that were in a release once: order functions that fail, built-in functions from variables, long texts of numbers
known=orders,unused,texts
for m in interpret run native; do [ -n "$FIRST" ] && run $m 60 "$FIRST" 1 a; done
for m in interpret run native lazy; do run $m 40 $known 1 b; done
run tiers 90 $known 5 b
run interpret 300 "" 1 c
run run 300 "" 1 c
run native 180 "" 1 c
run lazy 120 "" 1 c
run tiers 400 "" 5 c
run stress 150 "" 1 c
run native-stress 200 "" 1 c
run shuffle 150 "" 1 c
if strings -a "${BLUAU_BUILD:-../../build}/bluau-vm" | grep -q BLUAU_VM_LEAVE; then run leave 200 "" 2 c; else echo "leave: this build doesn't have it"; fi
echo "end $(date +%H:%M)"
