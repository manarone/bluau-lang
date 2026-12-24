#!/bin/bash
# Run from the port root. Never configure or patch the reference tree.
set -euo pipefail
. tools/env.sh
rec=$PWD/tests/golden/recorder
work=$PWD/scratch/gold
mkdir -p "$work"/src
stage=$(mktemp -d "$work/stage.XXXXXX")
trap 'rm -rf "$stage"' EXIT
git -C "$LUAU_REF" archive HEAD | tar -xf - -C "$stage"
(
    cd "$stage"
    GIT_CEILING_DIRECTORIES="$work" git apply --no-index --whitespace=nowarn "$rec/luau.patch"
    test -f tests/Golden.h
    python3 "$rec/instrument.py"
)
rsync -rc --delete "$stage/" "$work/src/"
cmake -G Ninja -S "$work/src" -B "$work/build" -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_CXX_FLAGS_RELEASE="-O1 -DNDEBUG" -DLUAU_BUILD_TESTS=ON
cmake --build "$work/build" -j "$BLOOD_JOBS" --target Luau.UnitTest Luau.CLI.Test Luau.Conformance Luau.GoldenHeap -- -k 0
