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

On the shared machine, cycles vary by 10% and more from run to run. Use the least of 8 or more alternating runs.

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

## The bound: what one opcode per loop reaches

Experiments, none of them in the code: the body of a hot loop became one opcode, with every type and bounds check kept. Cycles relative
to upstream's interpreter, least of 8 alternating runs, equal output.

- `matrixmult`: GETTABLE four times, MUL, ADD, FORNLOOP
- arithmetic: `s = s + x * y  x = x + 0.5`, which is MUL, ADD, ADDK, FORNLOOP

| | `matrixmult` | arithmetic |
|---|---:|---:|
| This interpreter, 2026-12-23 | 1.20 to 1.26x | 1.40x |
| One opcode, dispatched once per iteration | 0.83x | 0.88x |
| The opcode also repeats the loop | 0.64 to 0.69x | |
| The same, with operands decoded, and limit and step read, before the loop | 0.52x | 0.49x |
| Machine code, ours | 0.51 to 0.53x | 0.48x |
| Machine code, upstream | 0.46x | 0.48x |

Instructions of the fourth line: 0.58x and 0.19x. The two numbers in a cell are two measurements of the same build.

What follows:

- Safe code isn't the obstacle: with nothing to dispatch or decode, it is as fast as our machine code on these two loops.
- Dispatch is. Even one per iteration, for an opcode made for exactly this loop, keeps both above 0.6x. Combined opcodes in general remove
  a third of the dispatches (see above), so they can't reach 0.6x on such loops.
- Open: whether something general can run a hot loop without most dispatches, such as loop bodies turned into decoded steps when a
  function is loaded. By default such loops become machine code soon, so it would matter only where there is none.
- Not measured yet: loops that are mostly calls, and mostly field access. In `richards`, `cdx` and `typeset` no sequence of three opcodes is
  more than 4.3% of what runs, so an opcode for one sequence covers far less there than in these two loops.
