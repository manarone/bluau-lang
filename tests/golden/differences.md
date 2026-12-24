# Live checker comparison

Both solver runs use [the same 4,692 tests](README.md#coverage-by-upstream-file).
The baseline is the merged checker at `463bbf0` with the earlier test-default
recordings. The current recordings use the command-line flag profile.
Partial cases matched every recorded answer but are missing at least one
assertion or setup step. Unsupported cases include solver guards, missing
operations and settings outside the port's scope.

| Recording | Solver | Pass | Fail | Partial | Unsupported |
|---|---|---:|---:|---:|---:|
| Test defaults | New | 3,570 | 116 | 747 | 259 |
| Test defaults | Old | 3,414 | 100 | 702 | 476 |
| Command-line flags | New | 3,634 | 0 | 751 | 307 |
| Command-line flags | Old | 3,536 | 0 | 743 | 413 |

## Classification

The first run after changing the upstream flags had 20 mismatches with
the new solver and 18 with the old one. The following groups account for
all of them. No remaining mismatch was attributable to the checker.

| Cause | Cases | Resolution |
|---|---|---|
| Missing fixture inputs, both solvers | Autocomplete/`type_function_private_scope`, Frontend/`module_scope_check`, Linter/`DeprecatedGlobal`, `DeprecatedGlobalNoReplacement`, `ImportUnused`, `UnknownType`, `DeprecatedApiTyped`, ToDot/`class`, TypeInfer.externTypes/`read_write_class_properties`, TypeInfer.typePacks/`variadic_packs`, TypeInfer.unionTypes/`indexing_into_a_cyclic_union_doesnt_crash` | Record global values, exported types, module and autocomplete bindings, and deprecated members. |
| Missing graph edges and scope, both solvers | Generalization/`union_type_traversal_doesnt_crash`, `intersection_type_traversal_doesnt_crash`, ToDot/`bound`, `function`, `bound_pack`, `bound_table` | Preserve parent-owned variables and the original forwarding edges in DOT diagrams. |
| Replay limit selection, old run only | TypeInfer.functions/`dont_assert_when_the_tarjan_limit_is_exceeded_during_generalization` | The test selects the new solver after requesting `LuauTarjanChildLimit=1`. The compiled new-solver limit is 10,000. Report this case as unsupported on either run. |
| Allocator-dependent diagnostic text, new run only | The three cases below | Record separate frozen-arena and heap answers from upstream. |

## Independent C++ verification

A separate driver linked against the unmodified upstream libraries called
`setLuauFlagsDefault()`, created a strict frontend, loaded the same builtin
globals as the fixture and checked each source as `MainModule`. Toggling
`DebugLuauFreezeArena` alone reproduced both sets of answers. All 85 diagnostic
locations, modules and kinds agreed. All 85 full messages in bluau matched
the C++ heap run. The 26 changes below are confined to the text of recursive
types. The first differing fragments illustrate the order in each case.

| Case | Changed messages | C++ frozen fixture | C++ heap and bluau |
|---|---:|---|---|
| RuntimeLimits/`typescript_port_of_Result_type` | 23 of 34 | `Type 't15 where t1 = { read errValue: any, read isErr: …` | `Type 't1 where t1 = setmetatable<{  }, t2?> …` |
| RuntimeLimits/`fuzzer_oom_unions` | 2 of 7 | The first arm after `string` starts with `(any & any & …` | It starts with `((({ read _: (*error-type* …` |
| TypeInfer/`fuzzer_missing_follow_in_function_call` | 1 of 44 | The first arm starts with `((*error-type* …` | The first arm is `*error-type*` and the next starts with `((*error-type* …` |

The [recorder](recorder/pack.py) repeats this comparison using the
`Luau.GoldenHeap` driver in [the patch](recorder/luau.patch) for eligible
recursive diagnostics. The original messages remain in the test stream.
Live replay selects the recorded allocator profile before running the
checker. Any mismatch in that answer still fails.

To reproduce the live comparison from the repository root, run

```sh
. tools/env.sh
tools/build.sh replay
build/replay --solver new
build/replay --solver old
build/replay --solver new --file RuntimeLimits --case typescript_port_of_Result_type
```
