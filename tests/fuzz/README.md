# Fuzzing against upstream

`fuzz.py` generates programs, runs each through one of our commands and through upstream's, and keeps every program on which
they differ. It needs Python 3.10 or later, our commands in `build/` and upstream's in `$LUAU_REF/build`. `BLUAU_BUILD` names another folder for ours.

```sh
. tools/env.sh
tools/build.sh
tests/fuzz/fuzz.py run analyze --time 300 --reduce 20      # 300 seconds, shrink the first example of each finding
tests/fuzz/fuzz.py run run --seed 7 --count 5000           # programs 0 to 4999 of seed 7
tests/fuzz/fuzz.py run tiers --variants 5 --time 600       # machine code that is made while a program runs
tests/fuzz/fuzz.py recheck -v                              # what was found before: does it still differ?
```

A program depends only on its source, its seed and its number, so `--seed` and `--count` repeat a run exactly.

## Modes

| Mode | Compares | Notes |
|---|---|---|
| `ast` | `bluau-ast` | |
| `binary`, `text` | `bluau-compile --binary`, `--text` | all of `-O0..2`, `-g0..2`, `-t0..1` in turn |
| `codegen` | `bluau-compile --codegenasm`, `--codegenir`, `--codegenverbose` | the four targets in turn |
| `run` | `bluau` | as without a flag: what runs a lot is compiled while it runs |
| `interpret` | `bluau --no-codegen` | |
| `stress` | `bluau-vm` with `BLUAU_VM_STRESS=1`, which checks the heap at every safe point | tables may list their entries in another order |
| `native`, `lazy` | `bluau --codegen-cold`, `--codegen-lazy` | every function in machine code, or those that run a lot |
| `shuffle`, `native-stress` | `bluau-vm --codegen` with `BLUAU_VM_SHUFFLE=1` | the memory of the VM moves whenever machine code calls a helper; the second also checks the heap |
| `leave` | `bluau-vm --codegen` with `BLUAU_VM_LEAVE=N` | machine code leaves to the interpreter at every N-th guard, which must not change anything |
| `upstream` | upstream's `luau --codegen-cold` with its own interpreter | what differs may be a mistake in the code generator that ours comes from |
| `tiers` | `bluau-vm` | the same program interpreted, compiled up front and compiled after 0 to 100 calls and iterations, also with `BLUAU_VM_STRESS` and `BLUAU_VM_SHUFFLE` |
| `analyze` | `bluau-analyze` | both solvers, default and strict mode, with and without `--annotate` |
| `complete` | autocomplete at up to 60 positions of a file, plain and with something typed there | `complete/build.sh` builds both sides |
| `require` | `bluau` on a folder of modules with configuration files | |
| `config` | `bluau-analyze` on such a folder | |

All modes with machine code compare with upstream's interpreter, not with its machine code: a mistake that ours took over from there would
look right.

`--all` gives every program every combination of flags, `--variants 5` five of them, `--variant=FLAGS` only that one. Flags and
environment variables behind a `|` are for our command alone: `--variant="-O2 | --codegen-lazy BLUAU_VM_THRESHOLD=1"`.

`release.sh SEED` runs all modes with all sources, as every release needs it.

## Programs

| Source | File | What it makes |
|---|---|---|
| `grammar` | `grammar.py` | random syntax after upstream's `fuzz/luau.proto`, with scopes, so that most names are bound |
| `broken` | `broken.py` | short programs of lists in lists with one to three broken tokens, for the recovery of the parser |
| `inferred` | `inferred.py` | programs with few names and annotations that change types from other scopes, and show what was inferred |
| `typed` | `typed.py` | programs in which most expressions have the type that is wanted, for the type checker |
| `typefuns` | `typefuns.py` | user-defined type functions that build, change, share and print types, also with wrong arguments |
| `runtime` | `runtime.py` | programs that run: shared tables, functions and coroutines that interfere with each other |
| `chaos` | `chaos.py` | any operator, metamethod, closure and loop on a few shared variables, each statement in a `pcall` |
| `hot` | `hot.py` | functions that get hot, and then an odd argument, a new metatable, another environment or a collection |
| `loops` | `loops.py` | loops without calls on numbers, arrays and fields, that meet something unexpected in the middle: for the fast versions of loops in machine code |
| `frames` | `frames.py` | functions that enter each other through calls, pcall, coroutines and metamethods, several levels deep |
| `calls` | `calls.py` | small functions that call each other with too few or many arguments and results, while the function behind a call site changes |
| `switches` | `switches.py` | coroutines that are resumed again and again and protected calls, with something unusual at some of the rounds |
| `orders` | `orders.py` | order functions for `table.sort` that compute more than their answer needs, which fails or can be seen for some elements |
| `unused` | `unused.py` | every built-in function, operator and loop with results that nobody uses or only on some paths, and arguments that fail or can be seen |
| `numeric` | `numeric.py` | operations on numbers, vectors and buffers with random and extreme values, shown to the last bit, before and after they are machine code |
| `small` | `small.py` | many small functions without calls and loops, called from everywhere, which meet metamethods, nil and errors after a while |
| `pools` | `pools.py` | elements of tables that are read and written while other tables, closures and coroutines are made, grow and shrink |
| `copies` | `copies.py` | many live tables from the same few constructors, each changed in its own way, while others of all sizes die |
| `crowds` | `crowds.py` | large numbers of coroutines that are created, end, fail, wait and are collected, while others run |
| `texts` | `texts.py` | numbers with texts of 1 to 25 bytes, and strings around the sizes at which they are kept in another way, in every function that takes a string |
| `events` | `events.py` | functions of the table and base library whose arguments have metamethods that count, fail or change something, in several forms |
| `grids` | `grids.py` | loops over arrays and rows of a matrix, with neighbours, limits near 2^31, fractions, and rows that are missing, short, frozen or shared |
| `fields` | `fields.py` | objects of a few classes, and tables from library functions, whose fields come, go and move while the same instructions access them |
| `missing` | `missing.py` | every library function with too few arguments, after code that leaves values in the registers |
| `sorts` | `sorts.py` | sorting by random order functions, also bad ones |
| `tables` | `tables.py` | tables from every source that grow, shrink and are copied, with every key read back in several ways |
| `scenario` | `scenarios.py` | templates aimed at risky places, with random parameters |
| `nested` | `mutate.py` | very deep and very long programs, around the limits |
| `corpus` | | upstream's scripts and the snippets in its unit tests, unchanged |
| `mutant`, `mixed` | `mutate.py` | mutations of the corpus and of generated programs |
| `project`, `broken-project` | `projects.py` | folders of modules with `.luaurc` and `.config.luau` |

Programs that run count down a fuel counter, never print an address or a time, and keep strings and tables small.

## What counts as a difference

Every byte of stdout and stderr, and the status. Also a trap, a run 15 times as long as upstream's and memory of more than
four times upstream's. A difference is looked at again before it counts:

- `names`: only the names of cyclic types differ, or upstream gives several answers and ours has the same errors at the same
  places. Upstream goes through maps of pointers there, see [differences.md](../../docs/differences.md).
- `unstable`: upstream's answer changes from run to run and none of 41 runs matches ours.
- `collector timing`: upstream's answer changes with some garbage in front of the program.
- `stack depth`: with `BLUAU_VM_LEAVE`, and only with it, the stack overflows at another call. A fast call that leaves is a real call,
  which needs a frame.
- `upstream crash`, `upstream timeout`, `out of memory`: there is nothing to compare, but ours still must not crash. The first is saved as well.

The files go to `scratch/fuzz/MODE/SIGNATURE/`, up to 100 examples for each kind of difference: the program, both answers and
`*.min.luau`, the shrunken program. `scratch/fuzz/all.jsonl` has a line for whatever wasn't the same, also for what doesn't count, with all
it takes to make the program again. `scratch/fuzz/stats.jsonl` has the numbers of every run, and `fuzz.py stats` adds them up for
each build.

## After a finding

```sh
tests/fuzz/fuzz.py check analyze FILE --variant="--solver=old" -v       # compare on one file
tests/fuzz/fuzz.py reduce FILE --time 60 > small.luau                   # shrink it further, or with --loose
tests/fuzz/fuzz.py case analyze small.luau --variant="--solver=old"     # upstream's answer as a regression test
tests/fuzz/fuzz.py recheck --prune                                      # forget what is fixed
```

`case` prints an entry for [found_tests.blood](../../cli/analyze/found_tests.blood). Batches of programs share one process of
each command. A finding whose name starts with `batch` only shows up together with the programs in front of it.
