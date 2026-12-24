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
for bin in "$@"; do
    case $bin in
        bluau) entry=luau.cli.run.main ;;
        replay) entry=luau.cli.replay.main ;; # tests/golden against the real type checker
        bluau-*) entry=luau.cli.${bin#bluau-}.main ;;
        *) entry= ;;
    esac
    if [ -z "$entry" ] || [ ! -d "cli/$(echo "$entry" | cut -d. -f3)" ]; then
        echo "build: unknown command $bin (upstream's luau-NAME is bluau-NAME here)" >&2; exit 2
    fi
    blood build "$entry" -o "build/$bin"
done
