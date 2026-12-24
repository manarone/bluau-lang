#!/bin/bash
set -euo pipefail
. tools/env.sh
work=$PWD/scratch/gold
cd "$work/src"
for pass in 1 2 3; do
    for solver in new old; do
        export LUAU_TRACE=$work/$solver.$pass
        : >"$LUAU_TRACE"
        args=(--fflags=true)
        if [[ $solver == old ]]; then args=(--fflags=DebugLuauForceOldSolver,true); fi
        for target in UnitTest CLI.Test Conformance; do
            echo "$pass $solver $target"
            "$work/build/Luau.$target" "${args[@]}"
        done
    done
done
