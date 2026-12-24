# Whole programs

What the large benchmark programs (`vibemark67/`, `zefbench/`) spend their time on, and what follows for each area. Owner of this
file: the `programs` area. State: 2026-12-23, before the work of this phase, commit 14d11c2.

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
