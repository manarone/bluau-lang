#!/bin/bash
# Compares bluau-vm with upstream's luau, script by script: stdout, stderr and exit status, byte for byte.
#
#   cli/vm/compare.sh [FILE...]     without FILE, every script in the upstream checkout
#
# SHOW=1 prints the first differing lines, T=SECONDS sets the time limit per file
# (default 20), VERBOSE=1 lists every result, and BLUAU_VM names another build of bluau-vm. A file that upstream times out on is
# skipped; one it answers differently each time (timings, addresses, pointer-ordered output) counts as unstable when none of
# six runs match.
set -u
here=$(cd "$(dirname "$0")/../.." && pwd)
. "$here/tools/env.sh"
ref="$LUAU_REF/build/luau"; ours="${BLUAU_VM:-$here/build/bluau-vm}"
if [ $# -eq 0 ]; then
    mapfile -t files < <(find "$LUAU_REF" -path "$LUAU_REF/build" -prune -o \( -name '*.luau' -o -name '*.lua' \) -print | sort)
else
    files=("$@")
fi
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
pass=0; bad=0; skipped=0; unstable=0
upstream() { (cd "$dir" && timeout "${T:-20}" "$ref" "$base") >"$tmp/$1.out" 2>"$tmp/$1.err" </dev/null; echo $? >"$tmp/$1.status"; }
same() { cmp -s "$tmp/$1.out" "$tmp/$2.out" && cmp -s "$tmp/$1.err" "$tmp/$2.err" && cmp -s "$tmp/$1.status" "$tmp/$2.status"; }
for f in "${files[@]}"; do
    f=$(realpath "$f"); dir=$(dirname "$f"); base=$(basename "$f")
    upstream a
    if [ "$(cat "$tmp/a.status")" = 124 ]; then skipped=$((skipped + 1)); echo "SKIPPED $f"; continue; fi
    (cd "$dir" && timeout "${T:-20}" "$ours" "$base") >"$tmp/b.out" 2>"$tmp/b.err" </dev/null; echo $? >"$tmp/b.status"
    verdict=same
    if ! same a b; then
        verdict=DIFFERS
        for _ in 1 2 3 4 5; do
            upstream c
            if same c b; then verdict=same; break; fi
            same a c || verdict=UNSTABLE
        done
    fi
    case $verdict in
        same) pass=$((pass + 1)); [ "${VERBOSE:-0}" = 1 ] && echo "same $f"; continue ;;
        UNSTABLE) unstable=$((unstable + 1)) ;;
        *) bad=$((bad + 1)) ;;
    esac
    echo "$verdict $f (exit $(cat "$tmp/a.status") vs $(cat "$tmp/b.status"))"
    if [ "${SHOW:-0}" = 1 ]; then
        diff -a "$tmp/a.out" "$tmp/b.out" | head -6 | cut -c1-200
        diff -a "$tmp/a.err" "$tmp/b.err" | head -6 | cut -c1-200
    fi
done
echo "compare: $pass same, $bad differ, $unstable unstable, $skipped skipped, ${#files[@]} files"
[ $bad -eq 0 ]
