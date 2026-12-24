# Compiler: from the syntax tree to instructions

`compiler/compiler/`, `compiler/compiler.blood`, `compiler/builtins.blood` and `compiler/constant_folding.blood`. The other
passes and the bytecode builder have notes of their own.

## How it was measured

- **Compiling alone** is a driver that parses once and compiles 10 times, in instructions. For upstream it is
  `luau-compile --null` minus `--only-parse`.
- **The command** is `perfsuite front compile` and `binary` on a free core (`lb -x`), in cycles. Parsing is in it, and by now
  more than half of it.

## Where the time went at the start

`air.lua` at -O1: 157 M instructions to compile, upstream 91. In order of size:

1. Clones of syntax nodes, 25%: `match a.expr(id).kind` copied each node with its lists.
2. One pass over the tree for each question: uses of variables, `getfenv`, builtins, escapes of tables, folding, table shapes, the
   `return` statements of each function.
3. Maps and string comparisons where the parser had already given out dense ids.
4. Text hashed again for each use of a name or string.

## What helped

Compiling alone, M instructions at -O1, one row per commit:

| Change | air | typeset | git | chess |
|---|---:|---:|---:|---:|
| Before | 157 | 37 | 11.2 | 5.5 |
| Match on views of nodes; one walk that answers everything the passes ask | 100 | 30.9 | 7.2 | 3.3 |
| Tables by name for constants, globals and builtins; a watermark for the end of locals; records without a map | 67 | 27.0 | 6.3 | 2.9 |
| No `defer` around calls that can fail | 66 | 26.8 | 6.2 | 2.9 |
| (passes: 16-byte constants, smaller side tables, builder without copies) | 54 | 23.7 | 4.3 | 2.2 |
| Compiling a statement says whether it ends its block; types before nodes | 53 | 23.6 | 4.2 | 2.1 |
| String literals stay in the tree; constant tables open on demand | 52.5 | 16.9 | 3.7 | 2.1 |
| Literals and variables without a call | 52.1 | 16.3 | 3.7 | 2.1 |
| Fold only what the walk found foldable | 46.1 | 15.2 | 3.3 | 1.8 |
