# Source this before running `blood` in this repository: . tools/env.sh
export PATH="$HOME/.blood/bin:$PATH"
# Unoptimized builds of the other debug backend overflow 8 MB of stack in two tests of modules that require each other
# (RequireCyclicTypeOnlyExportNonTableReturn). Release builds run them in 2 MB.
export BLOOD_DEV_BACKEND=x64
# Several checkouts build at once on one machine, so keep each one small.
export BLOOD_JOBS="${BLOOD_JOBS:-4}"
export LUAU_REF="${LUAU_REF:-$HOME/.cache/luau-blood-ref/luau}"
