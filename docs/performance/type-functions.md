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

## What helped

Instructions, unless it says otherwise.

| Change | Gain |
|---|---|
| Marks with the number of the walk instead of a set for each walk; leaves aren't queued; no walk for an instance with nothing but leaves | regex -34%, zef -10%, git -7%, cdx -6%, chess -5%, typeset -4%, air -3% |
| Operators on numbers and strings, `weakoptional` of what has values and simple refinements answered before the normalizer | in the above |
| Small sets in the result of a reduction | -1% |
| One VM for all calls, functions loaded once, environments made again per module | many: 567M -> 78M |
| `take`n and put back as a vector of one instead of an `Option` of more than 1 KB; no `const` array of strings | library: 223M -> 148M |
| A table of methods for each kind of type instead of a function as `__index` | library: 148M -> 101M |
| Types of scripts in the VM's guest memory: no lock, no allocation for each userdata | see below |

