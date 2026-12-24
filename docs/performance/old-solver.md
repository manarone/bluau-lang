# The older type solver

Area `old-solver`: `analysis/type_infer/`, `analysis/unifier*.blood` (not `unifier2`), `lvalue.blood`, `predicate.blood`,
`txn_log.blood`, `topo_sort_statements.blood`, `type_scan.blood`, `instantiate_small.blood`. Files of `perfsuite analyze old`.

## Numbers

Ratios to upstream 0.751; below 1 is faster. "Now" is commit 22a702c and holds everybody's work, not only this area's. Cycles
were measured on a free core (`lb -x`), both programs in turns, the best of nine runs. "Without startup" subtracts what a file
with `return 1` costs, for both programs.

| File | Instructions, start | Instructions, now | Cycles, now | Cycles without startup | Memory, MB |
|---|---:|---:|---:|---:|---:|
| air | 1.72 | 0.39 | 0.27 | 0.26 | 26.2 -> 21.6 |
| zef | 1.39 | 0.51 | 0.41 | 0.35 | 11.7 -> 11.7 |
| typeset | 1.59 | 0.43 | 0.42 | 0.39 | 14.8 -> 14.4 |
| git | 1.44 | 0.49 | 0.42 | 0.36 | 11.4 -> 11.1 |
| regex | 1.56 | 0.50 | 0.45 | 0.41 | 12.2 -> 12.3 |
| chess | 1.31 | 0.54 | 0.49 | 0.44 | 11.1 -> 10.8 |
| cdx | 1.35 | 0.57 | 0.50 | 0.45 | 10.4 -> 10.3 |
| richards | 1.25 | 0.60 | 0.53 | 0.48 | 9.8 -> 9.8 |
| markdown | 1.28 | 0.58 | 0.54 | 0.52 | 11.5 -> 10.7 |
| **mean** | **1.43** | **0.51** | **0.44** | | |

The goal of 0.6x is met in every file. An empty file takes 0.58x of upstream's cycles. The cycles at the start were only
measured on busy cores (0.94x to 2.22x), so compare the starts by instructions.

## What helped

The change of each commit alone, in instructions. All give upstream's output: replay 0 failures, parity 806 of 806 files in
nonstrict and strict mode.

| Commit | Mean | Change |
|---|---:|---|
| f5eb9d4 | -5.0% (air -7.6%) | Sorting the statements of a block compared texts such as `a.b.c`, built for every variable in the block, and searched each statement for calls again at every level of nesting. Paths are now entries of (parent, name) ids, and `CallFinder` remembers the answer for each statement. |
| 9da9084 | -3.6% (air -6.9%) | A place (`LValue`) had a vector of names that was cloned for each scope, and every variable made a vector of predicates that nearly nobody read. A place is now `Copy`, with an interned path; predicates are built only for conditions, `and`, `or`, `not` and the arguments of `assert`; `TreeNames` finds the name of each identifier once. |
| 27d90cb | -15.8% (air -28.7%) | Logs that keep their memory, with their few changes in vectors that are searched from the start; `lacks` in `type_scan.blood`, which sees in at most 48 steps that a substitution would do nothing; no unification of types that trivially fit; no undo log for arguments that bound nothing; no sets and copies for binding and comparing packs. |
| 2090bf3 | -1.8% (typeset -3.5%) | Signatures that are small trees are instantiated directly, with one copy of the function instead of two and no search for cycles. |

The rest of the way from 1.43x to 0.51x is the work of others: views of syntax nodes instead of clones (1.43x to 1.14x by
itself), the linter's single walk, smaller tables in `Substitution` and `Scope`, the parser, and checking a single file without
copying the store.

## Tried and dropped

- **`any` against a primitive type without unifying.** Upstream normalizes there, which counts towards the limit of the
  normalizer's cache. Skipping it could move the error about that limit. Left out before it was measured.
- **A second scan for small trees** in `instantiate_small.blood`. `lacks` does it with nothing to look for; 50 lines less.
- **`Scope.refinements` as a `SmallMap`**, with paths interned together with their variable so that a place is one number: 0.0%
  in the mean, -1.2% to +1.2% for single files. Most scopes have no refinements, and those that do have few.
- **An image of the builtins** for this solver. Only designed; the area `types` does it for both solvers.

## What to keep in mind

- `is_closed_function` answers false for functions marked `@checked`, because upstream's copy loses the mark and `toString`
  prints it, and for those marked `@deprecated`, because the linter tells by the type whether a call is inside of the function
  that it calls. The second was a regression in 27d90cb: replay and parity passed, only the fuzzer found it.
- Broken expressions that come from the same syntax error have the same number, and count as the same thing when statements are
  sorted. Leaving that out was a regression in f5eb9d4, found by the fuzzer as well.
- `ti_instantiate` skips nothing if the instantiation limit is 48 or less, because then even simple types have to fail.
- `instantiate_small` must make types in the order in which `Instantiation` does, because some output sorts by age. A test
  instantiates every builtin function in both ways and compares each type and pack that is made.
- `types.logs` is a pool. `live_logs` says how many are in use, and a test checks that a call releases all of its own.

## Checked at the end

On f902943 with this area's last fix: replay 0 failures with both solvers; parity 806 of 806 with the old solver in nonstrict
and strict mode; `fuzz.py run analyze` with the old solver, 215,640 runs without a difference. The same seed had 199 before: the
two regressions above, and two ImplicitReturn warnings at the same place in the wrong order. That one is the linter's, and the
build that was checked had a fix for it, which the area `fuzz` lands.

## What is left

Type inference is now spread thin: no function has more than 4% of it to itself. Of the 17 M instructions of richards, most is
startup. At 5b81492 loading the builtins took 10.3 M (parsing 4.3 M, cloning the interface 3.5 M, walks 1.7 M, checking 1.7 M;
upstream 13.5 M). The image that the area `types` is making replaces that.
