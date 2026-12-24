# Generation: data flow graph and constraint generator

What runs before the new solver: `build_data_flow_graph` and `ConstraintGenerator.run`. Upstream spends 3 to 12% of a new-solver
check in the generator and 1 to 3% in the graph.

## Numbers

Millions of instructions for one graph and one generation, from a driver that repeats just these on both sides (`perfsuite`
can't tell them apart from the solver). "Before" is 14d11c2.

| File | Graph: upstream | before | now | Generation: upstream | before | now |
|---|---:|---:|---:|---:|---:|---:|
| typeset | 36.9 | 36.1 | 10.9 | 68.6 | 51.8 | 21.1 |
| git | 9.9 | 10.2 | 1.9 | 40.9 | 27.2 | 11.8 |
| zef | 7.1 | 6.8 | 1.8 | 47.3 | 33.7 | 14.7 |
| regex | 11.6 | 10.9 | 2.6 | 50.2 | 35.8 | 15.5 |
| air | 84.3 | 53.5 | 19.4 | 419.6 | 274.8 | 110.0 |
| cdx | 4.2 | 4.4 | 0.9 | 22.5 | 15.4 | 6.5 |
| richards | 1.5 | 1.3 | 0.4 | 7.1 | 5.2 | 2.1 |
| chess | 5.0 | 5.0 | 1.2 | 32.0 | 20.4 | 9.0 |
| mean, of upstream | | 0.92x | 0.25x | | 0.70x | 0.29x |

Both together: 0.74x before, 0.29x now. The part of this that came from the parser's smaller tree and the solver's constraint graph
isn't separated. Cycles were only measured on shared cores and not in turns with upstream, so they are an indication: about 0.22x.

Whole checks, this branch against `port/luau` at 9290c4d, millions of instructions with `-j1`. The solver had become so much cheaper
by then that generation was a larger share than at the start:

| File | default | strict | Memory, default |
|---|---:|---:|---:|
| typeset | 174.6 -> 137.7 (-21%) | 219.1 -> 182.2 (-17%) | 21.5 -> 18.9 MB |
| git | 92.9 -> 77.6 (-17%) | 117.8 -> 102.4 (-13%) | 15.6 -> 14.0 MB |
| zef | 527.5 -> 514.7 (-2%) | 1196.7 -> 1187.3 (-1%) | 23.4 -> 21.2 MB |
| regex | 199.6 -> 182.3 (-9%) | 264.9 -> 247.1 (-7%) | 17.5 -> 15.3 MB |
| markdown | 127.6 -> 117.0 (-8%) | 141.0 -> 130.4 (-8%) | 12.0 -> 11.3 MB |
| air | 753.7 -> 664.0 (-12%) | 1352.1 -> 1257.8 (-7%) | 59.5 -> 52.9 MB |
| cdx | 74.1 -> 65.7 (-11%) | 619.3 -> 610.6 (-1%) | 13.1 -> 12.0 MB |
| richards | 31.0 -> 27.3 (-12%) | 39.2 -> 35.5 (-9%) | 10.8 -> 10.2 MB |
| chess | 118.5 -> 109.6 (-8%) | 162.8 -> 154.0 (-5%) | 14.6 -> 12.9 MB |

The mean of the 18 is -9.5%.

## What helped

- **The graph without a map in each scope** (0.28x of its instructions, 0.27x of its cycles). Every variable and property has a
  slot, and one table holds the definition of the innermost open scope. Leaving a scope takes its entries off the end. Before,
  a lookup went from scope to scope with two hash maps in each, and property names were byte strings.
  Refinement keys are the ids of their expressions, so nothing is stored for them, and phis that join the same definitions share
  their operands. The numbers of definitions stayed the same, which made it easy to test: a dump of the graphs of the whole corpus
  (860,810 lines) is identical.
- **No walk over the tree for globals** (part of the 8% that the graph's commit saved in generation). The graph notes the globals.
- **Types of definitions in one table** (`DefTypes`, 10% of generation). A definition has a list of the scopes that give it a type,
  the innermost first, and a scope's id is higher than those of the scopes around it, so one pass over both lists finds the
  closest. Definitions with more than 24 scopes use a hash table.
- **Small scopes**, in the same commit. A `Scope` was 2,168 bytes, nearly all of it empty maps. `RareMap` takes 24 bytes when empty.
- **Vectors by node id** (`NodeMap`, 2.4% of generation, and the solver and the checker don't hash either), and in the generator
  for inferred expressions, bindings and what a local stands for (7%).
- **Refinements that aren't made**: "this place is truthy" is an id with a bit set, not an entry in an arena.
- **Small things** (7%): the recursion check without a location, method calls without a copy of the arguments, table keys that take
  their name from the type they just got.

## What didn't, and what is left

- Dependencies as ranges and smaller `Constraint` values weren't tried: the constraint graph was redesigned by the solver's area at
  the same time.
- The largest single item is `cg_check` itself (about 10%), then memory for vectors with one or two types: the arguments of
  a type function, the head of a pack, the three vectors of a call constraint. That is about 15% of generation.

## Asks

- `types`: a pack head and the arguments of a type function instance as ranges of a pool, which also helps the solver.
- `checking`: `ModuleTypes.names` has the names of the module's tree in the store. `name_of` with it doesn't look at text.
- `frontend`: the answer of several threads can differ from that of `-j1`, and from run to run. See below.

## Seen on the way

`bluau-analyze --mode=strict bench/tests/vibemark67/charonvg-rgba-classes.luau`, on a machine with 4 cores: `-j1` gave the same output
16 times of 16. Without it, the port branch as of 2026-12-24 04:00 gave that output 5 times of 8 and another 3 times, and this branch the other
one 8 times of 8. They differ in how recursive types are written (`'t3 where ..` or `'t1 where ..`) and in the parts of one message.
Compare analyzers with `-j1` until that is settled.
