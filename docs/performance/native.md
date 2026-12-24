# Machine code

What the code itself does, `codegen/ir_lowering_x64/bluau_*` and `codegen/bluau_*`. Requests, calls and promotion are the other half.

## What is possible

Two kernels in C on the memory layout of our VM, with every check that the semantics need: tag, key and slot of each field, bounds,
metatable, readonly. A check that fails leaves to a cold function, as machine code would. There is no SIMD and no fused operation,
and the results are upstream's. Quiet core, least of seven runs, `--codegen` on both sides, 2026-12-24. Repeat it with
`lb -x tests/perf/native/run.sh`.

| Million cycles | by hand | upstream | ratio | bluau before | with fast loops |
|---|---:|---:|---:|---:|---:|
| n-body, 1,000,000 steps | 662 | 1301 | **0.51x** | 1481 | 1454 |
| spectral-norm, 1,000 rounds, a real call per element | 983 | 3828 | **0.26x** | 3417 | 3415 |
| spectral-norm with that call inlined | 172 | 3828 | **0.04x** | | |

It bounds what a compiler can do and predicts nothing: C assigns registers for a whole function at once. The C compiler must not assume
that stores of numbers leave handles and tags alone (`-fno-strict-aliasing`): with that assumption n-body came out at 0.45x, which was too good. The difference to today
is in three places:

1. Values live in the VM's stack. Each assignment is stored, and mostly loaded again.
2. What is known about an object is found anew for each field: its address, its nodes, the checks that don't change.
3. Calls write a whole frame, and a function of one line is called like any other.

## Fast loops

A loop without calls gets a second version behind a guard (`codegen/bluau_loops.blood`). The guard checks once what the loop relies on: the
types that VM registers have at the start of each iteration, the environment, and that no interrupt or collection is due. The fast
version contains nothing that could change that. It leaves to the blocks of the original one, which find all values in the VM registers.

Instructions against the same tree without it, `--codegen`: fannkuch -28%, heapsort -20%, matrixmult -16%, scimark -13%, 3d-cube -11%,
life -10%, n-body -4%, tictactoe -1%, mean of 37 programs -3.9%, and none has more. In cycles n-body gains only 2%: the processor
predicts the checks that are gone, and still waits for the stores to the stack.

## What went wrong, so that it doesn't again

- **A block behind a failed check inherits nothing.** Constant propagation carries what a block knows at its end to its successors. The
  original loop follows the guard, but is entered when one of its checks *fails*. It took the types as proven, dropped its own checks and
  crashed. `BLOCK_FLAG_CHECK_FAILED` is for that.
- **The tag of a dead register isn't known, even if it always is the same.** Removing dead stores may leave out the store of the tag.
- **`LOAD_DOUBLE` doesn't show that a register holds a number.** Comparing with a constant loads the value first and looks at the tag later.
- **The standard random programs don't test this.** Their loops call something in each iteration. 80,000 of them were clean while one in
  30 of `tests/fuzz/loops.py` crashed.
- **An address that is kept in a register is dropped at the end of a block**, also when the next block has no other way in. With many small
  blocks in a row that cost more than the checks that were saved.
