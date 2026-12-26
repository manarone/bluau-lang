# Scanning UTF-8 in the VM

[The kernel](../../vm/kernel/utf8.blood) uses Blood's SIMD byte searches. On a million bytes of ASCII, `utf8.len`
and `utf8.offset` accounted for 98.8% and 99.65% of their respective scripts' sampled cycles at 408d9b5.

- `len` skips the ASCII prefix, then validates long non-ASCII suffixes before counting character starts in blocks
  of 32 bytes. A range includes every character **starting** in it. When validation fails, the decoder can read
  the rest of the last character beyond the range and report the position of a malformed character.
- `offset` counts positions whose bytes aren't continuations, even for malformed input. Both directions check
  long spans for ASCII first. Counting every span in blocks of 32 alone took 22.7 million cycles on
  the forward ASCII scan and cost 3% on an 11-byte string.
- Short mixed text took 7% more cycles in the first version. Measuring the two calls separately traced the
  slowdown to backward offsets. Small offsets now go straight to a single loop counting character starts.
  For lengths of 8 to 15 bytes, `len` finds the first high bit in the first eight bytes with one word load.

Median of five runs after one warmup on CPU 6 with the default commands and `perf stat -e cycles:u,instructions:u`.
Both bluau builds passed `tools/check-dispatch.py`. Counts include starting the process and building the string.

| Input and operation | Before (M cycles) | After (M cycles) | Upstream (M cycles) | Before → after (ms) |
|---|---:|---:|---:|---:|
| ASCII, len | 303.9 | 11.2 | 805.7 | 61.61 → 4.85 |
| ASCII, offset forward | 597.3 | 11.5 | 737.2 | 119.00 → 5.10 |
| ASCII, offset backward | 504.0 | 11.3 | 809.6 | 100.12 → 5.04 |
| Mixed, len | 101.1 | 10.9 | 151.7 | 22.53 → 4.56 |
| Mixed, offset | 86.5 | 6.6 | 108.4 | 19.58 → 3.77 |
| Short ASCII, len | 108.4 | 101.1 | 114.7 | 23.81 → 22.60 |
| Short ASCII, offset | 185.2 | 151.9 | 120.3 | 38.62 → 32.54 |
| Short mixed, len and offset | 164.1 | 153.8 | 105.5 | 34.43 → 32.40 |

Each script builds the string once, sums the results in a loop and prints the sum.
ASCII repeats `"abc "` 250,000 times and scans 200 times with offsets ±999,990. Mixed repeats
`"text é漢🙂ab"` 65,000 times and scans 35 times. Short ASCII scans `"hello world"` a million times.
Mixed and short ASCII use the last character for `offset`. Short mixed sums `len` and `offset(-4)` for
`"hello 世界"` 500,000 times. The short cases remain above the 0.6x upstream cycle target. Their costs
include a million VM calls.
