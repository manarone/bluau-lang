# The constraint solver

`analysis/constraint_solver/`, `constraint_graph.blood`, `constraint_functions.blood`, `overload_resolver.blood` and
`generalization.blood`. Owner of this file: the `solver` area.

**The order in which constraints are dispatched decides the inferred types, so it must not change.** Every change here was
checked against that; see "Checking the order".

## Where it stands

Our cycles / upstream's with the new solver, on a free core, original and final binary in one run (2026-12-24):

| | air | regex | zef | typeset | git | cdx | chess | markdown | richards | Mean |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Before | 0.75 | 0.95 | 0.68 | 0.81 | 0.76 | 0.70 | 0.77 | 0.65 | 0.70 | 0.75 |
| After | 0.11 | 0.20 | 0.26 | 0.31 | 0.26 | 0.33 | 0.28 | 0.36 | 0.39 | 0.26 |
| Before, strict | 0.80 | 0.83 | 0.61 | 0.63 | 0.72 | 0.42 | 0.77 | 0.58 | 0.62 | 0.65 |
| After, strict | 0.17 | 0.27 | 0.21 | 0.31 | 0.28 | 0.22 | 0.30 | 0.37 | 0.37 | 0.27 |

Instructions went from 0.90x to 0.34x (strict 0.83x to 0.33x), memory from 0.69x to 0.59x (strict 0.61x to 0.53x). **These are the
gains of all areas together.** What the solver's own changes gave is in the next table. In the original binary the solver was
74% of the cycles on air and 77% on regex, where upstream's was 70% on air.

## What helped

Millions of instructions with the new solver, for the files where it matters most.

| Change | air | regex | zef | Mean of nine |
|---|---:|---:|---:|---:|
| The graph as bits, and a queue of what is ready | 4327 -> 1670 | 797 -> 678 | 1297 -> 1090 | -25.7% |
| Generalization stops early and has plain walks | -1.6% | -17.1% | -12.9% | -6.6% |
| Leaf types skipped, positions guessed | -1.4% | -0.2% | -0.3% | -0.7% |
| One copy per pair of types, lists in a pool | -6.3% | -0.4% | -0.2% | -1.3% |
| `NodeSet` instead of several sets | -0.6% | -2.4% | +0.2% | -0.9% |

- **Dependencies are bits.** `copyDependenciesToReachableTypes` makes types wait for all that another one waits for. On air
  that inserted 4,626,266 pairs, of which 17,741 were new. Unblocking took 44% of the whole type check, and 41% of upstream's. A
  type now has sorted words of 64 constraints with two bits for each, "waits for it" and "is in its list of dependents". Copying is a few
  operations per word. Only the order of a constraint's dependents is visible (it decides the order of generalization), so
  those stay lists in insertion order. An entry whose bit is gone keeps its place, and counts again when the bit comes back, as
  upstream's do.
- **A queue of what is ready.** Each pass asked every unsolved constraint whether it still waits: 1,062,013 questions for 48,206
  attempts on air, 692,828 for 6,171 on regex. The graph now sets and clears a bit when the count of blockers gets to or leaves
  zero. The next set bit at or after the current position is what the scan would have found.
- **Generalization.** To find how one free type is used, upstream walks the whole function each time. When the type was seen in
  both polarities and isn't waiting to be visited, nothing about it can change, so the walk stops: 85% of the 535 searches on zef
  end that way. The second condition matters. A type can be found as positive and then as mixed, is visited twice, and
  `use_count` counts both.
- **One copy is enough.** A type remembers where its constraints were copied to, until it gets a new one. A solved constraint
  leaves both types at once, so the copy stays complete. That isn't so for a type that was shifted to another (`was_unlisted`):
  it goes on waiting for solved constraints, and upstream copies those again, which blocks the target for good. So those are
  always copied.

## What didn't help

- **Fewer lists for the types that a constraint waits for.** A constraint can be in a type's list twice without harm, so the second
  list and its search could go. No gain on modules made for it (16,000 calls in one table, 16,000 calls of one method), and +0.2% on
  the nine files. Reverted.

## Growth

Modules made of thousands of calls or uses of one value, or of chains of functions, grow about linearly. Where each constraint can
change each type (`p.f1(p), p.f2(p), ..` in one table, called `blocked_union` here) the cost grows as the square, and upstream's as
the cube: 250 such elements take it 43,900 M instructions and us 594 M.

## Checking the order

Add a hash of the dispatched ids, of the types and packs that each one unblocks, and of which are generalized, to the solver
before and after the change, and compare them over the corpus. The solver after the first change of the table, and after the first
four, has the same hash as the original for 1,610 runs with 5,998,014 steps. The fifth only replaces sets, and was checked by
replay and by comparing reports. Reports alone would miss a different order that happens to print the same.

On an 8 GB machine, run the tests of `analysis/` a few files at a time. Some of the frontend's need more than 3 GB, and the whole
package at once gets killed without a word about failures.

## What is left

Under `solve_group`, most is work of other areas: unifying and substituting for calls, reducing type functions, and `Subtyping`
for `pick_bound`. Nothing in this area is a hot spot any more. What I would do next:

- **Attempts that fail.** Not examined further than counting: 13% (typeset) to 73% (git) of all attempts fail. On git `HasProp` has
  2,190 attempts for 144 that succeed. When nothing is ready, a pass with `force` tries the unsolved constraints from the start until
  one works, and the next such pass tries the same ones again. Only `Reduce` and `Simplify` look at `force`. So the others may be
  skipped if they waited for a type before and still do, but not if they only waited for constraints. The hash of the order above
  has only successful steps in common then, so it needs a variant without the failed attempts.
- Marks by type id instead of sets in `find_types_with_polarity`, as `InstanceWalk` has them. It had 4% of zef before `NodeSet`.
- Upstream's rule that a solved constraint copies what a type waits for to all types in its bounds makes the graph dense where many
  constraints can change one type (`blocked_union` above): n constraints times n types. Only sharing one set between types that
  wait for the same constraints would change that. It takes real programs that need it to be worth it.

## Asks

- `generation`: `ConstraintGraph.add_dependencies_of(start, end, target)` does what `cg_depend` does in a loop, by words. It is tested, but nothing
  uses it yet.
