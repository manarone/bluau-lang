# The table library, sorting and iteration

Files: vm/tablib.blood, vm/sort.blood, vm/order.blood, vm/baselib.blood, vm/vmops.blood, and in vm/execute.blood the arms
FORGPREP, FORGLOOP and LENGTH and those of the special instructions for `table` and the base library.

## Where it stands (2026-12-24)

Cycles relative to upstream, the 35 benchmarks of `bench/` for this area, least of 5 runs, at 772bb70. **The goal of 0.6x is reached for
sorting, `concat`, `remove` and `insert` in the middle, and not for the rest.** The machine was busy, so a single number can be off by 10%
and more. "Before" is the state at the start of this phase. "Now" has the work of all areas in it.

| | Before | Now | At most 0.6x |
|---|---:|---:|---|
| Interpreter, mean cycles | 1.31x | 1.08x | 3 of 35: `TableSort` 0.40, `insert_index` 0.44, `concat` 0.47 |
| Interpreter, mean instructions | 1.48x | 1.21x | |
| Machine code, mean cycles | 1.50x | 0.94x | 3 of 35: `TableSort` 0.38, `concat` 0.47, `remove` 0.55 |
| Machine code, mean instructions | 1.52x | 0.99x | |

Memory: 24 MB instead of upstream's 38 for `LargeTableSum`, 136 instead of 210 for `TableMove_same_table`, 83 instead of 70 for
`table_rehash`, and otherwise 1 to 2 MB more, which is what the program itself takes.

Instructions for one operation in the interpreter, without the loop around it:

| Operation | Before | Now | Upstream |
|---|---:|---:|---:|
| `local a, b, c = table.unpack(t)` | 815 | 220 | 398 |
| `f(table.unpack(t, 2, 9))` | 1574 | 658 | 1123 |
| `table.insert(t, v)` | 293 | 153 | 143 |
| `table.insert(t, 1, v)` | 1428 | 454 | 545 |
| `t[#t + 1] = v` | 271 | 208 | 146 |
| `#t`, full array | 85 | 60 | 45 |
| `table.remove(t)` | 883 | 387 | 459 |
| `table.move`, 5 elements | 1088 | 601 | 567 |
| `table.move`, 1000 elements | 31750 | 6940 | 6290 |
| `table.pack(1, 2, 3)` | 1708 | 999 | 1000 |
| `table.clone`, 10 elements | 1390 | 790 | 694 |
| `table.clear(t)` | 251 | 94 | 93 |
| `table.create(10, 1)` | 1264 | 593 | 649 |
| `table.find` of a table | 822 | 400 | 301 |
| `table.isfrozen(t)` | 431 | 237 | 187 |
| `typeof(v)` | 232 | 53 | 70 |
| `rawget(t, k)` | 243 | 145 | 93 |
| `rawset(t, k, v)` | 537 | 209 | 147 |
| `for k, v in pairs({})` | 385 | 176 | 378 |
| `for k, v in pairs(t)`, 10 elements | 1145 | 876 | 928 |

Sorting in the interpreter, millions of cycles:

| | Before | Now | Upstream |
|---|---:|---:|---:|
| 2,000 numbers by `a < b` | 377 | 12 | 204 |
| 2,000 objects by a field | 293 | 13 | 168 |
| 2,000 objects by two fields | 370 | 87 | 217 |
| 6 numbers by `a > b`, 40,000 times | 113 | 38 | 70 |
| 3,000 strings | 106 | 26 | 104 |
| 3,000 numbers | 45 | 22 | 55 |
| 10,000 numbers, 100 times | 293 | 77 | 324 |
| 100 numbers, 10,000 times | 76 | 43 | 93 |
| 12 strings, 100,000 times | 178 | 70 | 116 |

## What helped

- **Order functions as formulas** (vm/order.blood). Most order functions compare a field or two. Such a function is read once as
  terms of a single argument (`a.name`) and decisions about them. The terms are evaluated once per element, and the sort asks the
  decisions instead of calling the function. It makes the same comparisons in the same order, because that decides where equal
  elements end up. **A script must not be able to tell the difference,** so the function is called after all if any term of any element
  could fail or call a metamethod, also a term that isn't used or belongs to another path, or if it reads the table that is being
  sorted. The same goes for an interrupt hook, single steps and breakpoints.
- **Other order functions run in the loop of the interpreter.** `table.sort` is a state machine that stops for each comparison,
  and RETURN goes on with it. A comparison needs no nested loop and no new call frame.
- **Numbers and strings without an order function** are sorted by integer keys, by rank in runs of up to 16 and then by merging halves
  from both ends. Nothing branches on a comparison. Another algorithm is fine because equal elements are identical; NaN and zeros
  with different signs go the slow way. A string's key is its first 8 bytes after the prefix that all of them share.
- **No call frame** for table functions in their usual cases (`Vm.quick_table`). A case that could fail or run other code takes the
  regular path, which then raises the error.
- **Special instructions** for `unpack`, `insert`, `create`, `clear`, `typeof`, `rawget`, `rawset`, `rawequal`, `rawlen` and
  `getmetatable`, which the loader puts in place of their FASTCALL. They skip the CALL after it as well.
- **`pairs` and `ipairs` as part of the loop.** The loader joins their CALL with the FORGPREP after it. That instruction checks that the
  function is the original one.
- **`table.length`** moves the cached boundary by one inline, which is what `t[#t + 1] = v` needs.
- **`clear` writes one field after the other in all elements,** which the compiler turns into `memset`.

## What didn't help

- Evaluating the order function with a small interpreter of its own, without a frame: 30 instructions per opcode, 0.87x upstream's
  cycles. The formula replaced it.
- In FORGLOOP, giving the slow path fewer arguments or letting it fall through to the common reload. The registers that LLVM moves
  around in this arm come from pressure in the fast path, not from the call.
- `table.find` with eight elements at a time and no branch between them. The compiler makes half of it vector instructions and builds
  their operands one by one: 8% more instructions in `table_find_types`, 21% in `TableFind`.

## Why the rest is above 0.6x

- **A library call that isn't a FASTCALL** (`remove`, `move`, `pack`, `clone`, `find`). Instructions of one iteration of a loop with
  one call, 38 of them for the empty loop, traced at 8320ccc:

  | | Total | In `Vm.run` | In the library | 0.6x upstream |
  |---|---:|---:|---:|---:|
  | `table.isfrozen(t)` | 274 | 209 | 65 | 132 |
  | `table.remove(t)` | 420 | 224 | 196 | 295 |
  | `table.move`, 5 elements | 638 | 307 | 331 | 360 |
  | `table.clone`, 10 elements | 636 | 224 | 412 | 436 |

  `Vm.run` alone takes from half to more than all of what 0.6x allows: four dispatches, the CALL arm, and loading `code`, `k` and `regs`
  again. Without a cheaper CALL there are 50 to 210 instructions left for `remove`, `move` and `clone`, and none for `isfrozen`.
- **Loops.** One element of `for k, v in t` takes 70 instructions in FORGLOOP and those of the body. As interpreter.md shows, a loop with
  a dispatch per opcode stays above 0.6x.
- **Machine code** runs the table functions through requests to `serve_machine_code`. For `table.clear(t)` that is 135 of 320
  instructions, and reading the operands and finding the function another 150; clearing the table takes 28.

## Asks

- Machine code: `MC_CALL` spends 73 instructions in `machine_code_start` after each call that `quick_table` did. It could resume
  where it was, because no frame changed.
- Interpreter and calls: a cheaper CALL of library functions, see above.
- Tables: `lookup_types` and `set_types` (1.6 to 2.8x) are among these benchmarks, but their time is in the access paths.

## What stands in for a function of the script

Nothing here may leave out a call or an error that a script can see. Checked on 2026-12-24, by reading and by comparing with upstream:

| What | Why it can't be seen |
|---|---|
| The formula of an order function (vm/order.blood) | Every value of every element is plain before the sort starts, and none is of the sorted table; else it is called |
| Other order functions | Called for each comparison of upstream. `debug.traceback`, `debug.info`, `isyieldable`, yields and the depth of nested sorts are upstream's |
| `Vm.quick_table`, `pairs` and `ipairs` with their loop | The function has to be the original one, and anything with a metamethod that upstream would call takes the regular path |
| `foreach`, `foreachi` | Unchanged: each call is a call |

The comparison: 311 generated programs with 400 calls each to the functions of `table` and the base library. The metamethods of their
arguments count, fail or change something, and each table is searched, extended and shrunk after the call. The calls are fast calls,
calls of a local, through `pcall`, from order functions and from metamethods, in six modes, some of them stressed. The same programs do
find the two mistakes that this branch had: `table.pack` losing its field `n`, in 25 of 25 programs, and formulas leaving out errors,
in 8 of 25. They are the source `events` of the fuzzer now.

What was left differed only in the order of `pairs`: 1 of 1,506 runs, 3 of 366 on the next build, and 12 of 240 stressed ones. That is the
timing of the collector (docs/differences.md), checked for the ones that weren't stressed: with a large global buffer in front, which
keeps the collector from starting by itself, none of 366 runs differs. In two of the three programs behind them upstream gives our
answer as well, only less often (1 against 5 of 2,000 runs, 17 against 66 of 300). The third didn't differ again in 1,460 runs.

## Found on the way

- Upstream checks the collector in FORNLOOP, FORGLOOP, JUMPBACK and JUMPX. Ours doesn't, so a library function that allocates
  without checking could let garbage grow without a limit: a loop of `table.clone` took 194 MB instead of 6. `table.clone`
  checks now.
- `tests/fuzz/sorts.py` sorts by random order functions, also by those that contradict themselves, fail or record what they compare.
  **1.7 million of its programs didn't find that formulas left out errors and metamethods** (ef66bf8 to 772bb70), because it never made a
  function that computes something without using it. A fuzzer only covers what its generator can write down. The source `orders`
  makes such functions.
