# Sourced by bench.sh and parity.sh.
# Preserve the benchmark name, the number of samples and all other output.
mask_samples() {
    LC_ALL=C sed -E '
        s/(time=|Time: )[0-9]+[.][0-9]+s/\1#s/g
        /^\|><\|[^|]*(\|><\|[0-9]+(\.[0-9]+)?([eE][-+]?[0-9]+)?)+\|\|_\|\|$/ {
        s/^\|><\|//
        s/\|><\|[0-9]+(\.[0-9]+)?([eE][-+]?[0-9]+)?/|><|#/g
        s/^/|><|/
    }' "$1"
}
