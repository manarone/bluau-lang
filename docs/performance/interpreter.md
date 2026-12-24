# Interpreter loop

Area: vm/execute.blood. State: 2026-12-23. The goal of 0.6x upstream's cycles is not reached; the numbers are in README.md and
programs.md. This file has what was measured so far.

## Comparing two builds

**Two builds differ in cycles by luck as well.** Any edit of `Vm.run` moves its code, and where that lies in memory costs cycles:

- *The dispatch block*, 40 to 60 bytes that all opcodes go through. What matters is how much of it is in its first 64-byte line. Copies of
  one binary in which only this block was moved, least cycles of 8 alternating runs, for three binaries:

  | Bytes in the first line | Extra cycles |
  |---|---:|
  | all | 0, varying by 2% |
  | 40 | 1 to 3% |
  | 24 | 3 to 9% |
  | 9 | 9 to 11% |

- *The arms.* Measured by the `build` area: with every arm at the start of a line the interpreter took 0.94 of the cycles over 13 programs, while
  moving only the dispatch from 41 bytes in the first line to all of it changed nothing (1.005).

So compare cycles only between builds in which both are aligned (see tools/build.sh), and otherwise trust differences in instructions more.
`tools/check-dispatch.py` tells about the dispatch block, not about the arms. All comparisons of builds in this file, also those with
the dispatch at the same place, have the luck of the arms in them.

Upstream doesn't depend on it: with its interpreter moved by 0, 16, 32 and 48 bytes it takes 0.98 to 1.01 of its cycles. It has a jump of
its own at the end of each opcode, 251 in all, so the build we compare with is neither lucky nor unlucky.

On the shared machine, cycles vary by 10% and more from run to run. **The least of several runs is no way out**: with 8 and with 14 alternating
runs, the least cycles of one and the same build in `n-body` were 2,982 and 3,645 million. Use `tests/perf/loops/cycles.py`, which compares the
builds round by round and takes the median, and give it a copy of the first build as a control. Cycles in this file that are the least of
8 to 24 runs can be off by several percent for single programs; decisions that rest on them alone are marked.

## When the loop runs out of registers

The loop slowed down in two steps on the evening of 2026-12-23. Cycles against 356e8dc with every build's dispatch block moved to the
same place, mean of `spectral-norm`, `pcmmix`, `3d-cube` and `fannkuch-redux`, `--no-codegen`, least of 8 alternating runs:

| | Cycles | Instructions | Stack accesses in the dispatch block |
|---|---:|---:|---:|
| cccebec | 1.02x | 1.00x | 0 |
| a98a81b, with coroutines in one loop (8d9d0f8) | 1.06x | 1.09x | 3 |
| 3267a5b, with five commits of the table library | 1.15x | 1.05x | 1 |

Each arm was fine by itself. What they need together is more than the processor's registers, and then the compiler keeps variables of the
loop on the stack, also for opcodes that have nothing to do with the new arms. `tools/check-dispatch.py` fails on that. It is a sign, not
a measure: `v-late` and `v-range` below had one such access and lost nothing by it.

**It is gone since b57e015**, without a commit aimed at it: 143.3 instructions per iteration of a loop of arithmetic, as on 356e8dc, where
3267a5b had 154.3, and no stack access in the dispatch. Probably the smaller arms of d1d56b6 freed the registers; that commit was not
measured alone.

What repairs it if it comes back (tested on 3267a5b: instructions 1.06x to 1.00x, cycles 1.10x to 1.02x): in arms that several opcodes share,
and in the check for special opcodes after the match, take the opcode with `std.u32.black_box(insn) & 0xff` instead of `insn & 0xff`.
Otherwise the compiler keeps the opcode in a register from the dispatch on. In CALL, let `quick_native` and `quick_string` set `done` and
leave the match, as `quick_table` does. On 6c0b5e4, where the loop has enough registers, the same change gains nothing (+0.07%
instructions over 15 programs, between -1.3 and +1.7%), so it isn't in the code.

Not a sign: an arm that calls something and goes on with `continue`. 356e8dc has about 44 such places.

## What loading the views again costs

An arm that has used all of the VM leaves the match, and the loop then loads `code`, `k` and `regs` again: 38 instructions up to the dispatch,
counted by stepping through 3267a5b. `regs` takes 15 (`slice_mut` tests for overflow, the length, an empty Vec and shared storage), `code`
10, `k` 9, the checks for special opcodes and single steps 2 each.

- **It is cheap in cycles.** A loop of MUL, ADD, ADDK and FORNLOOP takes 143 instructions and 45 to 47 cycles per iteration. If MUL leaves the match
  although it needn't, that is 184 instructions and 48 to 52 cycles: 41 instructions for 3 to 5 cycles (24 alternating runs, 6c0b5e4). Nothing waits
  for these loads. In code that keeps the processor busy it can be more, 7 cycles at 6 instructions per cycle.
- **It is rare.** 0.0 to 0.1% of all instructions in `richards`, `cdx`, `typeset`, `regex`, `binary-trees`, `3d-raytrace`, `spectral-norm` and
  `matrixmult`, 0.8% in `base64` (3267a5b). CALL and RETURN have the same loads in their own arms, where they run with each call.

So an arm may well leave the match after a call. Keeping the views alive across it to save the reload takes registers from all opcodes.

## A rare call in a hot arm

The fast path pays for the arguments of a call that it doesn't make. The compiler loads them early if it has them at hand, and they take the
registers in which the loop keeps its variables, which then go to the stack and back. GETTABLE shows it: an array read took 47
instructions on 356e8dc, where the slow call got the key through memory, and 58 with `value_get(heap, index, table, bits, rest)`.

- **Give such a call the instruction and the position, and nothing else**, and let it read the registers itself: -3.2% instructions over 18
  programs for GETTABLE alone, `matrixmult` -11.9%.
- Only leaving the match after the call instead of going on with `continue` changes nothing: 0.00%. For GETTABLEKS and GETTABLEN as well it is
  +0.9%, `mesh-normal-scalar` +4.3%.

To see it, step through one execution of the opcode with gdb and look for stores to `[rbp-..]` before the first check that can fail.

## A field access, instruction by instruction

Counted by stepping through `v = o.x` and `o.y = v` that hit the expected node, from the arm to the dispatch, on fde584e (layout of nodes:
`val`, `kbits: u64`, `kextra: u32`, `kn: u32` with the type of the key and the distance to the next node):

| | Read | Write |
|---|---:|---:|
| All | 51 | 81 |
| of them accesses to the stack | 7 | 22 |

What the 51 of a read do:

| | Instructions | Needed? |
|---|---:|---|
| Get the key: AUX word and its check, constant and its check | 7 | the AUX word could be the key itself |
| Save and restore variables of the loop | 7 | only because so many values are live, most of all `k` |
| Decode B, check that it is a table | 9 | yes |
| Find the table: bounds check, base, 64 bytes each | 8 | yes, with handles |
| Decode the slot, check it, find the node | 7 | yes |
| Compare the key | 2 | yes |
| Check the type of the key | 5 | could be part of the comparison |
| Check that the value isn't nil | 2 | yes, but on the value that is loaded anyway |
| Copy the value, jump | 4 | yes |

### What came of it

Two ideas, both dropped before they were built:

- *The string's handle in the AUX word* instead of the index of the constant. The opcodes that `tables` adds compare the table's layout and
  need no name on a hit; they keep the layout in the same word.
- *One comparison for the key and its type.* 5 instructions at each field access are at most 2.2% of all instructions (`cdx`), 2.1% in `zef`, 1.5%
  in `richards`, 0.9% in `regex`, computed from profiles of whole programs. With layouts it would be less.

### Field writes through one mutable access

A write checks everything through reads and then assigns through `tables[t].node[slot].val = ..`. The assignment asks whether each of the two
vectors is shared, and as that could move them, the bounds check of the node and its address are computed again. Checking through the
mutable access avoids it: a small inlined function on `mut Table` that takes a view of the one node with `slice_mut` first.

Six variants on a353137 (the opcodes that remember layouts), none of them in the code. Instructions, from `tests/perf/loops/operations.sh`:

| | Write | Nil and back | Array read | 16 programs |
|---|---:|---:|---:|---:|
| as it is | 107 | 255 | 63 | |
| 1: mutable access first | 98 | 253 | 70 | +2.4% |
| 2: 1, and only the hit stays in the arm | 88 | 665 | 70 | +2.5% |
| 3: 2, and a view of the node | 89 | 669 | 68 | +0.8% |
| 4: 3, and the arm handles fields without a value | 90 | 182 | 68 | +1.7% |
| 5: 4, and SETGLOBAL likewise | 85 | 172 | 66 | +0.1% |
| 6: 4, but the arm keeps the case of another layout | 90 | 182 | 63 | -0.4% |

- 1 to 3 and 5 put a variable of the loop on the stack at the dispatch, and 4 made other opcodes longer without that. Only 6 leaves them alone.
- 6 gains nothing in cycles: +0.0% in the mean of 9 programs with `cycles.py`, 16 rounds, where a copy of the unchanged build is at +0.1%. In a
  loop of nothing but one read and one write of a field it saves 8% (least of 24 runs).
- 3 saved 4.8% of the instructions of `n-body` and none of its cycles.
- Trap: the collector can replace the key of a field without a value by a dead one, and the table keeps its layout. Whoever assigns to such a
  field by its layout has to check that the key is alive.

## Leaving the inner loop after a rare call

An arm can end with `break` after its slow function, so that the outer loop loads the frame again and nothing has to live across the call. The
13 arms of `tables` do that, and measured by themselves it saves 3 to 12% of the instructions of most hits (docs/performance/tables.md).

**It doesn't carry over to the other arms.** On 8d8fb5e, 19 more of them (arithmetic with metamethods, GETTABLE and GETTABLEKS) made all 22
programs longer, by 1.0 to 5.1%, 3.0% in the mean. The arithmetic itself stayed within one instruction, but reading an outer variable went from
68 to 77, a call from 334 to 351, a step of a loop over an array by 9. The dispatch had no stack access in either build. Why isn't known. So this
has to be measured for each group of arms, over whole programs.

## Whole numbers without general registers

`is_index` moves two values from floating-point registers to general ones to compare their bits. In arms that have already compared the position
with the length of the array, 0 and NaN are excluded, and `==` does. On the pools of `gc` (bc75adc) that took an array read from 70 to 62
instructions, and `matrixmult`, `life`, `heapsort` and three more from +4.4 to +6.8% down to -3.0 to +1.6% against the main line; over 22 programs
2.75% became 1.27%. But in cycles both were at +1.3% over 14 programs. On the main line without the pools it is +0.6% instructions. Not in the
code; to be decided on the main line once the pools are in.

## Tried

Cycles are the least of 6 to 8 alternating runs, mean over 11 to 13 programs (4 for the variable on the stack). The first two are measured with blocks that lie differently, so
only their order of magnitude counts.

| Change | Instructions | Cycles | |
|---|---:|---:|---|
| No loop variable alive across a call: arms leave the match after one | +3.1% | -0.7% | dropped, 16% slower in binary-trees |
| Arms for all 256 opcodes, so that the range check goes away | +1.1% | +13% | nearly all of it the position of the block; moved into one line it is about even |
| Decode operand A in the arms instead of in front of the match (`v-late`) | +0.2% | +1% | dropped |
| A loop variable stored on the stack at each dispatch (`v-range`) | +2.1% | -0.7% | costs nothing by itself, with the block at the same place |
| Combined opcodes, by counting what is executed | | | 88 pairs remove 32% of the dispatches, pairs and sequences of three 34% with as many opcodes, all sequences there are 51% |

A jump that is always taken costs more than it looks: one more of them per dispatch made the loop 10% slower.

## The limit of the design: what one opcode per loop reaches

**0.6x of upstream's cycles for every benchmark is out of reach for an interpreter that dispatches opcodes.** Experiments, none of them in the
code: the body of a hot loop became one opcode, with every type and bounds check kept. Cycles relative
to upstream's interpreter, least of 8 to 10 alternating runs, equal output, also in cases that fail.

- `matrixmult`: GETTABLE four times, MUL, ADD, FORNLOOP
- arithmetic: `s = s + x * y  x = x + 0.5`, 4 opcodes
- fields: `o.x = o.x + o.dx  o.y = o.y + o.dy`, 9 opcodes, 6 of them field accesses
- calls: `s = add(s, i)` with `add` returning `a + b`, 8 opcodes; the one opcode adds without calling, after checking that the function is
  still the same

| | `matrixmult` | arithmetic | fields | calls |
|---|---:|---:|---:|---:|
| This interpreter | 1.20 to 1.26x | 1.40x | 1.84x | 1.44x |
| One opcode, dispatched once per iteration | 0.83x | 0.88x | 0.97x | **0.36x** |
| The opcode also repeats the loop | 0.64 to 0.69x | | 0.80x | **0.20x** |
| The same, operands decoded before the loop | **0.52x** | **0.49x** | | |
| Machine code, ours | 0.51 to 0.53x | 0.48x | 0.42x | 0.81x |
| Machine code, upstream | 0.46x | 0.48x | 0.42x | 0.95x |

The first two columns were measured on 356e8dc to 3267a5b, the others on fde584e with plain builds. Two numbers in a cell are two measurements.

What follows:

- **Calls: not calling is worth more than anything else here.** Running a small function in place of its call gets to 0.36x, which even
  machine code doesn't reach, because that calls. It is the only case in which one opcode per iteration is far below 0.6x.
- **Fields: dispatch is not the problem, the access is.** Without any dispatch it is still 0.80x, some 40 instructions for each of the six
  accesses. Combined opcodes can't get such loops to 0.6x; only a cheaper access can, which is a matter of the layout of tables.
- **Arithmetic and arrays: dispatch and decoding.** Both have to go to get below 0.6x.
- Safe code isn't the obstacle: without dispatch and decoding the first two are as fast as our machine code.
- These are single loops. In `richards`, `cdx` and `typeset` no sequence of three opcodes is more than 4.3% of what runs, so an opcode for one
  sequence covers far less there.

### How to repeat it

`tests/perf/loops/operations.sh BINARY...` shows the instructions of single operations on tables, and so which opcodes a change made longer.
`tests/perf/loops/measure.sh BINARY...` compares binaries with upstream on these loops, interpreted and with `--codegen`, after checking that
`edges.luau` gives upstream's output. Build with `tools/build.sh`, and use 8 runs or more: with 3 on a busy machine `matrixmult` came out
at 1.93x instead of 1.2x.

To make a loop body one opcode for such an experiment:

1. Take a free opcode, and write a function that recognizes the sequence in the code, operands included.
2. Replace the opcode of the first instruction only, in `Vm.specialize` (vm/load.blood), and leave the others in place. Then jumps into the
   sequence stay right, and the arm can hand over to the plain instructions at any point where nothing has been changed yet.
3. Give the original back in `Proto.plain_code`, and tell `has_aux` if the first instruction has an AUX word.
4. The arm reads all operands from the instruction words, checks everything, and only then writes.
5. **Check that the opcode runs before timing it**: the instructions of the loop have to drop. Twice a changed loader kept it from running, with
   the right output and the old speed.
