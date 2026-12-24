# Fuzzing against upstream

`fuzz.py` generates programs, runs each through one of our commands and through upstream's, and keeps every program on which
they differ. It needs Python 3.10 or later, our commands in `build/` and upstream's in `$LUAU_REF/build`.

```sh
. tools/env.sh
tools/build.sh
tests/fuzz/fuzz.py run analyze --time 300 --reduce 20      # 300 seconds, shrink the first example of each finding
tests/fuzz/fuzz.py run run --seed 7 --count 5000           # programs 0 to 4999 of seed 7
tests/fuzz/fuzz.py recheck -v                              # what was found before: does it still differ?
```

A program depends only on its source, its seed and its number, so `--seed` and `--count` repeat a run exactly.

## Modes

| Mode | Compares | Notes |
|---|---|---|
| `ast` | `bluau-ast` | |
| `binary`, `text` | `bluau-compile --binary`, `--text` | all of `-O0..2`, `-g0..2`, `-t0..1` in turn |
| `codegen` | `bluau-compile --codegenasm`, `--codegenir`, `--codegenverbose` | the four targets in turn |
| `run` | `bluau` | stdout, stderr and status |
| `stress` | `bluau-vm` with `BLUAU_VM_STRESS=1`, which checks the heap at every safe point | tables may list their entries in another order |
| `native`, `lazy` | `bluau --codegen-cold`, `--codegen-lazy` | every function in machine code, or those that run a lot |
| `shuffle`, `native-stress` | `bluau-vm --codegen` with `BLUAU_VM_SHUFFLE=1` | the memory of the VM moves whenever machine code calls a helper; the second also checks the heap |
| `analyze` | `bluau-analyze` | both solvers, default and strict mode, with and without `--annotate` |
| `complete` | autocomplete at up to 60 positions of a file, plain and with something typed there | `complete/build.sh` builds both sides |
| `require` | `bluau` on a folder of modules with configuration files | |
| `config` | `bluau-analyze` on such a folder | |

`--all` gives every program every combination of flags, `--variant=FLAGS` only that one.

## Programs

| Source | File | What it makes |
|---|---|---|
| `grammar` | `grammar.py` | random syntax after upstream's `fuzz/luau.proto`, with scopes, so that most names are bound |
| `inferred` | `inferred.py` | programs with few names and annotations that change types from other scopes, and show what was inferred |
| `typed` | `typed.py` | programs in which most expressions have the type that is wanted, for the type checker |
| `runtime` | `runtime.py` | programs that run: shared tables, functions and coroutines that interfere with each other |
| `chaos` | `chaos.py` | any operator, metamethod, closure and loop on a few shared variables, each statement in a `pcall` |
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
- `upstream crash`, `upstream timeout`, `out of memory`: there is nothing to compare, but ours still must not crash. The first is saved as well.

The files go to `scratch/fuzz/MODE/SIGNATURE/`, up to four examples for each kind of difference: the program, both answers and
`*.min.luau`, the shrunken program. `scratch/fuzz/stats.jsonl` has the numbers of every run, and `fuzz.py stats` adds them up for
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
