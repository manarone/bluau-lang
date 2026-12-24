#!/bin/sh
# Builds both halves of the autocomplete comparison: build/fuzz-complete and build/fuzz-complete-upstream.
set -eu
cd "$(dirname "$0")/../../.."
. tools/env.sh
mkdir -p build
blood build luau.fuzz.complete.main -o build/fuzz-complete
inc=""
for d in Common Ast Bytecode Compiler Config Analysis VM CodeGen Require CLI EqSat; do [ -d "$LUAU_REF/$d/include" ] && inc="$inc -I$LUAU_REF/$d/include"; done
libs=""
for l in CLI.lib Analysis Require Config Compiler Bytecode Ast VM Common; do [ -f "$LUAU_REF/build/libLuau.$l.a" ] && libs="$libs $LUAU_REF/build/libLuau.$l.a"; done
# shellcheck disable=SC2086
"${CXX:-g++}" -std=c++17 -O2 $inc tests/fuzz/complete/upstream.cpp -Wl,--start-group $libs -Wl,--end-group -lpthread -o build/fuzz-complete-upstream
