# Compiler: from the syntax tree to instructions

`compiler/compiler/`, `compiler/compiler.blood`, `value_tracking.blood`, `constant_folding.blood`, `builtin_folding.blood` and
`builtins.blood`. Types, the cost model, table shapes and the bytecode builder were a second area and are in the last section.

## Result

The command, `perfsuite front` on a free core, 2026-12-24, with everybody's work in it. The first column of each pair is before this
phase, the ratios are to upstream. The goal was 0.6x in cycles.

| | -O1: M instr. | cycles | -O2: M instr. | cycles | to binary: cycles | MB |
|---|---:|---:|---:|---:|---:|---:|
| air | 270, 77 | 0.39x | 298, 82 | 0.34x | 0.31x | 24, 13 |
| typeset | 79, 28 | 0.36x | 85, 29 | 0.29x | 0.32x | 11, 8 |
| git | 22.9, 6.6 | 0.39x | 25.5, 7.2 | 0.34x | 0.33x | 6, 6 |
| chess | 10.9, 3.8 | 0.40x | 12.5, 4.4 | 0.37x | 0.36x | 5, 5 |
| compiler-physics | 104, 20 | 0.35x | 120, 27 | 0.33x | 0.37x | 13, 11 |
| sarcasm-med-x64 | | 0.27x | | 0.27x | 0.27x | 6 |

The mean of the 14 `compile` lines is 0.37x in instructions, 0.35x in cycles and 0.96x in memory. air was at up to 2.1x in cycles.

Compiling alone, M instructions, ours and upstream's:

| | air | typeset | git | chess | compiler-physics |
|---|---:|---:|---:|---:|---:|
| -O1 | 46, 91 | 14.8, 32.5 | 3.3, 7.1 | 1.8, 3.3 | 8.7, 23.9 |
| -O2 | 50, 110 | 15.7, 45.9 | 3.9, 9.2 | 2.4, 4.7 | 15.6, 36.2 |

## How it was measured

- **Compiling alone** is a driver that parses once and compiles 10 times, in M instructions. Ours are the same on every machine.
  Upstream's are `luau-compile --null` minus `--only-parse`, and depend on the C++ library: air at -O1 takes 91 M on the PC and
  105 M on the cloud machines.
- Cycles of compiling alone vary by a quarter between runs on a busy machine. Decisions were made by instructions.

## What helped

Compiling alone at -O1. Rows in brackets are from the other area or the parser.

| Change | air | typeset | git | chess |
|---|---:|---:|---:|---:|
| Before | 194 | | | |
| Match on views of syntax nodes, in `compiler/compiler/` | 157 | 36.9 | 11.2 | 5.5 |
| The same in the passes, and one walk over the tree in place of a list of nodes and four passes over it | 100 | 30.9 | 7.2 | 3.3 |
| Constants, globals and builtins by the id of their name; ends of locals; records without a map | 67.0 | 27.0 | 6.3 | 2.9 |
| No `defer` around calls that can fail | 66.0 | 26.8 | 6.2 | 2.9 |
| (Constants of 16 bytes, smaller side tables, a builder that doesn't copy keys) | 54.1 | 23.7 | 4.3 | 2.2 |
| A statement returns whether it ends its block; types before nodes | 53.2 | 23.5 | 4.2 | 2.1 |
| String literals stay in the tree; constant tables are opened on demand | 52.5 | 16.9 | 3.7 | 2.1 |
| Literals and variables are visited without a call | 52.1 | 16.3 | 3.7 | 2.1 |
| Fold only what the walk found foldable | 46.1 | 15.2 | 3.3 | 1.8 |

What is behind the larger ones:

- **Clones.** `match a.expr(id).kind` copied the node with its lists wherever `id` wasn't a parameter: 330,000 allocations for air.
  See "Matching on a field of a call's result copies it" in [blood-issues.md](../blood-issues.md).
- **One walk** (`tree.blood`) records uses and writes of variables, tables that escape, `getfenv`, calls, the `return` statements of
  each function and the order of functions. A flag passed down says whether a value escapes, which was a pass of its own.
- **Names.** A function looks the text of a name up once. After that `Compiler.names` has its constant, its import and its hash
  byte by the id of the name, valid while `serial` is the current function's. Nothing has to be cleared between functions.
- **Ends of locals.** After each statement upstream asks every local on the stack whether it is still used. A block now knows the
  first position at which one of its own can end, and doesn't look before.
- **Flags.** Copying a struct with three bools took a hundred instructions, because LLVM took them apart as vectors. They are bits of
  one word now.
- **Folding.** The walk gives literals their constants, and works out from the operands whether an expression can fold at all.
  Folding visits the outermost of those and the locals with constant values, in order (`fold_items`). Whole subtrees are still
  folded for inlined bodies, unrolled loops, chunks with `if local x = ..`, and chunks that `@native` lifts to -O2.
- **Strings.** Folding used to copy each literal and hash it byte by byte: 37% of the time for compiler-physics.lua, with two
  literals of 1.1 MB. The only hash left is the builder's: 32 bytes at a time over 64 bytes, a sample over 16 KB.

At -O2 only calls that may be of a builtin, and members of `math`, count as foldable (air 57.9 to 54.2).

## What was tried and dropped

- **Not folding an inlined body again when no argument is constant:** nothing measurable. Probably most have one, or the
  chunk uses constant tables, which rule it out.
- **Fast paths** for locals (a bit for exported ones, so that the syntax tree isn't read) and forced inlining of `compile_expr_kind`
  and `temp_top`: 0.3%. LLVM does most of it.
- **`@inline` on `Ast.expr`** doesn't stop the clones.

Kept although it gives little on these files (1.5% on compiler-physics at -O2, up to 0.5% elsewhere): the estimate of an inlined call
stops as soon as it is too high. Before, each call with a constant argument folded and measured the whole function, however long.

## What is left

- The profile is flat. Nothing in this area was above 11% of the time in the last one, at -O1, which was taken before folding
  got its list.
- Parsing is 39 to 57% of the command's instructions, and 95% for sarcasm-med-x64, which is nearly all string literals.
- Each instruction is pushed to two vectors, its word and its line. One vector of pairs would save a bounds check and a store
  per instruction. Not tried; it belongs to the builder.

## A difference found on the way

Fuzzing with `-t1` found a type for `a.x` where `a` is annotated `{ ["x"]: number }`. Upstream finds none, because it doesn't
intern the name of a quoted property. It was there before this work, and is fixed.

## Types, costs, table shapes and the bytecode builder

`compiler/{types,cost_model,table_shape}.blood` and `bytecode/`, and the first rounds on folding.

At the start `bluau-compile --null -O2 air.lua` made 331,000 allocations, 218,000 of them clones of nodes. The builder found a
string by making a `Vec` of it byte by byte and hashing that, and had three maps per function. A constant took 40 bytes, one for
each expression, because a vector fitted in it. The type of each expression was found, and hardly any was asked for.

What helped, for the whole command with parsing, mean of 11 cases unless a case is named. Single cycle counts scatter by 5%:

| Change | Instructions | Cycles |
|---|---:|---:|
| Match on views of nodes instead of clones (`expr_kind` and the like) | -19.8% | -16.6% |
| Strings in one buffer in their serialized form; one index for constants, emptied by a new generation; reused vectors | -10.6% | -7.6% |
| 16-byte constants, fields of constant tables in one vector, statements visited without a work list | -1.4% | -3.9% |
| Types in 2 bytes and builtins in 1, one table of cost masks, the cost model finds out whether a statement ends its block | -2.1% | not told apart |
| Line ranges eight at a time; line information sized once instead of `write_spare` per span | -1.8% | -0.8% |
| Types on demand in chunks without annotations: air, typeset at -O2 | -3.3%, -4.0% | not measured |
| Table shapes predicted inside the walk over the tree | 0 | -1.2%, about the error |
| The cost model stops when every byte of the cost is full: air, typeset at -O2 | -7.9%, -3.8% | not measured |

The text dump writes operands straight into the output and finds lines in blocks. `--text -O2 -g2`, M instructions: air 252 to
198, typeset 95 to 75, compiler-physics 127 to 94.

Tried and dropped:

- **Cost and mask of the cost model in one word**, with the mask in the top bit of each byte, which no cost uses. It saves a struct
  returned through memory at each node, and gave 0.1%.
- **A function serialized through one slice** sized for the worst case, with varints as whole words and the position in a register.
  -0.4% instructions and -1.0% cycles with an error of the same size, for 60 lines more. No unit test found its bug with type
  information of more than 127 bytes; the one that does is kept ("functions of any size are read back as written").
- **An id for each string literal.** Reading literals from the tree directly, as it is now, needs no table of ids.

Worth knowing:

- `[u8].to_vec()` copies byte by byte, with a check for each. `push_bytes` copies in blocks.
- `Bytes.write_spare` contains a `defer`, a round trip to thread-local state for each call.
- `Vec.filled(n, 0)` is `calloc` for numbers, not for enums and structs.
- Inlining changes `Analysis.builtins` and the `init` of parameters for a while. Types that depend on them are entered before the
  first function is compiled.
- Open cost models with `open_model` only: the limit at which one stops depends on its arguments.
- Upstream finds no types inside interpolated strings. That showed in two files, only in the text at -O0 -t1. Compare all levels.

What is left: writing functions and constants is 1 to 5% of the command, the cost model 1 to 3%.
