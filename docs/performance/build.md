# Builds

Area: tools/build.sh, tools/pgo/, cli/ and the packages around `require`. State: 2026-12-23. What is still being measured says so.

Every number is the mean over programs that the benchmarks use and the training set doesn't have. Cycles are the least of 4 to 9
alternating runs on a busy PC (Ryzen 9 7900X, clang and lld 23.1.5). When a comparison was repeated, its mean moved by up to 2%, for
the interpreter by up to 5%. Instructions are exact.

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
Its cycles are not comparable yet: in the plain build the dispatch block fits into a cache line, in both others it doesn't
(`tools/check-dispatch.py`, up to 14% by itself). The first figures, 1.11 and 1.08, include that.

Proposal: LTO for `bluau-compile`, `bluau-ast` and `bluau-analyze`, none for `bluau`. It isn't the default of tools/build.sh yet. Open:
which kind, by the time a build takes after a small edit, and `ld.lld` on the cloud machines, without which builds would differ.

## Profile-guided optimization (PGO)

`tools/pgo/train.sh` runs instrumented commands on `tools/pgo/scripts/` and merges the counts so that each kind of work has the same
weight. It takes four seconds. A profile only fits a build with the same LTO flags.

PGO alone, against the plain build of the same code (14d11c2, before the work on performance):

| | Programs | Instructions | Cycles |
|---|---:|---:|---:|
| Parse, compile, generate code, JSON | 22 | 0.931 | 0.912 |
| Type check | 22 | 0.924 | 0.91 to 0.93 |
| Interpret | 13 | 1.008 | 0.94, 0.98, 0.99 in three runs |

For the interpreter, the dispatch block crosses a cache line in both builds, so they can be compared. A profile neither aligns that block
nor copies it: one jump is still shared by all opcodes (17.8% of all taken branches in one program).

**PGO together with LTO is not known yet.** The builds measured so far (0.89 and 0.85 of the instructions) used a profile from a build
without LTO, of which LLVM discarded the hottest 800 to 2,300 functions. They are being repeated.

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
- The dispatch block of the interpreter: whether options of LLVM can align it or copy it into each arm is being tried, together with
  the `interpreter` area.
