#!/bin/sh
# Fetches and builds the exact upstream Luau this port follows, for tools/parity.sh to compare against.
set -eu
REV=658989e5a686c2983fc47bbf28c20a4733aef232 # 0.751
REF="${LUAU_REF:-$HOME/.cache/luau-blood-ref/luau}"
if [ ! -d "$REF/.git" ]; then
    mkdir -p "$REF"
    git -C "$REF" init -q
    git -C "$REF" remote add origin https://github.com/luau-lang/luau
    git -C "$REF" fetch -q --depth 1 origin "$REV"
    git -C "$REF" checkout -q FETCH_HEAD
fi
have=$(git -C "$REF" rev-parse HEAD)
[ "$have" = "$REV" ] || { echo "oracle: $REF is at $have, expected $REV" >&2; exit 1; }
cmake -S "$REF" -B "$REF/build" -DCMAKE_BUILD_TYPE=Release -DLUAU_BUILD_TESTS=ON >/dev/null
cmake --build "$REF/build" -j "${ORACLE_JOBS:-8}"
