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

`tests/perf/modules.py` writes the projects, and `tools/threads.sh` checks that the number of threads doesn't show.

## How it works

- **One thread** checks the items of the build queue in the frontend's store. After each item but the last, what it leaves is
  copied out, the store goes back to where the item began, and the results go there. So the store has no holes, and a later
  module finds the types of the earlier ones close together.
- **More threads** each have a copy of the frontend's store. A worker puts in the interfaces that an item needs and that it
  doesn't have yet, checks the item, exports the results as a `ModuleImage`, and removes the rest. An interface is imported at
  most once per worker. The frontend's store stays as it is until the end and then gets all images in order.
- Ready items with the longest chain of work behind them go first.
- **Reading** happens on the workers too: a list of names that grows as requires are found. The walk through the graph comes
  after that, on one thread, and finds the modules parsed and traced, so the order of everything visible is as before.
- **Equal modules once.** `bluau-analyze .` has most modules twice, as `./a.luau` and under the absolute name that `require`
  leads to. If text, configuration, environment and requires are the same and neither is in a cycle, the second result is a
  renamed copy of the first.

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
- Wall times on the shared PC are of little use: with a load of 60, six workers were busy 97% of the time and still took twice
  as long per module. CPU time per worker and the share that runs on one thread say more.

## Left

- Scaling. The share that runs on one thread (the walk through the graph, putting the results together, the report) is the
  limit from about six threads on. It has to be measured on a quiet machine.
- An editor's second check of a module: `tests/perf/edit` is being written for it.
