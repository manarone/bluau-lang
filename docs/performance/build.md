# Builds

Area: tools/build.sh, tools/pgo/, cli/ and the packages around `require`. State: 2026-12-24. What is still being measured says so.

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

**Proposal, not landed yet:** ThinLTO by default for `bluau-compile`, `bluau-ast` and `bluau-analyze`, with a switch to leave it out for
builds that nobody measures. It moves the numbers of these three for everybody, and needs `ld.lld` on the cloud machines.

## Profile-guided optimization (PGO)

`tools/pgo/train.sh` runs instrumented commands on `tools/pgo/scripts/` and merges the counts so that each kind of work has the same
weight. It takes four seconds. A profile only fits a build with the same LTO flags.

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

What is left without the loop is within the noise, so a release build of `bluau` should do without a profile. Older figures of 0.94 to 0.99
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

## Start, exit and files

| | Before | Now | Upstream |
|---|---:|---:|---:|
| 20,000 `require` of loaded modules | 677 ms | 193 ms | 501 ms |
| 200 small modules | 18.1 ms | 11.8 ms | 10.9 ms |
| `bluau-analyze` on an empty file, several cores (partly by changes in other areas) | 5.4 ms | 3.9 ms | |

- `require` looked up every module twice and listed folders that it only passed through. The rest of the second line is compiling.
- `bluau-analyze` started threads for a single module. Now it does when two are waiting.
- Lines printed to a terminal appeared only after 16 KB or at the end. Now each `print` is written at once there, as upstream does.

## Tried

- **Ending the process without freeing memory:** 0 to 1% on a heap of a million tables, 0.05% in the type checker. Not worth it.
- **BOLT** on top of LTO and PGO: `bluau` crashes at the start, the type checker needs 2 to 3% fewer cycles. Not worth it.
- **`BLOOD_RELEASE_CC=clang`** instead of LLVM inside `blood`, for a plain build: a binary of the same size. Speed not compared.

## Asks

- Whoever runs the cloud machines: `ld.lld` of their clang's version (18) there, before LTO becomes the default.
