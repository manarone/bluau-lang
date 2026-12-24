# Code generation, first half: from bytecode to optimized intermediate code

Everything in `codegen/` up to lowering: bytecode analysis, translation, the CFG, constant propagation, linear blocks, dead
stores, block order. The second half is in the notes of `codegen-lowering`.

## Numbers

NUMBERS

## What helped

M instructions for zefbench/air.lua with `--codegennull -O2 -t1`, x64. Steps before the merge with the lowering's work and after
it can't be compared with each other.

| Step | Before | After |
|---|---:|---:|
| Instructions know how many operands they have; one table answers what passes ask about commands; removing a use allocates nothing | 3097 | 2769 |
| Constant propagation: facts about instructions in one vector with stamps instead of nine maps, loads by register and kind | 2769 | 2490 |
| Blocks sorted by merging runs; a chain that can't be copied is given up at the first value from outside | 2490 | 2404 |
| Dead stores: bit sets of the registers with something pending, instead of walks over all of them | 2404 | 2366 |
| Commands that name no register or do nothing in a pass are skipped by the table | 2366 | 2132 |
| No dominators: only a debugging dump reads them | 2132 | 2093 |
| Operands are one integer, instructions 36 bytes instead of 64 (with the lowering's work from here on) | 1491 | 1375 |
| One walk for edges and liveness; the predecessors that lowering needs fall out of the search for last uses | 1375 | 1371 |
| One builder and one set of tables for all functions of a module, exits in flat lists | 1300 | 1273 |
| Small unsigned constants found by position instead of by hash; commands that constant propagation ignores aren't copied for it | 1273 | 1261 |
| Known values of table slots by the number of their key, instead of a search through all of them | 1261 | 1256 |
| No waiting for stores in the dead-store pass and in the walk for liveness | 1256 | 1242 |
| Liveness in place, over the words that the function uses; a64 code copied in bulk (with more work on the lowering) | | 1168 |
| Caches cleared only if there is something in them; substitutions looked for only while there is one | 1168 | 1143 |
| Several rare cases tested at once, no sorting to count overlapping slots, last uses found without a call per instruction | 1143 | 1129 |

One builder matters most for files with small functions: git.lua went from 70.7 to 64.7, sarcasm from 15.5 to 12.4. The table
slots were quadratic in the length of a chain: typeset.lua went from 561 to 413. The last step shows in cycles, not here.

## What to know about this code now

- **Stamps instead of clearing.** What a pass knows about a value has the number of the last "something was forgotten" at the
  time (`ConstPropState.clock`). Forgetting everything is one addition, and the next function can use the table as it is.
- **`COMMAND_TRAITS`** in ir_utils.blood is computed from the `match`es next to it. A new command, or a case that starts to do
  something in `visit_vm_reg_defs_uses`, `fold_constants` or `const_prop_in_inst`, has to be added to the list for its trait.
- **Removed instructions have free operands.** A removed store keeps its hint (`has_hint`) and the number of its copy there.
- **`last_use` counts the uses that are still ahead** while dead stores are removed. It gets its real value afterwards.
- **Block order** relies on no two blocks having the same place. Only when lowering gives up does the order of `std::sort` show,
  see `get_abandoned_blocks`.

## What didn't help

- **`op.kind()` through the derived `Ordinal.of`**: it isn't inlined, which made the packed operands 20% slower than the struct.
  A constant table indexed with four bits needs no call and no check.
- **Passing a new instruction, or the array of its operands, to a function**: the parts are written one by one and read back in
  larger pieces, which waits for the stores. It showed as two thirds of the time of `push_inst`. Operands go one by one now.
- **Counting down the remaining uses in `last_use` before the instruction is read**: one narrow store followed by a wide load
  per instruction, 39% of the time of the dead-store pass. The instruction is read first now.
- **`defer` to put a table back** in a function that is called for each block: about 12 instructions of bookkeeping each time.
- **`@inline(always)` on small functions, in a caller that is already large.** The compiler stops inlining there: 330 calls of the
  three instructions of `size_of_bits` are left in `lower_integer_inst`. Splitting the caller helps, another annotation doesn't.
- **The derived `Ordinal.index` in some files.** It is two instructions, and most files inline it. In ir_analysis.blood each
  `COMMAND_TRAITS` lookup was a call, a third of the time of the walk for last uses. `objdump` shows it, a profile only sees the
  caller wait.
- **Two guesses about memory.** Keeping tables between functions raised the peak for air.lua from 54 to 62 MB. Neither freeing the
  tables of the optimizer nor smaller lists of exits changed that. What did was freeing the data about blocks before lowering
  starts: the runtime has one heap, so what stays alive in the middle decides how far it grows.
- **The clones that `f(a, id).field` can make**: there were none in `codegen/`. Its accessors take plain numbers. What did clone
  were constant arrays of strings in both assemblers.
