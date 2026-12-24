# Autocomplete

What an editor waits for: `analysis/autocomplete/`, finding things by position (`analysis/ast_query.blood`,
`analysis/scope_index.blood`), and parsing a text again after a keystroke (`ast/parser/reuse.blood`).

## How to measure

```sh
tests/perf/complete/build.sh                                       # both halves
tests/perf/complete/measure.py --positions 200 --runs 3            # lb -x for cycles
tests/perf/complete/measure.py union --worst 5                     # the slowest requests, for main.blood's --at
```

13 files of 100 to 11,400 lines are checked and then asked about at 200 positions each: completion from the checked module
(`plain`), completion after typing a character (`fragment`), and the type under the pointer (`hover`, and `nothing` where there
is none). Each side parses the new text for a fragment, because upstream's function takes that parse as an argument.

A hover can take 200 cycles. Measured once each, the same program gave 0.58x and 0.96x of upstream for one file, so use
`--runs`, and `--repeat 9` to see what is left with warm caches.

## Where it stands

Ratios to upstream, geometric mean over the files, on a reserved core on 2026-12-24. "Before" is this branch before its first
change, with the new solver. "Slowest" is the slowest request of each file.

| Request | | Cycles before | Cycles now | Instructions now | Old solver, cycles | Strict, cycles |
|---|---|---:|---:|---:|---:|---:|
| Plain | median | 0.85x | 0.27x | 0.29x | 0.35x | 0.28x |
| | slowest | 0.44x | 0.11x | 0.13x | 0.37x | 0.10x |
| Fragment | median | 2.69x | 0.19x | 0.19x | 0.14x | 0.18x |
| | slowest | 1.38x | 0.22x | 0.23x | 0.21x | 0.21x |
| Hover, with an answer | median | 1.93x (1) | 0.42x | 0.31x | 0.52x | |
| | slowest | 0.80x (1) | 0.46x | 0.36x | 0.62x | |
| The same, asked 9 times | median | | 0.33x | 0.31x | 0.33x | |
| | slowest | | 0.35x | 0.37x | 0.36x | |
| Hover over nothing | median | (1) | 0.64x | 0.60x | 0.76x | |
| | slowest | (1) | 0.61x | 0.54x | 0.83x | |

(1) Before, hovers with and without an answer were one line.

One keystroke in 11,400 lines (`air`, median): 0.4 ms, upstream 6.0 ms.

**The goal of 0.6x, file by file:**

- Plain and fragment: met in every file, for the median and the slowest request, with the new solver and in strict mode. With the
  old solver the slowest plain request misses it in `code-100` (0.65x in this run, 0.10 against 0.14 ms) and just in `table`.
- Hover with an answer: 20 of 26 lines meet it. The others are 0.62 to 0.93x and are single requests of 10 to 20 us, except the
  median of `richards`. Asked 9 times in a row, 25 of 26 meet it, with `chess` at 0.73x. Which file is above differs between
  runs. With the old solver 9 of 26 meet it, and 22 of 26 when asked 9 times.
- Hover over nothing: missed in most of the smaller files, see "The floor".

Memory after the check is 0.3 to 0.9x of upstream's (`air` 51 against 149 MB). After the requests too, except for 200 fragments
in `table`: 26 MB against 22. Before, that took 175 MB.

## What helped

| Change | Effect |
|---|---|
| Parse the new text once for a fragment instead of twice, and walk the trees only near the cursor | fragment median 2.69x to 1.11x |
| Jump over statements that are the same as in the checked text | fragment median 1.11x to 0.28x; 80 to 12 M instructions in 11,400 lines |
| Compare positions as one number instead of by derived `Ord` and `Eq` | plain median 0.78x to 0.33x, hover 1.23x to 0.80x |
| Test each pair of types once per request, and without collecting reasons | slowest plain request 0.44x to 0.27x; a union of 60 tables 690 to 110 M instructions |
| An index of a module's scopes, and binary searches in long blocks and tables | plain median 0.33x to 0.27x, hover 0.80x to 0.60x |
| Visit only what a keystroke needs (visible locals, ends of the texts 64 bytes at a time) | fragment median 0.22x to 0.14x |
| Pass nodes as one number while searching | 13 to 37% fewer cycles of a hover, with nearly the same instructions |
| Print a name or an optional one without a `Stringifier`, and keep the names of generics in a list | hover median 0.67x to 0.31x of the instructions, with the search as a loop |
| Give the types of a request back | memory, see above |

### How a keystroke works now

1. `find_unchanged` compares the new text with the one that was checked, which the frontend keeps with the type graph. It lists
   the statements around the change and the cursor that are the same and had no errors.
2. The parser reads the text. Where such a statement begins, `take_unchanged` jumps to its end and reads one token. If that is
   where it was, an `.Error` without children stands for the statement; otherwise the parser goes back and reads it.
3. A statement may end up in another block than before (`end` became `enda`). So it is taken over by what it can depend on: a
   loop around it, `...`, and the depth.
4. Whether `x = 1` is an error depends on `x` if there are constants, exports or type functions. Then `depends_on_locals` is set
   and everything is parsed.

### What the walks rely on

In a text with errors, a node can reach past the end of its parent, by the one token that the parser reads ahead. But it never
begins before its parent, and siblings begin in the order of the text. So walks may leave something out because of where it
begins, never because of where its parent ends. A first version did the latter, and a test with broken texts failed.

## Tried and dropped

- **One `Subtyping` for all candidates of a request.** Upstream makes a new one for each. A shared cache changes when the limits
  of iterations and depth are reached, and with them answers. Remembering whole pairs of types is exact and gives most of it.
- **Checking the lexer's open braces before taking a statement over.** The braces of a statement without errors are balanced,
  so it can't matter.
- **Cloning the name table without its text**, for fewer copies per keystroke. Copies are 6% of a keystroke in the largest
  file, and going through all names would cost about as much.

## The floor

Over nothing, a hover takes 290 cycles in a file of 100 lines, and upstream 280. In 5,000 lines it is 320 against 1,810. Finding
the module by name takes 65 of them on both sides. Each level of the tree is at least four loads that depend on each other, so
about 20 cycles, which makes about 200 the least for going down the tree: 0.7x. An index from positions to expressions could get
to about 150, but would take some 2 MB and work after each check of `air`, to save 0.05 microseconds. These are estimates; there
is no such index.

## What is left

- **Releasing a fragment** rebuilds the table of definitions of the whole store (`truncate_scopes`): the median of a fragment is
  0.19x of upstream's instructions with that and was 0.12x before it came. It is 22% of a keystroke in `air` and 37% in
  `code-5000`. The frontend's regions should do away with it.
- **Statements next to each other** are taken over one by one, with a token read after each. This is 28% of the instructions of
  a keystroke in `air` and 22% in `code-5000`. Taking a run at once should save a large part of that; nobody has tried it.
- **A large table literal** is one statement, so typing in it parses it twice, as upstream does. Its entries could be taken over
  like statements. The parser is 18% of such a fragment in `table`, so that is the most it can give there.
- **The slowest request of all** is a call in front of 60 tagged tables (`union`, 387,14): 1.5 G instructions, 106 ms, upstream
  519 ms. Nearly all of it is the constraint solver.

## Open differences

`tests/fuzz/fuzz.py run complete` (seed 1, 12,248 programs) found two answers that are not upstream's. A build from before this
work gives the same two, and upstream gives its own in 26 of 26 runs. Both are completions after a keystroke:

- Program 7039, at 11,2: upstream suggests a property `x`, ours doesn't. Shrunk: `local b = { x = { nil }`, then a broken
  `local b = function(d: <>, a)` that shadows it.
- Program 9182: at 9,7 upstream says that `print` does not fit the expected type, and at 10,2 that its result does. Ours says the
  latter both times.

`tests/fuzz/fuzz.py show inferred --mode complete --index 7039` prints the first, and with 9182 the second.

## Asks

- **Frontend:** `rewind` must cost next to nothing if no scope goes. Every plain completion calls it, and for a day it rebuilt
  the table of definitions each time (3x of upstream instead of 0.29x).
- **Frontend:** a module that is checked again leaves its old types in the store. An editor does that all day.
- **Generation:** `DefTypes.fit` is 23% of the instructions of a fragment in `table`.
- **Solver:** see the slowest request above.
- **Whoever runs tests:** `blood test` with the tests of six folders in one command was killed for memory on the cloud machine
  and printed nothing. Look at the exit status.
