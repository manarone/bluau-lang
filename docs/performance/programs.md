# Whole programs

What the large benchmark programs (`vibemark67/`, `zefbench/`) spend their time on, and what follows for each area. Owner of this
file: the `programs` area. The first three sections are the state of 2026-12-23, before the work of this phase, commit 14d11c2.

## The programs, worst first

Cycles and instructions are ours / upstream's (3 runs of each program, both commands in turns on a core of their own). The columns
in the middle are shares of the cycles in percent, ours/upstream's:

- *loop*: the interpreter's own arms, dispatch, and what the compiler puts at the head of the loop
- *calls*: CALL, RETURN, closures, varargs; do.blood, func.blood
- *tables*: arms that access tables, table.blood
- *new*: NEWTABLE, DUPTABLE, heap.blood. *collect*: gc.blood. *malloc*: Blood's runtime and the C library's allocator
- *library*: FASTCALL arms, builtins, strings, libraries. *rest*: compiling the script, the kernel

The last four are events per 1,000 instructions of upstream: mispredicted branches, misses of the first and second level
data cache, and loads that wait for a store that can't be forwarded.

| Program | Instr. | Cycles | loop | calls | tables | new | collect | malloc | library | rest | Branch | L1 | L2 | Blocked |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| stinky-richards | 1.69 | 2.16 | 27/26 | 14/19 | 15/24 | 3/9 | 4/7 | 27/1 | 10/12 | 1/2 | 1.2/1.0 | 8.2/5.9 | 1.5/0.4 | 2.0/3.0 |
| stinky-n-body | 1.69 | 2.16 | 26/26 | 14/18 | 15/23 | 3/8 | 4/7 | 26/1 | 11/15 | 1/2 | 1.0/0.9 | 8.2/6.0 | 1.6/0.5 | 1.8/3.1 |
| cdx | 1.67 | 1.87 | 32/22 | 15/22 | 28/30 | 3/7 | 11/11 | 5/2 | 4/3 | 2/2 | 0.8/0.7 | 6.6/4.6 | 2.1/1.3 | 3.5/6.0 |
| http | 1.59 | 1.70 | 23/20 | 7/6 | 16/19 | 2/4 | 4/5 | 6/9 | 41/35 | 2/2 | 0.9/0.8 | 3.3/3.5 | 1.0/0.5 | 1.5/2.8 |
| physics | 1.63 | 1.55 | 28/16 | 9/11 | 28/36 | 9/16 | 16/15 | 6/1 | 3/3 | 1/1 | 0.8/0.6 | 9.1/8.2 | 3.1/1.3 | 2.8/8.3 |
| vibechess | 1.58 | 1.53 | 47/44 | 7/11 | 22/26 | 2/4 | 4/4 | 4/0 | 14/8 | 2/3 | 1.0/0.7 | 3.2/2.9 | 0.7/0.7 | 6.3/7.1 |
| zef | 1.69 | 1.51 | 37/32 | 12/19 | 29/30 | 3/4 | 4/3 | 2/2 | 9/5 | 4/5 | 1.1/1.1 | 2.9/5.0 | 1.1/0.6 | 0.9/1.8 |
| regex | 1.42 | 1.49 | 28/19 | 4/4 | 39/44 | 8/15 | 13/14 | 5/1 | 2/2 | 2/1 | 0.8/0.8 | 6.3/5.1 | 1.5/0.6 | 2.6/3.9 |
| typeset | 1.62 | 1.48 | 31/28 | 7/8 | 28/31 | 2/5 | 7/8 | 6/2 | 15/12 | 4/6 | 1.4/1.2 | 6.4/5.2 | 1.7/1.1 | 5.7/6.1 |
| air | 1.60 | 1.48 | 27/16 | 18/21 | 41/50 | 2/4 | 5/5 | 3/1 | 1/1 | 3/2 | 1.0/1.0 | 4.8/4.8 | 1.3/0.6 | 2.0/2.9 |
| compiler-physics | 1.66 | 1.43 | 16/14 | 8/10 | 32/31 | 2/5 | 12/12 | 7/4 | 16/12 | 6/12 | 1.5/1.4 | 7.6/7.4 | 2.6/2.5 | 2.6/3.0 |
| luau_interp | 1.68 | 1.42 | 29/22 | 16/17 | 26/29 | 3/7 | 6/7 | 4/2 | 13/13 | 3/4 | 1.8/1.8 | 9.1/5.9 | 1.2/0.7 | 2.2/3.5 |
| raytrace | 1.57 | 1.42 | 30/26 | 5/6 | 26/33 | 4/10 | 20/16 | 7/1 | 6/5 | 2/4 | 0.9/0.7 | 10.6/9.5 | 2.6/1.8 | 5.8/7.1 |
| richards | 1.66 | 1.41 | 35/21 | 20/22 | 42/55 | 0/0 | 0/0 | 0/0 | 1/0 | 3/2 | 0.4/0.4 | 1.4/0.7 | 0.1/0.0 | 3.8/3.4 |
| sql | 1.64 | 1.37 | 19/13 | 9/12 | 39/48 | 7/11 | 14/13 | 6/1 | 5/1 | 2/2 | 0.4/0.4 | 4.8/4.7 | 1.9/1.1 | 1.7/3.2 |
| charonvg-rgba | 1.62 | 1.37 | 36/24 | 0/0 | 0/0 | 0/0 | 0/1 | 2/1 | 53/64 | 8/9 | 0.2/0.2 | 0.8/0.8 | 0.2/0.1 | 5.8/7.1 |
| basic | 1.52 | 1.35 | 25/14 | 16/19 | 40/49 | 1/2 | 3/3 | 2/3 | 11/9 | 2/2 | 0.6/0.4 | 2.0/1.8 | 0.3/0.2 | 2.9/4.7 |
| sat | 1.72 | 1.34 | 28/22 | 9/12 | 34/39 | 4/5 | 5/6 | 3/3 | 15/8 | 2/4 | 1.9/1.6 | 4.3/3.5 | 1.0/0.3 | 1.5/4.1 |
| xz | 1.63 | 1.33 | 54/40 | 9/11 | 11/16 | 0/1 | 1/1 | 1/1 | 18/18 | 6/11 | 0.7/0.5 | 1.1/1.3 | 0.1/0.1 | 7.0/6.1 |
| deflate | 1.56 | 1.32 | 51/40 | 3/4 | 30/40 | 0/1 | 1/1 | 1/0 | 10/8 | 3/6 | 0.5/0.4 | 3.5/2.8 | 0.7/0.6 | 3.8/5.9 |
| ppm | 1.53 | 1.31 | 47/44 | 2/2 | 44/45 | 0/1 | 1/2 | 1/0 | 2/2 | 2/4 | 0.4/0.3 | 2.1/2.3 | 0.3/0.4 | 1.6/1.9 |
| sarcasm-med-x64 | 1.51 | 1.30 | 10/5 | 2/3 | 67/72 | 1/2 | 10/9 | 3/2 | 3/3 | 4/4 | 1.4/1.4 | 5.5/4.9 | 1.2/1.2 | 2.8/2.2 |
| erosion | 1.51 | 1.29 | 65/58 | 2/3 | 20/24 | 0/2 | 2/2 | 3/0 | 7/8 | 2/2 | 0.5/0.3 | 1.2/1.1 | 0.3/0.2 | 9.3/6.8 |
| neural | 1.49 | 1.28 | 49/38 | 0/0 | 47/59 | 0/0 | 0/0 | 0/0 | 1/1 | 2/1 | 0.1/0.1 | 1.2/1.1 | 0.1/0.1 | 6.9/8.2 |
| noise | 1.52 | 1.24 | 55/41 | 7/14 | 23/29 | 0/1 | 2/2 | 1/0 | 11/12 | 1/1 | 0.7/0.5 | 0.9/0.6 | 0.5/0.1 | 11.1/10.8 |
| charonvg-scene | 1.48 | 1.22 | 47/34 | 1/1 | 9/9 | 0/2 | 3/2 | 4/2 | 23/30 | 12/20 | 0.8/0.9 | 2.1/1.6 | 0.6/0.5 | 11.5/8.0 |
| qoi | 1.56 | 1.17 | 59/50 | 4/7 | 0/0 | 0/0 | 0/0 | 0/0 | 36/41 | 2/1 | 0.2/0.3 | 0.1/0.1 | 0.0/0.0 | 9.8/8.8 |
| git | 1.24 | 1.15 | 47/22 | 19/46 | 9/6 | 0/0 | 0/1 | 1/1 | 23/23 | 1/1 | 0.2/0.2 | 0.2/0.2 | 0.1/0.1 | 4.5/13.7 |
| markdown | 1.48 | 1.14 | 20/19 | 7/7 | 5/6 | 1/4 | 8/7 | 8/5 | 49/50 | 4/3 | 2.0/2.3 | 5.1/5.2 | 1.2/0.8 | 2.0/2.8 |
| **mean** | 1.57 | 1.42 | 35/28 | 9/12 | 26/31 | 2/4 | 5/6 | 5/2 | 14/14 | 3/4 | | | | |

## Where the excess is

By opcode, each program weighted by upstream's time for it. We take 142% of upstream's cycles; these are the 42%:

| Where | Excess, % of upstream's cycles | Whose |
|---|---:|---|
| Dispatch: `code[pc]`, range check, jump table (execute.blood 79 to 82) | +15.4 | interpreter |
| Head of the loop: moves, spills and reloads without a source line | +11.6 | interpreter |
| `malloc` and `free`, nearly all under `SpareParts.give_nodes` and `copy_nodes` when more than 4,096 parts are free | +7.2 | gc |
| FASTCALL, FASTCALL1, 2, 2K | +5.1 | builtins |
| GETTABLEKS 2.5, GETTABLE 1.1, GETGLOBAL 0.6 | +4.2 | tables |
| Marking and sweeping | +2.4 | gc |
| Functions in table.blood, half of it `index_chain_str`, `index_chain` and `Table.find` | +2.0 | tables |
| GETUPVAL | +1.5 | calls |
| CALL 1.4, functions in do.blood and func.blood 1.0 | +2.4 | calls |
| All other arms together: arithmetic, comparisons, MOVE, loads, RETURN | -9 | |

The arms look cheap because upstream dispatches at the end of each arm, so its arms include what we have at the head.

## Instructions per opcode

Counted with an instrumented upstream (same bytecode) and samples of the instruction counter. All in, a program runs 74.9
instructions per opcode here and 49.1 upstream. The goal of 0.6x is about 30.

| Opcode | Share of opcodes | Ours | Upstream | | Opcode | Share | Ours | Upstream |
|---|---:|---:|---:|---|---|---:|---:|---:|
| (dispatch) | 100% | 8.5 | in the arms | | (head of the loop) | 100% | 6.3 | in the arms |
| GETTABLEKS | 11.8% | 47 | 33 | | MOVE | 8.1% | 25 | 23 |
| GETTABLE | 6.2% | 56 | 44 | | CALL | 4.9% | 87 | 78 |
| LOADN | 4.6% | 7 | 11 | | ADD | 4.3% | 22 | 22 |
| RETURN | 4.1% | 42 | 51 | | GETUPVAL | 4.0% | 36 | 17 |
| ADDK | 3.7% | 19 | 17 | | FORNLOOP | 2.9% | 26 | 21 |
| JUMPIFNOTLT | 2.8% | 27 | 32 | | FASTCALL2 | 2.6% | 79 | 22 |
| JUMPXEQKS | 2.4% | 21 | 25 | | GETGLOBAL | 2.2% | 50 | 24 |
| JUMPIFNOTEQ | 2.0% | 40 | 32 | | SETTABLEKS | 2.0% | 57 | 58 |
| FASTCALL2K | 2.0% | 65 | 24 | | JUMPXEQKN | 1.9% | 36 | 33 |
| SETTABLE | 1.7% | 52 | 54 | | FASTCALL1 | 1.0% | 48 | 22 |

No opcode dominates, and pairs are spread as well: GETTABLEKS GETTABLEKS 2.4%, MOVE MOVE 2.2%, GETTABLEKS GETTABLE 1.9%, MOVE CALL 1.8%,
LOADN JUMPIFNOTLT 1.5%, FORNLOOP GETTABLEKS 1.3%, GETUPVAL MOVE 1.2%, JUMPXEQKS JUMPXEQKS 1.1%, MUL ADD 1.0%, ADD GETTABLE
1.0%. The 45 most frequent pairs cover 38% of all.

## What limits the cycles

- Programs that stay in the first level cache (qoi, charonvg, xz, neural, erosion, git, richards) run 4.5 to 5.8 instructions per
  cycle. There only fewer instructions help. Loads that wait for stores are frequent (one in 60 to 100 instructions), but copying MOVE's
  value in halves removed a fifth to a half of them without a measurable change in cycles.
- Programs that allocate (stinky, raytrace, sql, physics, air, cdx, regex) run at 2.7 to 3.5, and have 1.3 to 3.5 times upstream's
  misses of the second level cache and of the first level TLB. There the layout of tables and what the collector touches count.
- Mispredictions are close to upstream's, also with a single indirect jump for all opcodes.

## Checked

- `f(a, id).field` as described in the README copies nothing in vm/: the only functions of the built command that contain a copy of a
  buffer are the ones that copy tables, `buffer.tostring`, `typeof` when it isn't a fast call, and rare paths.

## Hot functions as machine code: the new default

State: commit e5046e1. Cycles are ours / upstream's, 8 runs of each program, both in turns on a quiet core; single programs vary by 10 to 15%,
the means by about 2%. *Default* has no flags on both sides, so it compares our machine code with upstream's interpreter. *Native* is
`--codegen` on both sides, *Interpreter* is our `--no-codegen`, and *Both -O2* is that with -O2 on both sides.

*Interpreted* is the share of all opcodes that still run in the interpreter, in percent. *Machine code*, *Tables* (table.blood), *New, collector*
and *Library* are shares of our cycles in the default mode. A request is machine code returning to the VM to have something done.

| Program | Default | Native | Interpreter | Both -O2 | Machine code | Interpreted | Tables | New, collector | Library | Requests per 1,000 opcodes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| compiler-physics | 1.55 | 1.70 | 1.87 | 1.62 | 32 | 18.5 | 7 | 24 | 10 | 74.4 |
| sarcasm-med-x64 | 1.48 | 1.70 | 1.37 | 1.44 | 21 | 9.1 | 41 | 14 | 3 | 184.4 |
| http | 1.46 | 1.64 | 1.75 | 1.44 | 18 | 10.2 | 9 | 16 | 33 | 124.1 |
| typeset | 1.41 | 1.25 | 1.59 | 1.49 | 45 | 2.5 | 7 | 21 | 10 | 44.1 |
| cdx | 1.32 | 2.13 | 1.75 | 1.61 | 53 | 0.8 | 2 | 24 | 5 | 67.2 |
| luau_interp | 1.23 | 1.40 | 1.64 | 1.38 | 41 | 11.2 | 8 | 12 | 10 | 51.4 |
| sat | 1.19 | 1.73 | 1.58 | 1.42 | 34 | 2.7 | 20 | 16 | 12 | 97.6 |
| sql | 1.19 | 1.23 | 1.52 | 1.27 | 45 | 1.1 | 12 | 29 | 3 | 45.6 |
| regex | 1.18 | 1.47 | 1.20 | 1.25 | 35 | 2.1 | 11 | 29 | 2 | 116.4 |
| air | 1.16 | 1.47 | 1.68 | 1.65 | 56 | 6.1 | 8 | 14 | 1 | 27.9 |
| raytrace | 1.15 | 1.53 | 1.76 | 1.49 | 47 | 1.6 | 1 | 41 | 1 | 15.1 |
| zef | 1.14 | 1.04 | 1.40 | 1.64 | 51 | 7.9 | 4 | 13 | 2 | 16.4 |
| markdown | 1.05 | 1.23 | 1.14 | 1.26 | 20 | 4.3 | 2 | 15 | 45 | 95.6 |
| basic | 1.02 | 1.27 | 1.38 | 1.43 | 53 | 0.9 | 11 | 9 | 10 | 60.4 |
| richards | 1.01 | 0.94 | 1.25 | 1.42 | 68 | 12.5 | 6 | 0 | 1 | 15.5 |
| git | 0.95 | 1.00 | 1.09 | 1.00 | 48 | 0.5 | 2 | 2 | 19 | 96.0 |
| physics | 0.88 | 1.45 | 1.36 | 1.00 | 47 | 1.5 | 2 | 38 | 1 | 44.3 |
| stinky-n-body | 0.75 | 0.95 | 1.33 | 1.15 | 71 | 2.0 | 2 | 13 | 0 | 24.0 |
| vibechess | 0.69 | 1.26 | 1.41 | 1.26 | 57 | 0.7 | 5 | 16 | 7 | 11.8 |
| stinky-richards | 0.69 | 1.04 | 1.02 | 1.08 | 68 | 2.4 | 2 | 14 | 0 | 26.7 |
| xz | 0.64 | 1.06 | 1.35 | 1.21 | 50 | 13.3 | 1 | 5 | 1 | 5.1 |
| ppm | 0.63 | 1.09 | 1.10 | 1.31 | 68 | 4.4 | 7 | 5 | 2 | 6.2 |
| deflate | 0.57 | 1.03 | 1.13 | 1.09 | 79 | 3.1 | 1 | 4 | 1 | 3.1 |
| erosion | 0.52 | 1.01 | 1.26 | 1.10 | 50 | 12.5 | 0 | 6 | 3 | 4.5 |
| charonvg-scene | 0.50 | 1.11 | 1.13 | 1.14 | 21 | 15.7 | 5 | 16 | 1 | 6.0 |
| noise | 0.41 | 1.00 | 1.11 | 1.11 | 77 | 0.7 | 0 | 8 | 4 | 4.4 |
| neural | 0.39 | 1.04 | 1.12 | 1.16 | 88 | 0.5 | 0 | 2 | 1 | 0.4 |
| qoi | 0.29 | 0.88 | 0.99 | 0.98 | 87 | 1.6 | 0 | 0 | 1 | 0.0 |
| charonvg-rgba | 0.25 | 0.91 | 1.02 | 1.09 | 48 | 4.1 | 0 | 7 | 1 | 0.0 |
| **mean** | 0.83 | 1.23 | 1.33 | 1.28 | | | | | | |

**Late compilation is not the main reason.** In 20 of the 29 programs at most 6.1% of the opcodes are interpreted, and with the 24 runs of
`perfsuite` it is about a third of that. Nearly all of them run before their function is compiled. Only in air do most belong to functions
that never are, and in erosion and sarcasm 37% and 23% belong to loops that go on in the interpreter after it. `--codegen`, which
compiles everything at the start, runs 0 to 14% fewer instructions than the default in all programs but xz (-26%) and erosion (-34%).

**What keeps programs slow is the work that machine code hands over.** Entering it again costs 12 to 27 cycles per request in most programs, up to 40.
With the functions that take requests apart it is 22% of the cycles in git, 18% in http and sat, 15% in markdown, 12% in regex, luau_interp
and sarcasm, and 10% or less elsewhere. The rest is the work itself: tables, new objects and the collector, strings. Numbers in
brackets are requests per 1,000 opcodes:

| Program | Why it gains little |
|---|---|
| compiler-physics | 18.5% interpreted: 47 functions get hot one after the other, in 18 batches. Field assignments that miss their slot (21), native functions called (12: `tostring`, `type`), comparisons (7) |
| sarcasm-med-x64 | `t[k]` with keys that aren't in the array: reads (82) and writes (79). 41% of the time is in table.blood |
| http | `string.sub` (34), `table.insert` (22), `string.char` (13), other library functions (18); a third of the time is the library |
| typeset | Writes to number keys outside of the array (14), `string.sub` (6). Memory grows from 16 to 62 MB, and it runs only 1.8 instructions per cycle |
| cdx | Comparisons of strings (39), DUPTABLE (10), the collector |
| luau_interp | `string.sub` (17), new tables and their elements (17), 11% interpreted |
| sat | `string.sub` (20), number keys outside of the array (19), `t[k]` (19), comparisons (12) |
| sql | DUPTABLE (21), writes to `t[k]` (14), the collector |
| regex | New tables (42) and their elements (25), `t[k]` (36) |
| air | New closures (12). Its largest functions have 18,000 to 37,000 instructions without a loop and are called 800 times: they never count to 20,000, and make up most of what is interpreted |
| raytrace | 41% of the time is new tables and the collector |
| zef | 8% interpreted, and calls between compiled and interpreted functions (6) |
| markdown | 45% of the time is patterns, `string.sub` (30) and concatenation (21) |
| basic | `t[k]` outside of the array (37), `string.lower` and `tostring` (14) |
| richards | 12.5% interpreted, because it starts no collection by itself, and nothing is compiled before one. Assignments to fields that are nil (16): each one is a request, also `pkt.link = nil` when it is nil already |
| git | 95 calls of `bit32` functions that are kept in local variables, so they aren't fast calls |
| physics | DUPTABLE (35); 38% of the time is new tables and the collector |


## The candidate 745641b

Built with tools/build.sh; the start of the phase (14d11c2) with the same aligned compiler. Cycles are the median of 5 rounds in which all versions
took turns on a quiet core, 4 runs per program; values with * are full runs of 24, which weigh warm-up as `perfsuite` does. Single programs
are good to 5 to 10%, the means to 2%. Against the start no program is slower there, interpreted (mean 0.85) or by default (0.47).

| Program | Start | Interpreted | Instructions | Default | Instructions |
|---|---:|---:|---:|---:|---:|
| compiler-physics | 1.55 | 1.43 | 1.41 | 1.46* | 1.10 |
| http | 1.51 | 1.24 | 1.31 | 1.29* | 1.21 |
| base64 | 1.74 | 1.52 | 1.77 | 1.21* | 1.23 |
| air | 1.69 | 1.58 | 1.57 | 1.14* | 0.70 |
| sat | 1.50 | 1.26 | 1.50 | 1.12* | 1.00 |
| sarcasm-med-x64 | 1.35 | 1.11 | 1.26 | 1.05 | 0.95 |
| regex | 1.36 | 1.35 | 1.35 | 0.99* | 0.87 |
| sql | 1.58 | 1.39 | 1.50 | 0.99* | 0.77 |
| typeset | 1.68 | 1.59 | 1.40 | 0.98* | 0.67 |
| raytrace | 1.72 | 1.70 | 1.52 | 0.98 | 0.45 |
| markdown | 1.19 | 0.98 | 1.08 | 0.94 | 0.94 |
| luau_interp | 1.52 | 1.35 | 1.68 | 0.89* | 0.94 |
| physics | 1.74 | 1.67 | 1.38 | 0.89 | 0.58 |
| zef | 1.75 | 1.41 | 1.68 | 0.87 | 0.74 |
| cdx | 1.94 | 1.89 | 1.58 | 0.87* | 0.69 |
| basic | 1.45 | 1.30 | 1.48 | 0.74 | 0.63 |
| richards | 1.49 | 1.29 | 1.61 | 0.61 | 0.55 |
| ppm | 1.38 | 1.28 | 1.50 | 0.61 | 0.43 |
| vibechess | 1.45 | 1.27 | 1.48 | 0.57 | 0.45 |
| stinky-n-body | 2.39 | 1.32 | 1.46 | 0.56 | 0.49 |
| stinky-richards | 2.28 | 1.18 | 1.40 | 0.56 | 0.49 |
| xz | 1.54 | 1.32 | 1.49 | 0.52 | 0.38 |
| charonvg-scene | 1.35 | 1.06 | 1.18 | 0.51 | 0.41 |
| deflate | 1.30 | 1.11 | 1.44 | 0.49 | 0.35 |
| git | 1.28 | 1.13 | 1.27 | 0.42 | 0.32 |
| noise | 1.25 | 1.21 | 1.48 | 0.40 | 0.33 |
| neural | 1.28 | 1.23 | 1.53 | 0.37 | 0.36 |
| erosion | 1.36 | 1.15 | 1.43 | 0.32 | 0.25 |
| qoi | 1.46 | 1.00 | 1.26 | 0.25 | 0.17 |
| charonvg-rgba | 1.13 | 0.91 | 1.25 | 0.25 | 0.22 |
| **mean of the short runs** | 1.52 | 1.29 | 1.43 | 0.70 | 0.55 |

### A busy machine is another matter

On a PC with 50 to 100 runnable threads, upstream itself runs at 2 instructions per cycle instead of 4.4, and what we load from main memory counts.
Medians, by default, 6 runs; loads and misses per 1,000 of upstream's instructions, ours / upstream's:

| Program | Quiet | Busy | Misses of L2 | Loads from main memory |
|---|---:|---:|---:|---:|
| regex | 0.99 | 1.48 | 3.2 / 1.2 | 0.30 / 0.03 |
| compiler-physics | 1.46 | 1.46 | 4.3 / 2.1 | 2.7 / 1.7 |
| base64 | 1.21 | 1.32 | 0.7 / 0.4 | 0.01 / 0.01 |
| sql | 0.99 | 1.26 | 2.7 / 1.3 | 0.85 / 0.27 |
| raytrace | not run in full | 1.07 | 3.2 / 2.2 | 1.9 / 1.1 |
| cdx | 0.87 | 1.05 | 2.7 / 1.5 | 1.3 / 0.9 |
| typeset | 0.98 | 0.91 | 2.8 / 1.8 | 1.2 / 0.8 |

f045c4f raised these loads by half for sql (0.88 to 1.33): instructions -10%, cycles +11% on the busy PC, and -7% on the quiet core. Judge changes
to the layout of objects under load too: `tools/busy.py BUILD...` runs these seven programs in turns with upstream and counts the same events. It
needs no `perf`.

- **regex and cdx** wait for tables. Machine code alone takes as many cycles as upstream's whole loop, with 4 and 1.7 times its misses.
- **base64** doesn't wait: 23% more instructions, for `string.byte` with four results, `string.char` with three arguments, and the strings they make.
- **http** has 19% more instructions: `string.sub`, `table.insert`, `string.char`.

## Fields 1,024 bytes apart

**No field of the VM that is loaded often may be a multiple of 1,024 bytes away from one that is stored often.** After the store, the processor
(Zen 5) restarts its pipeline at the load, for about 65 cycles, although the two have nothing to do with each other. The event is
`bp_redirects.resync`. A test in codegen/bluau_layout_tests.blood holds the offsets that machine code uses against each other.

It showed when the pools for table parts came (7d80013). The address of the node pool was at 0x620 and `VM_TOP`, which every call and return
stores, at 0x220. With the same instructions, richards, stinky-richards and stinky-n-body took 1.6 to 1.7 times the cycles, and basic 1.3 times.
Nothing but the distance was changed here:

| Distance in bytes | Restarts in richards | Restarts in stinky-n-body |
|---:|---:|---:|
| 1,024 | 73 to 130 M | 81 to 88 M |
| 2,048 | 65 to 91 M | 81 to 88 M |
| 1,088 | 1 to 3 M | 0.8 M |
| 1,280 | 2 to 8 M | 0.8 M |
| 1,536 | 1 M | 0.6 M |

Up to b7d9997 there was no such pair: over 28 programs, restarts take at most 3% of the cycles, with and without machine code, about as in upstream.
A C program with one such store and load shows no restarts, so what else it takes isn't known. To look for it, sample the event: the
instruction in front of the sampled address is most often the load.

## Tried without a win

- **Runtime inliner** (`--jit-inliner`): 0.7% fewer instructions in the mean of 13 programs. basic -8.7%, vibechess -8.3%, noise -5.1%, the
  others within 3%, while short runs pay for the work itself: luau_interp +14%, zef +12%. It stays off.
- **Tables aligned to cache lines** (`@align(64)`, their 64 bytes otherwise straddle two): 4 to 5% fewer misses of both cache levels, cycles
  between -1.5% and +4% over 18 programs in two series. Nodes aligned to 32 bytes on top: +0.4% instructions, no fewer misses.
- **MOVE copying the value in two halves**: up to half of the loads that wait for a store are gone, no change in cycles.

## Loading

One load of a chunk by a new state, in thousands of instructions: before, now, and upstream's. Repeated loads take 16 to 35% fewer cycles.

| Chunk | Before | Now | Upstream | | Chunk | Before | Now | Upstream |
|---|---:|---:|---:|---|---|---:|---:|---:|
| air | 11,200 | 3,700 | 4,900 | | physics | 4,500 | 2,600 | 1,700 |
| typeset | 5,700 | 3,800 | 3,100 | | sql | 2,600 | 1,700 | 1,100 |
| git | 1,300 | 900 | 700 | | | | | |

What is left is flat: a function has up to seven small arrays, each allocated and freed on its own. Sharing them between the functions of a chunk
would save perhaps a third. Loading is about 2.5% of what it takes to start a large script, the rest is parsing and compiling.

## Left on purpose

- **Running -O2 code by default.** `bluau FILE -O2` runs 5.8% fewer instructions than -O1 in the mean: physics -25%, qoi -22%, xz -19%, vibechess
  -15%, cdx -13%, typeset -12%, raytrace -11%, erosion -7%, deflate -6%, markdown and richards -5%, compiler-physics, stinky-n-body and basic
  -4%, sarcasm -3%, http and noise -2%, the other twelve under 2%. It isn't done for two reasons. Upstream gets most of it with -O2 too, so
  it says nothing about the interpreters. And inlined functions would have to be put back into tracebacks, `debug.info`, the levels of
  `error` and `getfenv`, and the depth at which the stack overflows.
- **Huge pages.** `GLIBC_TUNABLES=glibc.malloc.hugetlb=1` on a system with `madvise` as its setting, which the cloud machines and this PC have:
  -2.9% cycles in the mean of 11 programs, sarcasm -10%, sql -7%, the others within the noise. Safe code can't ask for them. Blood would have to
  offer it, for instance as an option of its runtime that calls `madvise(MADV_HUGEPAGE)` for buffers of several MB.
