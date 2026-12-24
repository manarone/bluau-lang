# Many modules, and the frontend

One thread on both sides, on a core of its own on machine 1 (2026-12-24, on `port/luau` 4e4a344). The projects have 200 modules
of about 240 lines, given by their absolute path; `corpus200` is 200 of upstream's scripts.

| | M cycles upstream | ours | new solver | old solver |
|---|---:|---:|---:|---:|
| `print("hello")` | 17 | 3.1 | 0.18x | 0.48x |
| flat | 2848 | 773 | 0.27x | |
| shared utilities | 4195 | 1147 | 0.27x | 0.39x |
| corpus | 6639 | 1729 | 0.26x | 0.33x |
| layers | 3476 | 1059 | 0.30x | 0.47x |
| chain | 2245 | 708 | 0.32x | 0.39x |
| star | 2957 | 948 | 0.32x | |
| cycles | 2000 | 678 | 0.34x | |

Memory is 0.57 to 0.97x of upstream's. Most of this comes from the type checker itself, see the notes of the other areas. What
this area added is below.

With several threads on both sides, new solver, ours / upstream's at the same `-j`. On the PC with a load of 28 to 38, best of 3:

| | cycles -j1 | -j2 | -j4 | -j8 | wall -j1 | -j2 | -j4 | -j8 | memory -j1 | -j8 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| flat, 500 modules | 0.40x | 0.37x | 0.35x | 0.38x | 0.40x | 0.37x | 0.31x | 0.35x | 0.55x | 0.59x |
| layers | 0.38x | 0.42x | 0.42x | 0.42x | 0.36x | 0.39x | 0.35x | 0.35x | 0.43x | 0.78x |
| shared utilities | 0.39x | 0.38x | 0.40x | 0.38x | 0.40x | 0.36x | 0.37x | 0.25x | 0.38x | 0.49x |
| corpus | 0.29x | 0.27x | 0.33x | 0.27x | 0.28x | 0.27x | 0.29x | 0.23x | 0.65x | 0.51x |

Our own wall time with 8 threads is 0.21 to 0.40x of that with one.

An editor: `tests/perf/edit` checks a project with full type graphs, and then changes one of 5 files 40 times and checks it
again. Median of a step, on machine 1:

| 200 modules | marking it as changed, instructions | checking it again, instructions | cycles | memory added, MB: upstream | ours before | now |
|---|---:|---:|---:|---:|---:|---:|
| layers | 0.46x | 0.41x | 0.32x | 4.9 | 56 | 1.0 |
| shared utilities | 0.64x | 0.41x | 0.29x | 1.6 | 12 | 0.3 |
| corpus | 0.61x | 0.40x | 0.34x | 4.9 | 14 | 0.5 |
| chain | 0.69x | 0.41x | 0.31x | 12.7 | 249 | 8.8 |

400 edits end with exactly the same store as 40.

`tests/perf/modules.py` writes the projects, and `tools/threads.sh` checks that the number of threads doesn't show.

## How it works

- **One thread** checks the items of the build queue in the frontend's store. After each item but the last, what it leaves is
  copied out, the store goes back to where the item began, and the results go there. So the store has no holes, and a later
  module finds the types of the earlier ones close together.
- **More threads** each have a copy of the frontend's store. A worker puts in the interfaces that an item needs and that it
  doesn't have yet, checks the item, exports the results as a `ModuleImage`, and removes the rest. An interface is imported at
  most once per worker. The frontend's store stays as it is until the end and then gets all images in order.
- Ready items with the longest chain of work behind them go first.
- **How many threads** follows the work that can be done at the same time: all expressions but those in the longest chain of
  modules that require each other, 800 for each thread. Reading goes by the text, estimated from the files that were read so far.
  A thread costs 0.5 to 1 ms to start, for its copy of the store, and because all threads then free memory more slowly.
- **Reading** happens on the workers too: a list of names that grows as requires are found. The walk through the graph comes
  after that, on one thread, and finds the modules parsed and traced, so the order of everything visible is as before.
- **Equal modules once.** `bluau-analyze .` has most modules twice, as `./a.luau` and under the absolute name that `require`
  leads to. If text, configuration, environment and requires are the same and neither is in a cycle, the second result is a
  renamed copy of the first.

- **An edited module** gets a new result, and the old one has to go. What a check leaves is a *region*, a row in each pool of
  the store. It is counted: a module has it as its result, a fragment was checked in it, or another living region was checked
  against it. One that nobody needs becomes a free range, and the next result moves down into the lowest range it fits into.
  Only the results of the check that has just ended move, before anybody has seen their ids. With full type graphs the public
  interface is a region of its own, so a module that isn't checked again for a while keeps only that alive.
- **Only reports.** `bluau-analyze` asks for nothing but the messages (`FrontendOptions.reports_only`). Each thread writes those of a
  module right after its check, through `FrontendCallbacks.report`. Only interfaces that other modules need are copied out, and
  the frontend's store gets nothing from the workers.
- **Definitions** have a table for each module, which is in the store while the module or a fragment of it is checked.

Why results don't depend on threads is in the comment at the top of analysis/frontend/image.blood. In short: imported types are
frozen, sorting by age goes by item, and numbers of free types come from a range for each item and are translated at the end.

## What helped

- **One thread in the frontend's own store**, without a copy of it, a thread pool, or a second import of each interface, and
  leaving without giving the memory back: a small file from 0.23x to 0.18x of upstream's cycles, with the old solver from 0.61x
  to 0.48x. Together with the next point, projects take 3 to 18% fewer cycles, and a chain of modules as many as before with
  the new solver.
- **Remembering what is known about files.** Resolving a require looks at the same folders again and again. Asking once for
  each path, and once for each relative path from a folder, avoids most of that. With this and the point above, the kernel
  executes a third fewer instructions for us (98 M to 63 M on shared utilities). The two weren't measured apart.
- **Equal modules once:** 41% fewer instructions for `bluau-analyze .` on the layered project, 0.24x of upstream's.
- **Cutting the store back after each module** halved the memory when it was new.
- **Regions** end the growth with each edit, for 1 to 7% more instructions in a check after an edit. Part of that is giving the
  old result back, which didn't happen before.
- **Separate places for the interface and the rest of a result.** Old interfaces that somebody still needs lie apart, with gaps
  too small for a whole result: the chain grew by 80 MB instead of 8.8.
- **Only reports.** Putting the results of all threads together was the largest part that only one thread could do: 23 of 225 ms
  with 4 threads on the flat project, 22 of 116 ms with 8 on the one with shared utilities. Without it, with 8 threads, the wall time
  goes from 0.54 to 0.35x of upstream's on the flat project, and memory from 0.98 to 0.78x on the layered one.
- **The links between modules in a list of their own.** Marking a module as changed took each `SourceNode` out of the list of
  modules and put it back, and looked up each name. Now it follows numbers: 0.46 to 0.69x of upstream's instructions instead of
  1.0 to 1.1x. What is left is mostly the benchmark reading its counters.

- **As many threads as the work is worth.** On the PC with a load of 20, default number of threads, ms on the clock with `-j1` /
  always all threads / now: 200 modules of a few lines 13.4 / 7.8 / 8.5, 5 normal modules 6.1 / 7.3 / 5.4, one large module next to
  199 tiny ones 100 / 99 / 99. The tiny modules went from 0.72 to 0.56x of upstream's cycles.

## Found on the way

- The first version imported the whole closure of an item's requires each time and went back to the builtins. That is the
  simplest way to have the same state every time, but cost 8% on chains and 15% on layered projects. Keeping the interfaces and
  comparing by item instead costs 0.4 to 2%.
- Subtyping reasons are kept in the order of upstream's hash table, and paths with a reduction were hashed by the number of the
  type. The errors came out in another order when a worker had imported other modules. Found by the `type-functions` agent;
  parity can't see it, as upstream varies there too. `BLUAU_SHUFFLE` was made to find such things without luck.
- The linter only looks for deprecated things if the store knows that there are any, so images carry that along.
- Definition ids have to start again with each module. When they went on, the tables that they index grew with the project, and
  took 7% of all instructions at 200 modules.
- A worker that prefers items whose requires it has imported already saves next to nothing: 1.3% fewer instructions came with it,
  but as many on projects that hardly import anything. Taken out again.
- Wall times on the shared PC are of little use: with a load of 60, six workers were busy 97% of the time and still took twice
  as long per module. CPU time per worker and the share that runs on one thread say more.

- The first version of the free ranges was ordered by the arenas in them. What is left of a range can have none, so two ranges
  could overlap. A build in which the store starts with a large free range, so that every result has to move, passes golden
  replay, parity and `tools/threads.sh`.

## Left

- With 8 threads, reading files ahead takes 10 to 20 ms, and the walk through the graph, the plan and the start 5 to 10.
- An old version of an interface stays as long as another module that was checked against it isn't checked again. Upstream frees it
  and leaves the pointers behind.
- With the old solver and full type graphs, the interface isn't a region of its own.

## Asks

- `cli/compile`: `bluau-compile` with many files could read and compile them on several threads, like `load_sources` in
  analysis/frontend/load.blood, and print in order. Upstream does it on one thread. Not tried.
