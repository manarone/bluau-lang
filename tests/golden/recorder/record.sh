#!/bin/bash
# Rebuild the recorder and regenerate every committed result from upstream.
set -euo pipefail
cd "$(dirname "$0")/../../.."
. tools/env.sh
export PYTHONDONTWRITEBYTECODE=1
rec=tests/golden/recorder
work=scratch/gold
test -x "$LUAU_REF/build/luau-analyze" || { echo "Run tools/oracle.sh first" >&2; exit 2; }
"$rec/build.sh"
"$rec/run.sh"
for pass in 1 2 3; do
    python3 "$rec/analyze.py" "$work/cli.$pass"
done
python3 "$rec/pack.py"
# Only replace the existing recordings after all processes and validation pass.
rm -f tests/golden/*.jsonl
cp "$work/out/"*.jsonl "$work/out/README.md" tests/golden/
cp "$work/unstable.txt" "$rec/"
