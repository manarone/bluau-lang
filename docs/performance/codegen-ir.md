# Code generation, first half: from bytecode to optimized intermediate code

Everything in `codegen/` up to lowering: bytecode analysis, translation, the CFG, constant propagation, linear blocks, dead
stores, block order. The second half is in the notes of `codegen-lowering`.

## Numbers

Cycles against upstream 0.751 for `bluau-compile --codegennull -O2 -t1` on the PC (Zen 4), medians. "Before" is `14d11c2`, a
`perfsuite` run. "After" is `796e3be`: 31 runs, for git and chess 101, taking turns with upstream's on a core without builds. This
is the whole command with parser, compiler and lowering, which have become faster as well. About 41 to 58% of its time is spent here.

| Benchmark | Target | Cycles before | Cycles after | Instructions before, M | after, M | Peak memory before, MB | after, MB | upstream, MB |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| air | x64 | 2.41x | 0.48x | 3051 | 1149 | 55.8 | 50.9 | 62.1 |
| air | a64 | 2.19x | 0.47x | 2503 | 1060 | 66.2 | 44.7 | 61.4 |
| typeset | x64 | 2.32x | 0.42x | 1204 | 383 | 37.7 | 28.3 | 39.8 |
| typeset | a64 | 2.13x | 0.43x | 1056 | 367 | 37.4 | 27.9 | 39.7 |
| git | x64 | 1.78x | 0.58x | 160 | 60 | 7.6 | 8.6 | 10.1 |
| git | a64 | 1.73x | 0.57x | 134 | 56 | 7.8 | 8.1 | 10.0 |
| chess | x64 | 1.72x | **0.60x** | 99 | 40 | 5.9 | 6.5 | 8.4 |
| chess | a64 | 1.67x | 0.59x | 81 | 36 | 5.7 | 6.0 | 8.0 |
| sarcasm | x64 | 1.01x | 0.36x | 21 | 7 | 5.7 | 7.1 | 7.7 |
| sarcasm | a64 | 1.02x | 0.38x | 21 | 7 | 5.8 | 6.9 | 7.6 |

chess is on the line: x64 gave 0.604x with 31 runs and 0.596x with 101. Other work on the PC moves a median by about 0.01.

`perfsuite` has five files. Over all 183 files above 2 KB in upstream's benchmarks, on both targets, the mean is 0.49x (at `0fd169a`).
Of the 90 cases that came closest to the goal there, 12 are above 0.6x at `796e3be`, best of 15 runs each: decode.lua a64 0.70,
decode.luau a64 0.69, basic.lua a64 0.67, luau_interp.lua x64 0.67, integer.luau a64 0.66, cdx.lua a64 0.65, regex.lua a64 0.62 and
five at 0.60 to 0.61. These single values move by up to 0.05 between runs.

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
| Facts for one chain of blocks only, room for a module up front | 1138 | 1148 |

One builder matters most for files with small functions: git.lua went from 70.7 to 64.7, sarcasm from 15.5 to 12.4. The table
slots were quadratic in the length of a chain: typeset.lua went from 561 to 413.

The last steps don't show in instructions:

- **Stalls.** A wide load from memory that was just written in narrow pieces waits until all of them are in the cache.
- **Next uses.** When registers run out, both allocators ask for each value when it is needed again, and scanned ahead every time.
  An answer is right until the use that it names, so it is kept. sha3_bit32.lua took 1.96x upstream's cycles on a64 and 1.46x on
  x64, which no benchmark in `perfsuite` showed; it went from 22 to 8 and from 17 to 7 M cycles.
- **Pages.** Each new page of memory costs about 2600 cycles. For air.lua there were 15300, now 12200 (upstream 26000), and for
  decode.luau 1730, now 1410. Facts about values hold for one chain of blocks, but had an entry for every instruction. `reserve` on
  an empty list copies what was in it before, so the list of instructions was copied for every function larger than all before.
  In the last measurement air.lua takes 7 to 9% fewer cycles than before this step and typeset.lua at least 9%. git.lua and
  chess.lua gained nothing.

## What to know about this code now

- **Stamps instead of clearing.** What a pass knows about a value has the number of the last "something was forgotten" at the
  time (`ConstPropState.clock`). Forgetting everything is one addition, and the next function can use the table as it is.
- **`COMMAND_TRAITS`** in ir_utils.blood is computed from the `match`es next to it. A new command, or a case that starts to do
  something in `visit_vm_reg_defs_uses`, `fold_constants` or `const_prop_in_inst`, has to be added to the list for its trait.
- **Removed instructions have free operands.** A removed store keeps its hint (`has_hint`) and the number of its copy there.
- **`last_use` counts the uses that are still ahead** while dead stores are removed. It gets its real value afterwards.
- **Facts about values** (`ConstPropState.find_facts`, `claim_facts`) are in a hash table for the current chain. Ask for the place
  again after recording something about another instruction: the table can have grown.
- **`NextUses`** relies on instructions not changing while they are lowered. `optimize_memory_operands_x64` runs before that.
- **`has_cached`** has to be set by whatever puts something into a cache of `ConstPropState`. Commands in `leaves_caches_alone`
  don't set it, so a case that starts to use a cache has to leave that list.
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
  three instructions of `size_of_bits` are left in `lower_integer_inst`. Smaller callers might help, which I haven't tried.
- **The derived `Ordinal.index` in some files.** It is two instructions, and most files inline it. In ir_analysis.blood each
  `COMMAND_TRAITS` lookup was a call, a third of the time of the walk for last uses. `objdump` shows it, a profile only sees the
  caller wait.
- **Comparing the tags of 32 registers at once** when a block takes them from its predecessors. The compiler made no vector code of
  it, and `propagate_tags_from_predecessors` went from 15 to 29 M instructions (x64) and from 14 to 35 M (a64). Taken back.
- **One entry of facts per instruction, with room for more**: the table had to grow and be copied in the middle of a chain, and
  most of it was new pages.
- **Two guesses about memory.** Keeping tables between functions raised the peak for air.lua from 54 to 62 MB. Neither freeing the
  tables of the optimizer nor smaller lists of exits changed that. What did was freeing the data about blocks before lowering
  starts: the runtime has one heap, so what stays alive in the middle decides how far it grows.
- **The clones that `f(a, id).field` can make**: there were none in `codegen/`. Its accessors take plain numbers. What did clone
  were constant arrays of strings in both assemblers.

## What is left

In the order of what I expect. The gains are estimates, unless they say measured.

- **a64 is further from the goal than x64**: air, git and chess take 0.70 to 0.73x of upstream's instructions, on x64 0.66 to 0.69x.
  The largest function there is the loop of the lowering with what is inlined into it, 124 of 1052 M in air.lua (measured). Of the
  six cases at 0.65x or above, five are a64.
- **Lists for liveness that grow by copying** when linear blocks are added (`in_regs`, `out_regs`, `def_regs`). 1260 of the 12200
  new pages of air.lua come from lists that grow in `try_create_linear_block` (measured), and these are probably most of them. About
  1% for large functions.
- **Room for the x64 code**: `CODE_BYTES_PER_WORD` is too small for air.lua, whose buffer still grows by copying (850 pages). Less
  than 1%.
- **Fewer walks over the instructions.** Edges and liveness, constant propagation, dead stores, last uses and lowering each go over
  all of them, and on large functions each walk loads them into the cache again. Finding last uses while dead stores are removed
  would save one, 26 of 1052 M instructions, but stores are removed after their uses were seen.
- **Tags of predecessors with real vector instructions** (`std.simd`), after the attempt above. At most 2%.

git.lua and chess.lua have many small functions. In git.lua no function of this half takes more than 5% of the cycles, so there is no
single thing to fix.

## Asks

- `codegen-lowering`: is there a way to shrink the a64 lowering, and do `lower_integer_inst` and `lower_bluau_runtime_inst` matter
  enough to split them, so that small functions are inlined again?
- Blood: `@inline(always)` that doesn't stop at large callers, or a warning when it does, and a derived `Ordinal.index` that is
  inlined everywhere.
- tests/golden/README.md counts 13 unsupported cases for IrBuilder.test.cpp and none for IrLowering.test.cpp, `replay` says 14 and 4.
