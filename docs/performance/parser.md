# Lexing, parsing and the syntax tree

## Numbers

Against upstream; "before" is the state at the start of this phase, "after" is c266f7c. Instructions and memory are from `perfsuite front`
on a busy machine.

| | Instructions before | after | MB before | after | upstream |
|---|---:|---:|---:|---:|---:|
| Parse air | 1.34x | 0.56x | 24 | 11 | 10 |
| Parse typeset | 1.19x | 0.53x | 8 | 6 | 6 |
| Parse chess | 0.75x | 0.36x | 5 | 4 | 5 |
| Parse git | 0.99x | 0.35x | 6 | 5 | 5 |
| Parse sarcasm-med-x64 | 1.01x | 0.31x | 4 | 5 | 5 |
| Parse compiler-physics | 1.25x | 0.27x | 10 | 9 | 9 |
| Tree as JSON, six files | 0.38 to 0.56x | 0.16 to 0.25x | 3 to 22 | 3 to 17 | 6 to 26 |

Cycles, measured by the coordinator on a quiet core at 6a39007: parsing 0.33x to 0.47x, JSON 0.16x to 0.24x. The goal of 0.6x is met in every
benchmark of the suite.

Two sources that the suite doesn't have, on a busy machine: 1 MB of upstream's conformance scripts in one file took
0.59x the instructions, 0.7x to 0.8x the cycles and 22 MB (upstream: 18); 376 KB with a type annotation on nearly every line took 0.58x the
instructions and 0.5x to 0.65x the cycles. The first is the weakest known case, and
above the goal: many small functions and locals.

## What a tree looks like, and why

- **Nodes own nothing.** Children are a `List<T>`, a range of a pool per element type, and strings a `Text`, a range of the name
  table's text. Dropping and allocating the vectors in nodes was about a sixth of parsing; now a tree is a few dozen buffers.
- **Sizes in bytes:** expression 48 (was 104), statement 68 (208), type 72 (160). What few nodes have lies in tables beside them: type
  arguments of method calls, prefixes of types, the tokens of `if local`, functions of `declare`.
- **No location is stored that another one implies.** The name in `a.b` and the arguments of a call end where the expression does;
  `then`, `do`, `in` and `=` have a fixed length. `ast.index_location(id)` and its siblings put them together.
- **`Text` and `List` have no `==`,** because equal ones can be different ranges. The linter's comparison of conditions had relied on it.
  Compare `ast.bytes(a).eq(ast.bytes(b))`.
- Every id has a `.raw`, so `blood check` doesn't see an id used in the wrong table. That happened once in this change
  (`Reference.prefix` in the linter), and only replay found it. Run replay after each change of the tree.

## What a token costs

- The source is copied once into the text of the name table, with 64 zeros behind it. No function of the lexer looks for the end: a zero
  stops all of them, and 32 bytes can be read from every position.
- Spaces, words, strings, comments: one vector load, a mask of what ends them, its trailing zeros. Lines are counted from a mask, too.
- Names: open addressing, with the first eight bytes of the name in the slot. For names up to that length one compare decides. Reserved
  words are the names 0 to 20, and the words that the parser looks for follow (`NAME_CONST` and so on): it compares no spelling.
- A name, or a string without escapes, stays where it is in the source. The value of a string with escapes is written behind the text,
  32 bytes at a time. That took the two files with long strings from 0.65x and 0.75x of the instructions to 0.27x and 0.31x.
- `Token` has no payload. With one, each comparison was a call.
- `next_is` looks at the next characters instead of reading a token and putting it back.
- Numbers of up to 15 digits are one division by a power of ten, which rounds correctly.

## What the parser does

- A list grows on a stack of the parser (`expr_stack` and so on) and moves into its pool as a whole. One that starts at `base` is what lies
  above it, so nesting needs nothing else. The concrete syntax does the same, and costs nothing unless it is wanted.
- **Every way out of a function that reads a list has to take its part off the stack,** or the list around it gets it. A failure doesn't,
  because it ends the parse. See the mistakes below.
- The local that a name stands for is in a vector indexed by the name.
- What a recursive function keeps is plain data: nothing to clean up, small frames. For 24 kinds of nesting near the limit, parsing needs 79 to
  735 KB of stack (upstream: 79 to 1294), and compiling at `-O2` at most 1230 KB (1278). All but the last one fit in 1 MB.
- JSON: strings are copied up to the next character that needs an escape, and a location is put together before it is added.

## Tried without success

- **One function that reads a token and moves to it.** With the scanner forced into `next_lexeme`, Blood no longer inlined small helpers in
  it, also of std (`std.simd.u8x32.wrapping_sub`), and kept vectors on the stack around the calls: up to 3% more instructions.
- **Returning a struct of several fields** from a function that isn't inlined. It is stored in parts and loaded whole right after, which has to
  wait. For the argument list of a call that is 4.6% of the cycles on the conformance scripts. It is still like that.

## Mistakes this work brought in

All of them in files with syntax errors, which the 806 files of the comparison hardly have. The fuzzers would have found the first two before
they landed, but were never run on the parser during this work. Run `fuzz.py run ast` after a change of it.

- Early returns in `interp_string` left parts of the string on the stacks, so a call around it got them as arguments. Found by fuzzing.
- "to close <unknown>" for an unexpected character, because a token kind no longer knows its character. Found by fuzzing.
- `finish_composite` leaves its separators behind when a type mixes `|` and `&`. Only the concrete syntax shows it. Found by reading, not
  confirmed by a run.

The fuzz agent has the fixes for the first two, with tests, on `t3/fuzz-bluau-differential-testing`, and knows about the third.

## Left

The branch `t3/parser-token-places-unverified` has a step that isn't finished, and isn't merged. Its last edits have never been built.

- It stores the location of a token as one vector, since the parser loads it whole right after. Loads that waited for narrower stores went from
  0.245 to 0.16 million on air.lua, about 1.3 for each token.
- It reserves the pools from the length of the source, and frees the caller's source early: air.lua 11 to 9 MB, the conformance scripts 22 to 16.
- It forces the helpers inline that Blood left out, and inlines the argument list. These are the edits without a build. The two costs they
  aim at were about 7% and 4.6% of the cycles on the conformance scripts.

Not started: ids with a niche would make `Option<ExprId>` four bytes, and with it items of tables and locals a quarter and a sixth smaller.

## Asks

None. Whoever changes `ast/parser` should keep what `ast/parser/reuse.blood` relies on: a node doesn't begin before its parent, siblings are in
the order of the text, and no location reaches past the token that was read ahead.
