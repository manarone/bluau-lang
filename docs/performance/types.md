# The data model of the type checker

Area `types`: the type store and what every pass does with it, in `analysis/` (`type_store`, `type`, `type_pack`,
`type_or_pack`, `small_map`, `type_ids`, `type_query`, `type_utils`, `names`, `visit_type`, `map_type`, `substitution`,
`instantiation2`, `clone`, `generalization`), and since then also how a frontend starts (`builtin_image`). It has no
benchmarks of its own: the numbers are those of `perfsuite analyze`.

## Numbers

Against upstream 0.751; below 1 is faster. "Now" is commit d69d2a9 and holds everybody's work, not only this area's. Cycles
were measured on a free core (`lb -x`), both programs in turns, the best of nine runs. The start is commit 14d11c2, whose
cycles were only measured on a busy machine.

| | Instructions, start | Instructions, now | Cycles, now | Memory, now |
|---|---:|---:|---:|---:|
| New solver, 18 runs | 0.48 to 1.11 | 0.15 to 0.41 | 0.10 to 0.33 | 0.30 to 0.71 |
| Old solver, 9 runs | 1.25 to 1.72 | 0.25 to 0.39 | 0.29 to 0.37 | 0.81 to 1.0 |
| A file with `return 1` | 0.46 | 0.09 | 0.14 | 0.8 |
| **Mean of all 28** | **0.99** | **0.29** | **0.25** | **0.60** |

The goal of 0.6x is met in every benchmark; the worst are zef and regex with the old solver, at 0.37x.

**Memory.** Of the 8 to 12 MB of a small run, 7 to 7.5 MB are pages of the program and its libraries, for upstream as well.
With one thread, small files with the old solver stay at 0.86 to 0.95x of upstream. After a check, the store that the
frontend keeps is about half a megabyte.

## What helped

The change of each commit alone, over the 28 benchmarks (without the start for 0c91213). "Cycles" where they were measured on a free core.

| Commit | Instructions | Cycles | Change |
|---|---:|---:|---|
| 0d44817 | -14.5% (a start: -57%) | | **The finished builtins as an array of numbers.** Every run parsed 12 KB of definitions, checked them, and cloned and marked the result. That was 41% of the cycles of a start with the new solver and 46% with the old one. |
| b6be8b5 | -6.4% | -3.0% | Walks: what was seen is in a `NodeSet`, eight keys in place and one hash table for more. Cycles are only looked for by the visitors that want them, and only when a node is met again. A walk ends when its visitor has its answer. |
| 3d15ed1 | -2.5% (old solver -5%) | | `Substitution` had up to five hash maps of four allocations each. `SmallMap` instead, and vertices without edges, which most are, don't go through Tarjan's lists. |
| 0c91213 | -2.0% | -2.9% | Work lists of numbers (`NodeKey`) instead of enums, and `@inline(always)` on the accessors of the store. See "Copying a value that was just written in parts stalls" in the README. |
| c6f1551 | -1.5% | | The table of names is one buffer of text and two lists of numbers, instead of a hash map with a vector for each name. |
| 17d6185 | -1.2% | | Generalization looks at the bounds of a free type directly when no other free type is in them, which is the usual case. |
| a80c877 | -0.6% | | `flatten` copies whole heads, `name_of` remembers its last answers, and predicates look at the options of a union in place. |

## Tried and dropped

- **The builtins as a `const` that the compiler evaluates.** It works: parsing, constraint generation, the old checker,
  cloning and persisting all run at compile time, if they are split so that no constant allocates more than 64 MB. It would
  need no generated file. But a test that needs the constants took 112 s instead of 31 s, and a build with them was killed
  at 2.9 GB on a shared machine with 7 GB.
- **A 16-byte `TypeNode`** (it has 40). Not tried, only estimated: all payloads would have to become ids into pools, which
  changes the patterns of every pass. What was measured lies elsewhere: `add_type`, the one place that copies whole nodes
  all the time, had 1.5% of the failed store forwards.
- **Remembering which types have no generics** while an interface is copied (`finds_generic_type`). The walk is limited to
  500 nested types, and fails beyond that. An answer from memory must not hide that failure, and the bounds needed to prove
  that it doesn't are a lot of code. The walk took 1.7% of all instructions, before `NodeSet` made walks cheaper.
- **Shorter chains when binding** (`bind` to the end of the chain). Following chains takes 0.3%, and the constraint graph
  goes through them link by link.

## What to keep in mind

- **The image.** After a change to the definitions, to how they are registered, or to a struct of the store, run
  `tools/builtin_image.sh`. One test compares the image with new builtins. Another one lists the fields of all structs in it
  without `..`, so it doesn't compile when one is added.
- Reading the image leaves out what only the work on the definitions needed: their arenas, scopes, logs and payloads. Ids of
  types, packs and scopes stay as they were, because some output sorts types by age, and so do the counters that messages
  show.
- `NO_NAME` of a syntax tree is `u32.MAX`. A vector that is indexed by names of a tree has to check for it first: one that
  didn't took all memory for a missing name, and only one case of replay found that.
- `TypeVisitor.wants_cycles` has to be true for a visitor with `cycle` or `cycle_pack`, or `run_visitor` never calls them.
- Replay once ended early for lack of memory while its last lines looked harmless. Check its exit status and the `Total`
  line.

## What is left

- The image still has the 222 scopes that checking the definitions leaves behind for the old solver (48 for the new one),
  stripped to parent and level: 152 KB in every copy of the store. They could go if no type names them, but then the ids of
  all later scopes change, and all comparisons have to run again.
- `TypeStore.tree_names` and `TreeNames` in symbol.blood both remember names of a syntax tree. One of them is enough.

## Asks

- **`frontend`:** with the default number of threads, a single file is still checked by a worker with its own copy of the
  store. Compared with `-j1` that costs 1.2 M of 8.1 M instructions for richards and 2.9 M of 28.2 M for markdown with the
  old solver, and 1 to 2.5 MB of memory. It is the only reason why markdown and regex take more memory than upstream there.
  One item could be checked in the frontend's own store, as with one thread.
