# What each release was fuzzed with

One section for each published version, so that a mistake that turns up later can be asked: would that round have found it? The programs can
be made again with `fuzz.py show SOURCE --seed SEED --index N --mode MODE` at the commit of `tests/fuzz` that is given.

Since 2de18f4 a release gets [release.sh](release.sh): all modes, all sources, compared with upstream's interpreter.

## 62fa6c6 (`gc`'s branch, not a release), 2026-12-24: broken off

`tests/fuzz` from 913ef0c to 320ac94, seed h1-gc3, sources `copies`, `crowds`, `fields`, `tables`, `grids`, `hot`, `switches`, `pools`:
shuffle 25,894 programs, leave 25,333 (three settings each), tiers 3,076 (five), native 31,540, lazy 21,640, native-stress 668, stress 624.
Not run: `interpret`, `run`, `texts`, `orders`, `unused` and the mix of all sources. What was unstable in batches wasn't looked at.
Two findings, neither from this commit. One is the order of keys, which is the same as upstream's without collections. The other one is a trap
while machine code is made, in `free_last_use_reg`. 4f6b8d7 and 2de18f4 have it too; it is fixed since. With `bluau -O2`:

```lua
e = 1 a = 8
local d = buffer.create(16)
local function pack()
	buffer.writeu32(d, 0, bit32.rshift(a, math.clamp(e, 0, 1)))
	buffer.writeu32(d, 4, bit32.rshift(a, math.clamp(e, 0, 1)))
end
for i = 1, 100000 do pack() end
```

## 2de18f4, 2026-12-24

7c77999 with the fix for the texts of numbers. `tests/fuzz` at 526bb18, `FUZZ_WITHOUT=numeric`, seeds R1a (`texts`), R1b (`orders`, `unused`,
`texts`) and R1c (all sources). Compared with upstream's interpreter.

| Mode | Programs: R1a, R1b, R1c |
|---|---|
| interpret | 24,700, 28,140, 162,120 |
| run | 23,200, 25,420, 142,760 |
| native | 22,060, 23,340, 66,380 |
| lazy | -, 27,840, 36,640 |
| tiers | -, 700, 5,221 (five settings each) |
| shuffle | -, -, 30,233 |
| native-stress | -, -, 7,088 |
| stress | -, -, 6,277 |

Also 1,500 programs that call the 68 built-in functions from variables, and 1,500 of `numeric` for new differences only.

Not run: `leave`, which this version doesn't have, and the analyzer. Known and accepted: six operations whose numbers differ in the last bit in
machine code (`math.lerp`, `vector.lerp`, `vector.dot` and `//` of vectors), raw bytes in the quotes of a syntax error, and
collections that stay slow after a million objects were alive at once (docs/open-work.md).

## 7c77999, 2026-12-24

`tests/fuzz` at cc422ea, for seed p1 at 564a498. Modes with machine code only, plus `run`.

| Mode | Programs | Seed |
|---|---|---|
| native | 55,120 mixed, 15,000 and 6,000 of `unused` | x1-r3, p1, q1 |
| lazy | 34,060 mixed, 15,000 and 6,000 of `unused` | x1-r3, p1, q1 |
| run | 35,760 mixed | x1-r3 |
| shuffle | 18,231 mixed, 4,000 of `unused` | x1-r3, p1 |
| native-stress | 6,929 mixed, 2,500 of `unused` | x1-r3, p1 |
| tiers | 4,460 mixed, 1,500 and 1,000 of `unused` | x1-r3, p1, q1 |

Not run: `interpret`, `stress`. No difference counted.

Missed: the text of a number can have 25 bytes, which gave a broken string in `tostring` and a wrong text in `table.concat`. No source had
such numbers on purpose. The later round on `port/luau` met one by chance in `interpret`, 1 of 36,480 programs. Since then `texts` finds the
mistake in 144 of 200 programs.

## f902943, 2026-12-24

`tests/fuzz` at b2ad24e.

| Mode | Programs | Seed |
|---|---|---|
| native, lazy | 84,140 and 60,180 | r1-rc, r1x-rc |
| run, interpret | 30,320 and 30,120 | r1x-rc |
| shuffle, native-stress, stress | 5,489, 4,479 and 1,600 | r1-m5, r1x-m5 |
| tiers | 9,534 | r1-m5, r1x-m5 |

`native`, `lazy`, `shuffle` and `native-stress` compared with upstream's machine code then, not with its interpreter.

Missed: `table.sort` skipped a value that fails or calls a metamethod if the order function didn't use it, because no source had such
functions (`orders` has them since then); built-in functions called from a variable behind a branch, in machine code, because upstream's has
the same mistake; and the long texts of numbers.
