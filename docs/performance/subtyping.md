# Subtyping and the new unifier

Files: `analysis/subtyping.blood`, `analysis/subtyping/`, `analysis/unifier2.blood`, `analysis/replaced_generics.blood`.

## What is asked

Pairs of types in `perfsuite analyze` before this phase. "Outside" are calls of `is_subtype`, the rest are pairs inside of them.

| File | Outside | of those cached | Same type | By kind | Cached | Compared | Unified |
|---|---:|---:|---:|---:|---:|---:|---:|
| new typeset | 108 | 64 | 236 | 106 | 134 | 534 | 1,334 |
| strict typeset | 15,242 | 3,326 | 5,307 | 10,945 | 1,479 | 4,758 | 1,334 |
| new zef | 795 | 189 | 14,871 | 18,146 | 31,108 | 43,647 | 56,155 |
| strict zef | 3,289 | 1,338 | 48,477 | 50,502 | 66,686 | 124,216 | 56,155 |
| strict air | 36,133 | 13,534 | 30,806 | 10,342 | 4,238 | 38,789 | 12,416 |
| new markdown | 428 | 252 | 262 | 109 | 1,866 | 72,517 | 1,209 |

- In strict mode the kinds of the two types settle most calls from outside (a string literal against `string`, a table against
  `table`, anything against `any`), or an earlier answer does.
- A few tests in `markdown` run into the limit of 20,000 pairs, so there the price of one pair decides.
- Before, subtyping had 7.7% of the instructions in the mean (36% of strict zef, 23% of strict markdown), and the unifier 3.6%
  (16% of new zef).

## What helped

Instructions of the whole command, against 14d11c2, before other areas were merged:

| | new zef | strict zef | new markdown | strict markdown | strict typeset | strict air |
|---|---:|---:|---:|---:|---:|---:|
| Answers of twelve bytes, reasons as steps, one table | -7.0% | -10.6% | -2.7% | -4.5% | -3.4% | -1.4% |
| ... and a look before substituting, tables side by side | -10.4% | -12.3% | -4.5% | -6.1% | -3.9% | -2.7% |

- **An answer is flags and two positions** (`Answer`, twelve bytes). A `SubtypingResult` had 88 bytes with three vectors, and was built,
  joined, copied into the cache and dropped for every pair.
- **Reasons are noted, not built.** `AnswerLog` keeps one step of twelve bytes for each thing that upstream does to its table of
  reasonings. `reasoning_of` does it to a real table when a failed result leaves, so the order stays upstream's.
  `Subtyping.holds` is for callers that want yes or no.
- **One table is the cache and the set of pairs under test**, so a pair takes one probe. What the kinds of two types decide is
  not in it.
- **No environment for a test that needs none.** The same type, kinds and known answers come first.
- **One shared list** has the options, parts and heads that nested tests go through, instead of a vector for each.
- **Bounds of generics**: a bound on one side only, or of one plain type, needs no builder, normalization or nested environment.
- **`is_untouched`** looks at up to 64 types before a `Substitution` is set up. Most types have nothing to replace.
- **Properties of two tables side by side**: the next one is nearly always where the last search ended.

## Where it stands

Whole files, `perfsuite analyze` on a free core, cycles against upstream: the mean over 28 commands went from 0.80x to 0.38x, with the
new solver between 0.12x (new air) and 0.41x (new richards). That is the work of all areas of the type checker, state 22e15f8.

Subtyping and the unifier alone, with everything they call, in million cycles (state aae5d0c):

| File | Subtyping, upstream | ours | | Unifier, upstream | ours | |
|---|---:|---:|---:|---:|---:|---:|
| new typeset | 5.2 | 2.1 | 0.40 | 10.8 | 4.5 | 0.42 |
| new zef | 187.6 | 34.1 | 0.18 | 203.9 | 66.0 | 0.32 |
| new git | 1.3 | 0.4 | 0.30 | 9.6 | 3.1 | 0.33 |
| new regex | 0.4 | 0.8 | (14 samples) | 13.3 | 5.9 | 0.45 |
| new markdown | 54.3 | 18.7 | 0.34 | 8.3 | 2.4 | 0.28 |
| new air | 3.4 | 0.0 | (no sample) | 97.5 | 36.3 | 0.37 |
| new cdx | 1.9 | 0.5 | 0.29 | 6.0 | 3.0 | 0.51 |
| new richards | 0.3 | 0.3 | (14 samples) | 3.6 | 2.0 | 0.56 |
| new chess | 9.6 | 3.9 | 0.40 | 11.4 | 5.7 | 0.50 |
| strict typeset | 53.3 | 10.9 | 0.20 | 9.9 | 4.1 | 0.41 |
| strict zef | 1139.5 | 219.2 | 0.19 | 196.2 | 67.0 | 0.34 |
| strict git | 23.7 | 4.3 | 0.18 | 7.0 | 2.6 | 0.38 |
| strict regex * | 35.3 | 8.7 | 0.25 | 16.5 | 6.6 | 0.40 |
| strict markdown * | 48.5 | 16.4 | 0.34 | 6.0 | 1.6 | 0.27 |
| strict air * | 205.1 | 51.6 | 0.25 | 65.8 | 27.5 | 0.42 |
| strict cdx * | 53.9 | 8.2 | 0.15 | 3.3 | 2.6 | 0.80 (16 samples) |
| strict richards * | 8.1 | 2.0 | 0.25 | 3.2 | 1.8 | 0.56 |
| strict chess * | 41.6 | 12.5 | 0.30 | 9.3 | 6.8 | 0.72 (54 samples) |

- The rows with a star are from a run in which perf dropped 60% of the samples, so they are rougher than the others.
- **Not settled:** the unifier in strict cdx and strict chess. Both rest on few samples. The unifier gets the same pairs in both modes, and
  without strict mode it is at 0.51x and 0.50x. For new cdx the table gave 0.61x on 101 samples; a profile with 272 gave 0.51x.
- Since then `Substitution` has become faster (3d15ed1). It had nearly half of the unifier's time in cdx, richards and chess. These
  rows were not measured again after it.

## What didn't

- `ReasonStep` as an enum with a `PathComponent` in it: 48 bytes a step, 3 MB more memory for new zef. As kind, part and number it has 12.
- A set of pairs of its own: the normalizer's `TypePairs` had become the same thing meanwhile.
- Not tried: keeping the memory of a `Subtyping` from one `OverloadResolver` to the next. About 1,000 instructions for each of the
  7,900 calls in strict air is an estimate of 0.15%.

## Measuring this area

- Stacks of 16 KB cut off the callers of deep recursion. Classify a sample by any frame of the area, not by `is_subtype`: that
  mistake made subtyping look half as large.
- `perf` drops samples without a word above the rate that the kernel allows, 2,000 a second on the cloud machines
  (`kernel.perf_event_max_sample_rate`). Take one per 2.5 million cycles, and compare how many arrive with how many should.

## Left

- Profile the unifier in small files again now that `Substitution` is faster. Instantiating the return pack of a generic function was its
  largest part. If it still is, build such a pack directly when its types are the generics themselves.
- `Unifier2` had 880 bytes at the start, mostly maps, and the solver makes one for each constraint. Keep one in the solver and clear it.
- In zef, reducing instances of type functions with mapped generics had about a quarter of what subtyping costs. The answers can't be
  cached because they depend on the environment, but the reduction of an instance with the same arguments could be.

## Asks

Two visible differences, seen in plain `port/luau` 356e8dc. 14d11c2 had neither:

- Frontend: **numbers of blocked types differ from upstream's.** `ItemCounters` in `analysis/frontend/image.blood` gives each module a range of 2^22
  numbers, and they show in messages: strict air prints `*blocked-4198517*` where upstream has `*blocked-4396*`.
- Owner not known: **the output varies from run to run** with `--mode=strict` on `charonvg-rgba-classes.luau`, `charonvg-scene-classes.luau` and
  `charonvg-classes-dir/svg.luau` in `vibemark67/`: two texts for one recursive type. 14d11c2 gave one answer in 16 runs of the
  first. I didn't look for the cause.
