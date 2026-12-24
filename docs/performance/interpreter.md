# Interpreter loop

Area: vm/execute.blood. State: 2026-12-23. The goal of 0.6x upstream's cycles is not reached; the numbers are in README.md and
programs.md. This file has what was measured so far.

## Comparing two builds

**Run `tools/check-dispatch.py` on both first.** All opcodes go through one block of 40 to 60 bytes. When it crosses a 64-byte line, the
same code takes about 10% more cycles, and any edit of `Vm.run` can move it. Compare cycles only between builds that both pass or
both don't; otherwise look at the instructions, or move the block (see "No way to align a loop" in ../blood-issues.md for how that was
measured). Comparisons from before this was known can be wrong by that much in either direction.

Upstream doesn't depend on it: with its interpreter moved by 0, 16, 32 and 48 bytes it takes 0.98 to 1.01 of its cycles. It has a jump of
its own at the end of each opcode, 251 in all, so the build we compare with is neither lucky nor unlucky.

On the shared machine, cycles vary by 10% and more from run to run. Use the least of 8 or more alternating runs.

## Tried

Cycles are the least of 6 to 8 alternating runs, mean over 11 to 13 programs (4 for the variable on the stack). The first two are measured with blocks that lie differently, so
only their order of magnitude counts.

| Change | Instructions | Cycles | |
|---|---:|---:|---|
| No loop variable alive across a call: arms leave the match after one | +3.1% | -0.7% | dropped, 16% slower in binary-trees |
| Arms for all 256 opcodes, so that the range check goes away | +1.1% | +13% | nearly all of it the position of the block; moved into one line it is about even |
| Decode operand A in the arms instead of in front of the match | +0.2% | +1% | dropped |
| A loop variable stored on the stack at each dispatch | +2.1% | -0.7% | costs nothing by itself, with the block at the same place |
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
