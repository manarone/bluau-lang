# Builds

Area: tools/build.sh, tools/pgo/, cli/ and the packages around `require`. State: 2026-12-24.

Every number is the mean over programs that the benchmarks use and the training set doesn't have. Cycles are the least of 4 to 9
alternating runs on a busy PC (Ryzen 9 7900X, clang and lld 23.1.5). When a comparison was repeated, its mean moved by up to 2%, for
the interpreter by up to 5%. Instructions are exact.

## The interpreter's code, aligned to cache lines

tools/build.sh builds `bluau` and `bluau-vm` through tools/clang-aligned, which adds two options of clang for the few units that define
a copy of `Vm.run`. **A plain `blood build` doesn't get them, so measure only what tools/build.sh built.** Against the same build
without them (code of e4f2d14, `--no-codegen`, 13 programs, the same instructions in all):

| | Cycles | Dispatch block fits into a line, of 24 copies of the loop in four states of the source |
|---|---:|---:|
| none | 1 | 1 |
| `-mllvm -align-all-nofallthru-blocks=6`: the code of every opcode starts a line | 0.94 to 0.95 in three runs | 18 |
| `-falign-loops=64`: the head of the loop starts a line | 1.005 in one run | 22 |
| **both** | **0.94** in one run | **22** |

- Nearly all of the gain is in the first option. Each alone puts the dispatch block of the measured build at the same place, and only
  the first made it faster. The second takes care of the copies in which another block falls into the dispatch block. The first
  leaves those alone.
- The two copies that never fit have blocks of 59 and 64 bytes. They start 7 bytes into the line, so no more than 57 bytes fit.
- Best programs: pcmmix 0.81, life 0.90. Worst: crypto-aes 1.01.
- It costs 200 KB. A rebuild takes no longer.
- Without LTO, clang's options reach the machine code only when compiling, and the manifest can pass options only to the linker. With
  LTO it is the other way round, but that costs the interpreter 4 to 5% more instructions. Hence the script.
- Tried: options that let LLVM copy the dispatch block into each arm (`-tail-dup-size` and its relatives). They copy nothing.

Three states of the interpreter, all aligned like this, against 356e8dc: 3267a5b executes 1.055x the instructions in 1.083x the cycles,
b57e015 1.019x the instructions in 0.995x the cycles.

## Functions that small scripts call, next to each other

`bluau` took 1.3 to 1.4 times as much memory as upstream for a small script. The heap was the smaller part of that: an empty script calls
functions of 0.3 MB, but they were scattered over 6 MB of code. The kernel maps a file in windows of 64 KB around each place that runs
(larger ones if the file was written a moment ago), so 4.5 MB of code came into memory for them. Now it is 0.5 MB, and 2.4 instead of
5.7 MB for life.lua.

Now tools/build.sh links `bluau` twice. tools/clang-aligned links it with symbols, tools/order-functions.py runs it on three small
scripts and the training set of PGO with a breakpoint on every function, and the second link puts what the empty script calls first,
then what a script with a module, globals, tables and strings adds, then the rest of what any script called. That is 2.7 of 6 MB.

Peak in KB, default mode, the middle one of three runs, code of f12e407:

| | Upstream | Without order | Ordered | Ordered, `--release` |
|---|---:|---:|---:|---:|
| Empty script | 5,864 | 7,484 | **3,400** | 3,432 |
| life.lua | 6,740 | 9,296 | **6,108** | 5,828 |
| shootout/heapsort.lua | 7,036 | 9,944 | **6,756** | 6,688 |
| sunspider/3d-cube.lua | 6,924 | 9,760 | **6,472** | 6,360 |
| vibemark67/typeset.lua | 16,848 | 27,972 | 26,036 | 25,356 |
| zefbench/cdx.lua | 13,276 | 20,276 | 17,544 | 16,848 |

- The heap of heapsort.lua is as large as upstream's: 1.33 MB of private memory at most, upstream 1.42. Upstream gives half of it back before
  it exits, so comparing the last moment shows 1.29 against 0.65. The last two scripts are too large because of their heaps.
- Nothing can get old: the order comes from the binary itself, at every link. That takes 2 seconds.
- The same source gives the same order, in any folder, so a second build is the same file. That needed three things: the tool answers for the clock, because the
  collector looks at it; the scripts run from /tmp/bluau-order, because longer paths call other functions; functions that equally many
  scripts call stay in the order they had.
- If a step fails (GNU ld before 2.43, no Python, no `ptrace` in a sandbox, a script that fails), `bluau` is linked as before and build.sh
  says why.
- No cycles won or lost: 1.007, 1.013 and 0.993 in three runs of the 13 programs with `--no-codegen`, 1.005 in one with `--codegen`.
  Single programs moved by up to 18% in one run and not in the next. typeset.lua and cdx.lua miss the first-level instruction TLB 0.2 to
  0.6 times as often, but there are too few of these misses to see it in the cycles. All dispatch blocks still fit into a line.
- With lld, Blood runs the linker without asking `$BLOOD_CC`, so build.sh sets `BLOOD_DIRECT_LD=0`.
- Functions that Blood marks as cold are in sections named `.text.unlikely.NAME`. Some of them run at every start.
- Tried first: a fixed rule, packages in the order in which they matter. It saved 0.1 to 0.4 MB.
- Compare memory only between binaries that were written at about the same time. The same one took 4.0 to 4.5 MB for an empty script right
  after the build and 3.7 MB later.

## The release build

`tools/build.sh --release` builds into `build/release/`, for using bluau: link-time optimization for `bluau-compile`, `bluau-ast`,
`bluau-analyze` and `bluau-bytecode`, the aligned interpreter as in the plain build, and no profile. The plain build stays the one that
everybody works on and measures with, because a rebuild is nine times as fast. The two have folders of their own, so that perfsuite and
parity.sh never take the one for the other.

Against upstream's usual build, code of 20264b1. Upstream with LTO is the same with CMake's `INTERPROCEDURAL_OPTIMIZATION`; compare a
release build of ours with that. Instructions, cycles:

| | Programs | Upstream with LTO | Ours, plain | Ours, release |
|---|---:|---:|---:|---:|
| Parse, compile, generate code, JSON | 25 | 1.00, 1.03 | 0.382, 0.385 | 0.348, 0.340 |
| Type check | 22 | 0.99, 0.97 | 0.435, 0.322 | 0.385, 0.280 |
| Interpret | 13 | 1.00, 0.98 | 1.518, 1.22 | 1.518, 1.25 |

The interpreter executes the same instructions in both of our builds, and 3% is what repeated runs of it differ by. `bluau-bytecode`
executes 6% fewer instructions (one file). Without `ld.lld` the script says so and builds without LTO.

## Link-time optimization (LTO)

**`--lto` does nothing if there is no `ld.lld`, and Blood doesn't say so.** This PC and the cloud machines have none, which is why it once
seemed to change nothing. A linker that fits clang is in `~/.cache/luau-blood-ref/llvm-tools/bin` on this PC.

Against the plain build (`blood build`, already -O3) of the same code, 1c6c72b, without a profile:

| | Programs | ThinLTO: instructions, cycles | Full LTO: instructions, cycles |
|---|---:|---:|---:|
| Parse, compile, generate code, JSON | 22 | 0.913, 0.924 | 0.896, 0.931 |
| Type check | 22 | 0.889, 0.887 | 0.885, 0.882 |
| Interpret | 13 | 1.041, ? | 1.051, ? |

The interpreter executes 4 to 5% more instructions. The likely reason, not looked into yet: functions of other units are inlined into its
loop and take its registers.
Its cycles were measured before the loop was aligned and say nothing.

Building `bluau-analyze` again after a small edit, on the busy PC (two edits):

| | CPU | Until it is done |
|---|---:|---:|
| No LTO | 9 s | 28 to 32 s |
| ThinLTO | 78 to 81 s | 79 to 85 s |
| Full LTO | 78 to 86 s | 114 to 167 s |

So it is only in the release build, where full LTO is used. ThinLTO gains the same and builds sooner, but not fast enough for daily work.

## Profile-guided optimization (PGO)

**Not part of any build of tools/build.sh**, because a profile gets old with every change. What it brings on programs that aren't in the
training set is below: about 11% of the cycles on top of LTO in the front commands and the type checker, and a loss in the interpreter.

To make one and use it (with `ld.lld` in the path):

```sh
. tools/env.sh
for c in compile ast analyze; do blood build luau.cli.$c.main --lto full --pgo generate -o build/pgo/bluau-$c; done
blood build luau.cli.run.main --pgo generate -o build/pgo/bluau
tools/pgo/train.sh build/pgo build/pgo/profdata
blood build luau.cli.compile.main --lto full --pgo use="$PWD/build/pgo/profdata" -o build/release/bluau-compile
```

`tools/pgo/train.sh` runs instrumented commands on `tools/pgo/scripts/` and merges the counts so that each kind of work has the same
weight. It takes four seconds.

PGO alone, against the plain build of the same code (14d11c2, before the work on performance):

| | Programs | Instructions | Cycles |
|---|---:|---:|---:|
| Parse, compile, generate code, JSON | 22 | 0.931 | 0.912 |
| Type check | 22 | 0.924 | 0.91 to 0.93 |

**The interpreter gets slower with a profile.** Everything aligned, code of 49ffd1e, 13 programs, against the same build without a profile:

| | Instructions | Cycles |
|---|---:|---:|
| `--no-codegen`, profile for all of `bluau` | 1.042 | 1.04, 1.04 in two runs |
| `--no-codegen`, profile for all but the loop | 0.995 | 0.98 |
| Machine code, profile for all of `bluau` | 0.984 | 0.97 |
| Machine code, profile for all but the loop | 0.984 | 0.99 |

What is left without the loop is within the noise, so `bluau` does without a profile. Older figures of 0.94 to 0.99
for the interpreter came from builds that weren't aligned.

PGO on top of LTO, against LTO alone, and what that means against upstream (code of 49ffd1e):

| | Programs | Instructions | Cycles | Cycles against upstream, both with LTO and PGO | Without PGO: ours with LTO, upstream's usual build |
|---|---:|---:|---:|---:|---:|
| Parse, compile, generate code, JSON | 25 | 0.881 | 0.896 | 0.48 | 0.50 |
| Type check | 22 | 0.847 | 0.881 | 0.45 | 0.41 |

These are means. The worst programs are further from the goal: parsing typeset.lua takes 0.85x upstream's cycles without PGO, checking
richards.lua with the old solver 0.70x.

**The instrumented build needs the same LTO flags as the final one.** Otherwise the functions have another shape, LLVM discards the
counts of the hottest ones, and PGO seems to bring nothing: that was the first result here. Blood prints "pgo: N stale fn(s)" after
such a build. 2,284 of them were the mistake, 5 to 13 are normal. About 200 are normal for `bluau`: small functions that only the
other commands have on their own.

**A profile ages fast.** After 125 commits, one evening, 70% of the functions and 63% of the counts still matched, and `Vm.run` was among
the lost. So the profile is made at build time and not checked in.

### The same for upstream

Upstream 0.751 with the same training programs, against the build that all other documents compare with (GCC 16.2, -O3, any x86-64).
Instructions, cycles:

| | clang, x86-64-v3 like ours | with LTO | with PGO | with both |
|---|---:|---:|---:|---:|
| Parse, compile, generate code, JSON (21) | 1.04, 1.02 | 0.98, 0.98 | 0.94, 0.96 | 0.89, 0.94 |
| Type check (22) | 0.99, 0.98 | 0.92, 0.91 | 0.87, 0.87 | 0.79, 0.83 |
| Interpret (13) | 0.99, 0.99 | | 1.00, 0.99 | 0.95, 0.97 |

So the compiler and the CPU target we use give no advantage by themselves. A PGO build of ours may only be compared with the last column.

## Start, modules and printing

Ours / upstream's, the least of 8 alternating runs, code of dc3947f with the change to reserved words below. CPU time includes the
kernel, which does most of the work when a command starts or reads small files:

| | Cycles in the command itself | CPU time | CPU time, ours |
|---|---:|---:|---:|
| Start `bluau` with an empty script | 0.32 | 0.54 | 0.8 ms |
| Start `bluau-analyze` | 0.15 | 0.34 | 1.6 ms |
| Start `bluau-compile` | 0.26 | 0.61 | 0.7 ms |
| Start `bluau-ast` | 0.16 | 0.46 | 0.8 ms |
| `require` 200 modules of 4 lines | 0.66 | 0.53 | 8.3 ms |
| `require` a chain of 40 modules | 0.51 | 0.54 | 2.3 ms |
| 20,000 `require` of loaded modules | 0.65 | 0.37 | 311 ms |
| 200,000 `print` of a number, a text and a number with a fraction | 0.32 | 0.33 | 13 ms |
| 300,000 `print` of 60 letters | 0.65 | 0.55 | 13 ms |
| `bluau-compile` on 200 files of 4 lines (60 runs on a quiet core, twice) | 0.71 | 0.83, 0.81 | 3.2 ms |
| `bluau-analyze` on the same files, on several threads | 0.59 | 0.79 | 23 ms |
| The same with `-j1` | 0.49 | 0.55 | 14 ms |

- **`print`** made a string of the VM of every number and looked `__tostring` up over the stack: printing three values took 1.03 of
  upstream's cycles, a line 1.01. Now numbers and strings go straight to the output, unless their type has a `__tostring`. What is left
  for a line is mostly calling a native function.
- **`require`** looked up every module twice, listed folders that it only passed through, and normalized two paths at each step. It asks
  the system about 12 files now, upstream 33. The answer for a loaded module could be remembered, but upstream notices
  if a file has gone in the meantime.
- **Tiny files:** a fifth of the work was to put the 39 reserved words into the table of names, once per file.
- **Files that are nearly empty** are at their limit. One of 4 lines takes 12.1 microseconds, upstream 13.2 to 13.6. At least 5.4 of them are the
  kernel opening, reading and closing it, and 4 are ours, spread over everything that a compiler sets up. For 0.6x, both together would
  have to fit into 8. We make 6 calls to the system per file, upstream 8. Tried: without the read that finds the end of the file, no
  difference; also without looking whether the name is a folder, 11.4 microseconds, but folders can be called `x.luau`. Filling the table of reserved
  words with 1,900 instructions less: no difference in cycles.
- **`bluau-analyze`** started threads for a single module. Now it does when two are waiting. For 200 tiny modules it is still faster
  without: 18 ms with `-j1` on the clock, 25 ms with threads.
- Lines printed to a terminal appeared only after 16 KB or at the end. Now each `print` is written at once there, as upstream does.

## Tried

- **Ending the process without freeing memory:** 0 to 1% on a heap of a million tables, 0.05% in the type checker. Not worth it.
- **BOLT** on top of LTO and PGO: `bluau` crashes at the start, the type checker needs 2 to 3% fewer cycles. Not worth it.
- **`BLOOD_RELEASE_CC=clang`** instead of LLVM inside `blood`, for a plain build: a binary of the same size. Speed not compared.
