# Machine code generation, second half: from intermediate code to bytes and text

Files: `codegen/ir_lowering_x64/`, `codegen/ir_lowering_a64/`, `code_gen_*`, `ir_reg_alloc_*`, `ir_value_location_tracking`,
`ir_call_wrapper_x64`, the emit helpers, both assembly builders, `log_builder`. The first half is in `codegen-ir.md`.

## Result

`perfsuite front codegen` on a free core, 9 runs, at d225965: `--codegennull -O2 -t1`, which includes parsing and compiling. The
gains are those of both halves and of the parser and compiler together. Ratios are ours to upstream's.

| | Before: instructions, cycles | Now: instructions, cycles | Memory in MB, upstream to ours |
|---|---:|---:|---:|
| air x64 | 1.80, 2.25 | 0.67, 0.55 | 62 to 60 |
| air A64 | 1.72, 1.86 | 0.73, 0.58 | 61 to 59 |
| typeset x64 | 1.64, 1.99 | 0.52, 0.43 | 40 to 34 |
| typeset A64 | 1.56, 2.06 | 0.54, 0.48 | 40 to 34 |
| git x64 | 1.75, 1.79 | 0.65, 0.58 | 10 to 9 |
| git A64 | 1.68, 1.78 | 0.69, 0.57 | 10 to 8 |
| chess x64 | 1.72, 1.80 | 0.67, 0.56 | 8 to 6 |
| chess A64 | 1.63, 1.76 | 0.72, 0.56 | 8 to 6 |
| sarcasm x64 | 1.16, 1.04 | 0.38, 0.37 | 8 to 6 |
| sarcasm A64 | 1.15, 1.02 | 0.38, 0.44 | 7 to 6 |
| Mean of the ten | 1.56, 1.68 | 0.58, 0.51 | 0.86x |
| Text for x64, mean of five | 0.62, 0.85 | 0.24, 0.30 | 0.84x |

The numbers before were taken without a core of their own. 21 interleaved runs on a cloud machine agree with the new ones: 0.44 to
0.59 for the eight larger ones, with chess on x64 the closest to the goal. Cycles vary by several percent between runs.

## What helped

Instructions for `zefbench/air.lua` with `--codegennull -O2 -t1`, in millions, each step alone. The file has 472,000 lowered
instructions of intermediate code and 1.7 million of x64.

| Step | x64 | A64 |
|---|---:|---:|
| Before | 3051 | 2503 |
| x64 instructions as words, operands in registers, names of conditions not cloned | 2657 | |
| x64 registers from a bit mask, one part of the lowering asked instead of five, restore locations sized once | 2588 | 2492 |
| Arguments of x64 calls moved with register masks | 2537 | |
| What a command does to locations, and who emits it, from constant tables; one store for short instructions | 2498 | 2484 |
| A64 registers and addresses packed, one mask for its registers | | 2340 |
| Merge with the first half | 1432 | 1275 |
| Hints looked up only where there is one, arguments of calls in separate tables | 1412 | 1262 |
| Moves, comparisons and `lea` specialized for their operands | 1340 | |

Text (`--codegenasm`), before the merge: x64 4080 to 3392, A64 4190 to 3100. Pieces of a line are words from constant tables, written
over each other's unused ends.

## What we learned

- Blood passes a struct in a register only if its single field is an integer. `RegisterX64` had two fields of one byte and went
  through memory, and so did every operand. Packing registers into a byte and operands into a word was the largest win.
- `@inline` does nothing across compilation units. All accessors of the packed types are `@inline(always)`.
- Reading an element of a `const` array of `str` clones the whole array. Each conditional jump did, whether or not there was a log.
- Reading a struct as a whole right after its fields were written waits for the stores. That was visible in cycles, not in
  instructions, at the arguments of calls, the label of a block and the lines of the log.
- Instruction profiles taken with `perf` in the virtual machines put samples where the processor waits. Compare the totals of two
  builds, and use profiles by cycles.

## What didn't help

- Inlining the encoder at every call site: the lowering functions grew by 660 KB and it took 3% more instructions than doing it
  only for moves, comparisons and `lea`.
- Writing encoded bytes one by one into a slice of 16, in the hope that they are merged into one store: they weren't, as soon as
  some of the bits were known.
- Putting a line of the log together in a buffer of its own: copying it waits for the words just written.
- Shortcuts for jumps to blocks and for calls whose arguments can't overwrite each other, together with a block's offset taken from
  the assembler and an own word store. Correct, but over air, typeset, git and chess it took up to 3% more instructions, and the
  cycles (21 interleaved runs) were 1% to 5% worse on x64 and between 2% better and 5% worse on A64, all within the noise.

- The same specialization for A64, for `ldr`, `str` and instructions with immediates: 3% to 4% fewer instructions on A64, but in 41
  interleaved runs 0% to 5% fewer cycles there, and x64, whose code didn't change, got 1% (air) and 3% (git) slower, because the
  compiler divided the package differently.

## What is left

Lowering was 38% of the cycles of air on x64 when it was profiled last, with about 80 cycles for the loop around each instruction
and 320 for each call. Both are spread over many small steps, and the last two attempts at them gave nothing. A design that does
clearly less would keep restore locations only when a value has to be spilled: 17,700 spills need them, and every load and store
records them. That was estimated at 1% of the instructions, not tried.

## Checking

Hashes of the machine code and the full text of all 806 scripts, in eight variants (x64 Linux and Windows, A64 with and without
features, this port's layout, with counters and padding), are compared after each step, with the numbers of instructions and spills.
This found a mistake that the tests of the area didn't: a shortcut for A64 jumps kept the registers that the start of a block had
taken. The numbers of instructions were added after x64 moves had been counted once in the statistics, where upstream counts them
twice.
