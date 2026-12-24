# Type functions

Built-in and user-defined type functions: `analysis/type_function*.blood`, `analysis/builtin_type_functions/`,
`analysis/type_function_runtime/`, and `vm/guest.blood`, which the last one needs.

## Where the work is

Reductions per file, new solver, nonstrict. An attempt is one run of a reducer. "Seen" are the types and packs that the walks for
instances went through. The shares are of all instructions of the command, before this phase.

| File | Reductions | Attempts | In vain | Seen | Share, upstream | Share, ours |
|---|---:|---:|---:|---:|---:|---:|
| air | 19,923 | 29,202 | 82% | 62,571 | 2.3% | 4.3% |
| regex | 3,358 | 7,206 | 78% | 331,039 | 36% | 45% |
| typeset | 3,210 | 3,478 | 20% | 11,724 | 9.6% | 7.8% |
| zef | 3,060 | 7,919 | 80% | 137,744 | 14% | 18% |
| git | 2,409 | 4,430 | 76% | 13,444 | 15% | 12% |
| markdown | 1,120 | 1,117 | 28% | 5,716 | | 9% |
| chess | 1,065 | 1,520 | 62% | 21,336 | | 7% |
| cdx | 1,032 | 1,624 | 65% | 14,636 | 23% | 16% |

- Nearly all reductions come from `reduce` constraints, and 60 to 80% of them see fewer than 16 types. The time went to the few that see
  hundreds: unions of singletons in regex, intersections of tables in zef.
- Attempts in vain are an operand that is still blocked (`len` of a blocked type, 16,281 times in air), or an error that was found
  before and is found again (`add` of tables and a number, 10,626 times in zef in strict mode). Upstream makes the same number of them.

## Numbers

Whole command, `lb -x`, best of 7. Before is 14d11c2, where this phase began, and now is 333f2aa, with the work of the other areas
in it. The file is checked by the new solver. Instructions are the same in each run, but cycles vary by 10% to 50% with the load of the
machine. So the cycles of upstream and of before are the lowest of three to five runs, and those of now are from a single run.

| Benchmark | M instructions: upstream | before | now | M cycles: upstream | before | now | Ratio now: instructions | cycles | memory |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| one | 19.8 | 12.8 | 2.7 | 10.6 | 6.4 | 2.2 | 0.14 | 0.21 | 0.82 |
| nested | 23.6 | 54.7 | 5.2 | 14.7 | 22.2 | 3.7 | 0.22 | 0.25 | 0.80 |
| nested2 | 24.0 | 61.5 | 5.3 | 13.3 | 25.3 | 3.9 | 0.22 | 0.29 | 0.80 |
| many | 94.0 | 567.1 | 33.4 | 40.8 | 216.4 | 15.4 | 0.36 | 0.38 | 0.66 |
| aliases | 56.6 | 818.2 | 22.2 | 26.4 | 294.7 | 12.4 | 0.39 | 0.47 | 0.76 |
| library | 92.7 | 236.5 | 54.9 | 33.8 | 75.7 | 16.5 | 0.59 | 0.49 | 0.60 |
| large | 109.3 | 156.5 | 63.4 | 51.6 | 56.9 | 19.1 | 0.58 | 0.37 | 0.58 |
| script | 55.2 | 75.8 | 36.6 | 22.8 | 27.5 | 12.5 | 0.66 | 0.55 | 0.83 |

- `one` is a single call, and `many` some hundred calls of small functions like `partial`, `keys` and `pick`. `nested`: type functions that
  use an alias which needs another one. `aliases`: the same 40 times per call. `large`: `partial`, `readonly` and `keys` of four
  tables with 250 properties. `library`: 2,400 rounds that build unions and functions and take them apart. `script`: plain Luau
  code in a type function, namely a sieve, `string.format` and `table.concat`.
- Without the start of the command and the type check, the loops of `library` take 0.53x to 0.68x of upstream's cycles, those of `aliases`
  0.55x to 0.57x and those of `script` 0.85x.
- The files of `perfsuite analyze new` need 0.15x to 0.42x of upstream's instructions, 0.28x in the mean, and 0.52x of its
  memory. That is the work of all areas. What the first step here did on its own is in the next table.

## What helped

Instructions, unless it says otherwise. The values next to each other are from builds next to each other, so merges in between make small gaps.

| Change | Gain |
|---|---|
| Marks with the number of the walk instead of a set for each walk; leaves aren't queued; no walk for an instance with nothing but leaves | regex -34%, zef -10%, git -7%, cdx -6%, chess -5%, typeset -4%, air -3% |
| Operators on numbers and strings, `weakoptional` of what has values and simple refinements answered before the normalizer | in the above |
| Small sets in the result of a reduction | -1% |
| One VM for all calls, functions loaded once, environments made again per module | many: 567M -> 78M |
| What a call borrows moves as a vector of one instead of an `Option` of more than 1 KB; no `const` array of strings | library: 223M -> 148M |
| A table of methods for each kind of type instead of a function as `__index` | library: 148M -> 101M |
| Types of scripts in the VM's guest memory (vm/guest.blood): no lock, no allocation for each userdata, copies share their contents until one of them changes | library: 101M -> 78M |
| The VM remembers which name of the checker a string stands for; lists of types are written into the new table directly; a type and its copy are equal at once | library: 74M -> 68M |
| Plain lists are read from their table without the stack; what needs the lock isn't part of the dispatch of library calls | library: 68M -> 60M |

The guest memory is the change of design. A native function gets nothing but the VM, and a layer can only change what it holds
through a lock (130 cycles), so the types of a script were behind one. Now they are records in the VM itself, and only new names,
aliases, `tostring`, `issubtypeof` and `print` need the checker and its lock.

## What didn't help

- **A higher goal for the collector** (1000% instead of 200%), because the VM of a type function starts with less than 100 KB and
  collects often. More dead objects at once overflow the spare parts of the heap, so tables go back to malloc: `library` took
  61.9M instructions instead of 60.2M, and with 100,000 rounds 3.6G cycles and 350 MB instead of 2.7G and 64 MB.
- **Finding the table behind `__index` in one lookup** for method calls of userdata: -50 instructions a call, but the lookups by hash
  that `tables` landed on the same day made it pointless.

Not tried: results shared between equal instances, and not trying an instance again before its operands changed. Upstream does
neither, attempts in vain are cheap now, and no file is above 0.42x.

## What is left

Every benchmark is below 0.6x of upstream's cycles. What is still close to upstream is inside of the VM:

- The loops of `script` are the interpreter. Outside of a type function the same code took 40.6M instructions in `bluau --no-codegen` and
  31.2M in `luau`, and about the same cycles. By part, in cycles: the sieve 1.1x to 1.2x, `string.format("%d:%s", i, tag)` 0.95x to 1.1x,
  `table.concat` 0.35x. This was measured before 87c5a03, which made tables with numbers as keys faster: `script` went from 45.7M to
  36.6M instructions with the merge that brought it.
- In `library` no single function of the type library has more than 6% of the instructions. The loop of the interpreter has 19% and calls
  of native functions 11%.

## Asks

- **vm, strings:** `string.format` with short results. More than a third of it is the scan for the next `%`.
- **normalize:** in zef, 5 to 6% of the time in strict mode went to normalizing the same intersections of tables again, which
  can't be cached.
- **compiler:** an entry point that compiles one function of a syntax tree. Without it, a module with type functions copies
  its whole tree.
- **analysis:** `(try v.pop()).ok()` is two calls that don't get inlined, `v.try_pop()` is one that does. The first is left in 16
  files, mostly in `frontend/`.

## Checking

`tests/fuzz/fuzz.py run analyze --sources typefuns` makes programs whose type functions build, change, share and print types. It found
five differences to upstream that were older than this work and are fixed now. The last run over 55,240 programs still had one
finding, the names `t1` and `t3` of recursive types in a type that is cut off, see "Maps keyed by address" in
[differences.md](../differences.md). Anything that prints in the order of `pairs` over types depends on addresses in upstream.
