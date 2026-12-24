# Normalization and simplification

`analysis/normalize.blood`, `analysis/normalize/`, `analysis/simplify.blood`, `analysis/simplify/`. State: 2026-12-24, a20e9a5.

## Where it stands

Millions of cycles that this area takes in a run of the analyzer, one thread, upstream and ours. The share of the area comes from
samples with call graphs, so what it calls (sets, allocation) counts too. The last column says how many samples in the area a
row rests on: below about 20 it is good for the order of magnitude only.

| File | Upstream | Ours | Ratio | Samples | | File | Upstream | Ours | Ratio | Samples |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| markdown strict | 22.3 | 12.5 | 0.56 | 49/22 | | git strict | 17.5 | 5.3 | 0.30 | 99/40 |
| richards strict | 4.4 | 2.1 | 0.47 | 62/10 | | zef strict | 291.5 | 87.6 | 0.30 | 526/156 |
| markdown | 19.1 | 8.3 | 0.44 | 76/31 | | cdx strict | 620.2 | 160.1 | 0.26 | 1653/1507 |
| chess strict | 9.3 | 4.0 | 0.43 | 22/24 | | zef | 131.2 | 32.0 | 0.24 | 257/87 |
| cdx | 12.5 | 5.1 | 0.41 | 29/9 | | air | 19.6 | 4.0 | 0.20 | 64/11 |
| richards | 2.2 | 0.8 | 0.37 | 28/7 | | chess | 7.5 | 1.4 | 0.18 | 23/8 |
| air strict | 95.2 | 34.5 | 0.36 | 251/99 | | regex | 20.7 | 2.5 | 0.12 | 65/13 |
| regex strict | 37.7 | 13.1 | 0.35 | 98/48 | | git | 9.2 | 1.0 | 0.11 | 31/6 |
| typeset strict | 14.4 | 4.8 | 0.33 | 41/11 | | **mean** | | | **0.29** | |
| typeset | 6.8 | 2.1 | 0.31 | 37/4 | | **sum** | 1342 | 381 | **0.28** | |

The old solver spends 0.0 to 0.3% of its instructions here.

These files hardly use some operations, so nine generated scripts stress one kind each, in strict mode: overloaded functions 0.45x,
generics 0.32x, type functions 0.28x, negations 0.25x, inferred parameters 0.25x, tagged unions 0.22x, optional values 0.21x, unions
of string singletons 0.18x, intersections of tables 0.14x. Type functions and tables rest on fewer than ten samples of ours, the
others on 17 to 455. Their output equals upstream's with both solvers.

## What it is asked

Counted with a log of every call. Per file, `normalize` answers 140 to 37,000 calls from its cache, mostly for primitives, and
normalizes 100 to 36,000 types. `is_inhabited(never)` is asked up to 121,000 times. Simplification mostly gets `never | T` and
`unknown & T`. Two things were expensive:

- **Types that never end.** Normalizing `A & T`, where `T` is a generic, makes new tables with new intersections in them, until the
  recursion limit. Upstream unrolls that again for every property looked up on such a type. In strict cdx, 124 of 276 checks of
  inhabitance ended at a limit, with 672,000 pairs of types related. It was 66% of that file's instructions.
- **Unions and intersections that grow one type at a time** (zef): each step looks at all pairs again.

## What helped

Instructions, `perfsuite analyze`, each against `port/luau` at the time.

| Change | strict cdx | zef | Mean of 28 |
|---|---:|---:|---:|
| 5aef2cb: relate a pair once, no allocation per pair, no question for type variables, tables merged in one pass | -20.1% | -3.1% | -1.3% |
| a20e9a5: checks of inhabitance recall the types that earlier ones simplified (`analysis/normalize/recall.blood`) | -16.3% | 0.0% | -0.6% |

Recalling must not show, and upstream's limits do: a type that is too complex is reported. So the normalizer still runs for real and
only takes simplified types from an earlier check, which cost neither fuel nor recursion nor cache entries. The conditions are at
the top of recall.blood. A log of the answer, the fuel left and the sizes of the caches for 471,520 queries on the corpus, 1,153 of
which hit a limit, is the same with and without it. **Whoever changes a type that others may know, while a module is checked,
has to count it in `TypeStore.changes`**; `set`, `bind`, `give_type` and the unifier do.

## What didn't help

- **Remembering whole expansions** (the steps of a check with their cost in fuel, depth and cache entries): -38% on strict cdx, but
  not exact. Cached work on types that the expansion itself had made was not charged again, so limits were hit later than upstream
  hits them. The output of the corpus was the same; only the log showed it. Recalling replaced it.
- **`normalizer.normal(id).field` clones** (ffc9e75): only loops, and calls that take a closure, clone. Methods of the whole type,
  arguments, single ids and `.len()` don't. Three functions were affected, and no file changed by 0.1%.
- **regex.lua**, the worst file of the new solver when this began, was never here: 1.4% of its instructions, 5.4% in strict mode.

## What is left

Nothing that the goal needs. In order of what I would do:

1. **`wip/normalize-id-tables`, written but not measured.** One word of filter bits in `TypeIds` in place of the hash that only the
   set cache reads: scans of small sets are 3 to 4% of zef and strict cdx. A table of 16-byte entries for the caches keyed by a type
   or a pair, in place of `Map`. And `union_type` and `intersection_type` go from two plain types straight to their cached set:
   building and finding it is about a tenth of a file full of overloads. It needs `type_key` renamed, and all the checks.
2. **More hits for recalling.** Strict cdx recalls 7,300 types and still makes 20,500. For 4,200 of those the earlier one had been
   retired because a cache got to know it, and what hangs below a retired type is then new as well.
3. **A smaller `NormalizedType`.** It is about 300 bytes with ten vectors, nearly always empty, that are set up and dropped each time.
   The simple parts fit in a few words. It is spread evenly over the profile, so measure first.

## Measuring

- Compare two of our builds with `-j1`. With threads, the names of recursive types can differ from one run to the next.
- Exactness of the limits doesn't show in the output of the corpus. Log every query from outside (answer, `fuel.left`, sizes of the
  caches) in two `--dev` builds and compare the logs.
- `tools/parity.sh analyze` with `--mode=strict` reports `tests/conformance/events.luau`: 40 long types, cut off at the end, call a
  recursive type `t3` where upstream calls it `t9`. The code from before this work prints the same.
