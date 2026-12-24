# The table library, sorting and iteration

Files: vm/tablib.blood, vm/sort.blood, vm/order.blood, vm/baselib.blood, vm/vmops.blood, and the arms FORGPREP, FORGLOOP and
LENGTH in vm/execute.blood.

## What helped

Instructions per operation, with a loop around it and less the empty loop, before, after, and upstream.

| Operation | Before | After | Upstream |
|---|---:|---:|---:|
| `local a, b, c = table.unpack(t)` | 815 | 242 | 398 |
| `f(table.unpack(t, 2, 9))` | 1574 | 658 | 1123 |
| `table.insert(t, v)` | 293 | 183 | 143 |
| `t[#t + 1] = v` | 271 | 218 | 146 |
| `#t`, full array | 85 | 60 | 45 |
| `table.remove(t)` | 883 | 456 | 459 |
| `table.move` of 1000 elements | 31750 | 6940 | 6290 |
| `table.pack(1, 2, 3)` | 1708 | 1216 | 1000 |
| `for k, v in t`, 10 elements | 970 | 878 | 687 |

- **Order functions as formulas** (vm/order.blood). Most order functions compare a field or two. Such a function is read once as
  terms of a single argument (`a.name`) and decisions about them. The terms are evaluated once per element, and the sort asks the
  decisions instead of calling the function. It makes the same comparisons in the same order, because that decides where equal
  elements end up. Sorting 2,000 numbers by `a < b`: 379 to 12 M cycles, upstream 207. Anything that could have an effect or
  fail starts the sort again with real calls.
- **Other order functions run in the loop of the interpreter.** `table.sort` is a state machine that stops for each comparison,
  and RETURN goes on with it. A comparison needs no nested loop and no new call frame.
- **Numbers and strings without an order function** are sorted by integer keys, by rank in runs of 16 and then by merging from
  both ends. Nothing branches on a comparison. Another algorithm is fine because equal elements are identical; NaN and zeros with
  different signs go the slow way. A string's key is its first 8 bytes after the prefix that all of them share.
- **No call frame** for table functions in their usual cases (`Vm.quick_table`). A case that could fail or run other code takes the
  regular path, which then raises the error.
- **`unpack` and `select` directly from FASTCALL** for any range in the array part and any number of results. Upstream only does that
  for `unpack(t)` and `unpack(t, 1, n)` with all results.
- **`table.length`** moves the cached boundary by one inline, which is what `t[#t + 1] = v` needs.

## What didn't help

- Evaluating the order function with a small interpreter of its own, without a frame: 30 instructions per opcode, 0.87x upstream's
  cycles. The formula replaced it.
- In FORGLOOP, giving the slow path fewer arguments or letting it fall through to the common reload. The registers that LLVM moves
  around in this arm come from pressure in the fast path, not from the call.

## Found on the way

- Upstream checks the collector in FORNLOOP, FORGLOOP, JUMPBACK and JUMPX. Ours doesn't, so a library function that allocates
  without checking could let garbage grow without a limit: a loop of `table.clone` took 194 MB instead of 6. `table.clone`
  checks now.
