# Luau 0.751 coverage audit

Of **6,188 cases** in 95 upstream test files, **2,585** have a Blood test,
**2,820** more pass by replay and **783** have neither. That accounts for
5,405 cases with at least one check. Of the full replay matches, 835 also
have a Blood test.

`Luau.UnitTest` contributes 5,735, `Luau.Conformance` another 330 and
`Luau.CLI.Test` another 123. These are registrations, so repeated names and
different cases in the same suite count separately. The 806-script command
comparison is a separate check. Both solvers together replayed 4,692 cases.
Of those, 3,655 passed, 755 were partial and 282 were unsupported. No
recorded observation differed.

## Findings

A Clang inventory collected public declarations and 8,208 function bodies
from 320 implementation files and headers. The automated comparison used
names, body tokens, switch cases, diagnostic strings and stub markers to
identify candidate matches and gaps. It can confuse overloads or miss
logic split across helpers. I read the suspect paths side by side and
tested concrete inputs. The manual review was selective, so differences
on other branches may remain. [Porting scope](porting.md) and
[intentional differences](differences.md) apply.

| Upstream | Files with bodies | Bodies | Focus of manual review |
|---|---:|---:|---|
| Ast | 13 | 684 | Parser flags, visitors, comments and JSON |
| Bytecode | 14 | 438 | Inlining, constants, register allocation, jump and feedback relocation |
| Compiler | 14 | 322 | Options, encoders, member lookup and feedback eligibility |
| VM | 36 | 939 | Stack and debug interfaces, load errors, GC and host callbacks |
| CodeGen | 62 | 1,313 | Offline IR lowering, bytecode counts and CLI options |
| Config | 6 | 45 | Evaluation, aliases and error paths |
| Require | 7 | 80 | Navigation, registry cache, proxy and host operations |
| Analysis | 135 | 3,930 | Source queries, diagnostics, builtins, dependency graph and queue |
| Inliner | 5 | 42 | Call thresholds, environments, folding, emission and promotion |
| CLI | 15 | 180 | Option dispatch, conformance fixtures and analyzer jobs |
| Common | 13 | 235 | Shared opcode helpers, strings and JSON |

* **VM and Inliner.** `--jit-inliner` was ignored. After 32 calls to the same
  `f(x)`, passing `false` to a function that adds one used to report a frame
  for the callee. Upstream reports the caller. The VM now collects feedback,
  inlines through the bytecode graph, folds runtime constants and promotes
  subsequent calls. The tests inspect the promoted code, fallback path, GC
  links and jumps over 40,000 statements. The inliner lives in `luau.vm` so
  it can work with runtime values without introducing a compiler dependency.
* **Embedding.** Hosts can now call a debugger hook on a stopped thread,
  receive `LUA_NOREF` from both unref operations and get a release callback
  for lazy bytecode. Use `register_function` for a named host callback.
  `luau.require_vm` supplies the VM bindings used by the CLI and embedders,
  including proxy imports, cache eviction, cycles and loaders that yield.
  `enum_heap` visits objects and labelled edges. `memory_dump` writes JSON
  accepted by upstream's `heapgraph.py` and `heapsnapshot.py` for ordinary
  scripts. The latter has no support for experimental classes or instances.
  The checker exposes binding, inferred type and expected
  type queries by position, along with diagnostic codes and summaries.
  See the [examples](embedding.md).
* **Public interfaces.** AST visitors use node IDs and closures. Compilation
  accepts an encoder and typed constants. `resolve_members` queries each distinct
  library access up front, so callback order and frequency can differ. Config
  evaluation accepts source or bytecode through `ConfigEvaluator`. VM stack
  operations use values, IDs, slices and `Option`. Use a byte vector for
  `luaL_Buffer`, `open_lib` with `FN_OPEN_*` for individual libraries and a
  `Host` layer for callbacks. Raw allocator, pointer, varargs and longjmp
  interfaces have no direct counterpart. The two userdata overflow cases
  request `SIZE_MAX` bytes. Blood takes an already allocated vector.
  Common bytecode operations live in `luau.bytecode`. String and JSON
  utilities live in their consumers. Native execution, its counters and
  `luacodegen.h` runtime hooks are outside this review.
* **Remaining work.** The analyzer accepts `-j` but processes the queue
  serially. [Open work](open-work.md) covers parallel checking and remaining
  stack use. The solver debug logger behind `--logbase` is outside the port's
  scope.

## Case coverage

Each row drops the suffix `.test.cpp`. **Blood** counts a corresponding
test in the relevant package or a passing VM conformance script with its
host fixture. **Replay only** counts a complete live match across recorded
solver runs with no direct test. A solver guard alone is allowed by the
[replay rules](../tests/golden/README.md). Each case counts once, with Blood
first. A direct test may exercise the shipping flag or budget in place of
the test binary's override. For example, the VM runner covers 77 script
configurations, including lazy loads and different optimization levels.
With `--codegen` it covers 88, and leaves out only `native_atomic_calls.luau`,
whose hooks call C functions by their address. The separate `Types` test in
`luau.cli.replay` checks `types.luau` with both a VM and a frontend.

The reason column splits **Neither** by cause. **P** means all recorded
operations matched but some assertions or setup are missing. **U** means
no usable operations or a setting unavailable in the port. **D** means a
live mismatch. **N** means no recording or identified direct test. This
includes 96 C++ container and pointer tests, 99 syntax tests with different
flags, four AST allocator tests, 14 executable allocation tests and 16 VM
cases. Of the VM cases, ten need native code and six need allocator,
alignment, size or memory cage controls. Most partial cases
lack assertions on error fields, graph structure or identity. See the
reproduction steps below for names, source lines and the individual reasons.

| Upstream file | Cases | Blood | Replay only | Neither | Reason |
|---|---:|---:|---:|---:|---|
| AssemblyBuilderA64 | 28 | 28 | 0 | 0 |  |
| AssemblyBuilderX64 | 28 | 28 | 0 | 0 |  |
| AstJsonEncoder | 55 | 54 | 0 | 1 | N 1 |
| AstQuery | 26 | 26 | 0 | 0 |  |
| AstVisitor | 8 | 7 | 0 | 1 | N 1 |
| Autocomplete | 295 | 6 | 274 | 15 | U 15 |
| BuiltinDefinitions | 1 | 1 | 0 | 0 |  |
| BytecodeCallInliner | 49 | 49 | 0 | 0 |  |
| BytecodeCompiler | 22 | 22 | 0 | 0 |  |
| CodeAllocator | 12 | 3 | 0 | 9 | N 9 |
| Compiler | 324 | 324 | 0 | 0 |  |
| Config | 17 | 17 | 0 | 0 |  |
| Conformance | 103 | 87 | 0 | 16 | N 16 |
| ConstraintSolver | 4 | 4 | 0 | 0 |  |
| ControlFlowGraph | 54 | 27 | 0 | 27 | U 27 |
| CostModel | 16 | 16 | 0 | 0 |  |
| DataFlowGraph | 30 | 30 | 0 | 0 |  |
| DenseHash | 31 | 0 | 0 | 31 | N 31 |
| DirectFieldAccess | 6 | 6 | 0 | 0 |  |
| Error | 4 | 1 | 3 | 0 |  |
| FeedbackVector | 10 | 10 | 0 | 0 |  |
| FragmentAutocomplete | 227 | 39 | 167 | 21 | U 21 |
| Frontend | 117 | 64 | 31 | 22 | P 20, U 2 |
| Generalization | 24 | 14 | 4 | 6 | P 5, U 1 |
| InsertionOrderedMap | 7 | 0 | 0 | 7 | N 7 |
| IrAssembly | 14 | 14 | 0 | 0 |  |
| IrBuilder | 217 | 216 | 0 | 1 | U 1 |
| IrCallWrapperX64 | 27 | 27 | 0 | 0 |  |
| IrLowering | 206 | 0 | 202 | 4 | U 4 |
| IrRegAllocX64 | 2 | 2 | 0 | 0 |  |
| JsonEmitter | 17 | 17 | 0 | 0 |  |
| LValue | 5 | 2 | 0 | 3 | P 3 |
| Lexer | 28 | 28 | 0 | 0 |  |
| Linter | 105 | 105 | 0 | 0 |  |
| Module | 22 | 22 | 0 | 0 |  |
| NonStrictTypeChecker | 53 | 38 | 8 | 7 | P 5, U 2 |
| NonstrictMode | 21 | 0 | 16 | 5 | P 3, U 2 |
| Normalize | 82 | 74 | 6 | 2 | P 2 |
| NotNull | 4 | 0 | 0 | 4 | N 4 |
| OrderedDenseHashMap | 20 | 0 | 0 | 20 | N 20 |
| OverloadResolver | 12 | 12 | 0 | 0 |  |
| Parser | 390 | 299 | 0 | 91 | N 91 |
| PrettyPrinter | 223 | 213 | 0 | 10 | N 10 |
| Repl | 15 | 15 | 0 | 0 |  |
| RequireByString | 108 | 107 | 0 | 1 | U 1 |
| RequireTracer | 9 | 9 | 0 | 0 |  |
| RuntimeLimits | 9 | 1 | 6 | 2 | P 1, U 1 |
| Sccp | 13 | 13 | 0 | 0 |  |
| SharedCodeAllocator | 5 | 0 | 0 | 5 | N 5 |
| Simplify | 59 | 58 | 0 | 1 | U 1 |
| StringUtils | 5 | 5 | 0 | 0 |  |
| Subtyping | 247 | 168 | 77 | 2 | U 2 |
| Symbol | 3 | 3 | 0 | 0 |  |
| ToDot | 20 | 20 | 0 | 0 |  |
| ToString | 69 | 52 | 15 | 2 | P 2 |
| TopoSort | 17 | 17 | 0 | 0 |  |
| TxnLog | 3 | 3 | 0 | 0 |  |
| TypeFunction | 107 | 0 | 91 | 16 | P 12, U 4 |
| TypeFunction.user | 171 | 1 | 161 | 9 | P 5, U 4 |
| TypeInfer | 164 | 4 | 135 | 25 | P 17, U 8 |
| TypeInfer.aliases | 83 | 5 | 60 | 18 | P 18 |
| TypeInfer.annotations | 65 | 2 | 38 | 25 | P 21, U 4 |
| TypeInfer.anyerror | 28 | 0 | 24 | 4 | P 4 |
| TypeInfer.builtins | 125 | 16 | 97 | 12 | P 12 |
| TypeInfer.cfa | 42 | 1 | 41 | 0 |  |
| TypeInfer.classes | 76 | 17 | 39 | 20 | P 18, U 2 |
| TypeInfer.const | 10 | 0 | 9 | 1 | P 1 |
| TypeInfer.definitions | 31 | 2 | 20 | 9 | P 9 |
| TypeInfer.externTypes | 57 | 0 | 52 | 5 | P 5 |
| TypeInfer.functions | 215 | 3 | 158 | 54 | P 37, U 17 |
| TypeInfer.generics | 117 | 4 | 92 | 21 | P 18, U 3 |
| TypeInfer.intersectionTypes | 58 | 0 | 54 | 4 | P 4 |
| TypeInfer.loops | 81 | 0 | 74 | 7 | P 3, U 4 |
| TypeInfer.metatableOOP | 39 | 0 | 29 | 10 | P 10 |
| TypeInfer.modules | 52 | 3 | 32 | 17 | P 13, U 4 |
| TypeInfer.negations | 6 | 0 | 5 | 1 | P 1 |
| TypeInfer.operators | 79 | 1 | 65 | 13 | P 12, U 1 |
| TypeInfer.primitives | 9 | 1 | 6 | 2 | P 2 |
| TypeInfer.provisional | 59 | 0 | 51 | 8 | P 5, U 3 |
| TypeInfer.refinements | 192 | 0 | 156 | 36 | P 31, U 5 |
| TypeInfer.singletons | 54 | 0 | 51 | 3 | P 3 |
| TypeInfer.tables | 357 | 11 | 262 | 84 | P 63, U 21 |
| TypeInfer.tryUnify | 24 | 12 | 11 | 1 | P 1 |
| TypeInfer.typeInstantiations | 27 | 0 | 27 | 0 |  |
| TypeInfer.typePacks | 60 | 2 | 45 | 13 | P 11, U 2 |
| TypeInfer.typestates | 45 | 0 | 38 | 7 | P 7 |
| TypeInfer.unionTypes | 62 | 2 | 55 | 5 | P 5 |
| TypeInfer.unknownnever | 30 | 1 | 29 | 0 |  |
| TypePack | 13 | 10 | 1 | 2 | P 2 |
| TypePath | 42 | 42 | 0 | 0 |  |
| TypeVar | 26 | 24 | 1 | 1 | P 1 |
| Unifier2 | 10 | 10 | 0 | 0 |  |
| Variant | 8 | 0 | 0 | 8 | N 8 |
| VecDeque | 26 | 0 | 0 | 26 | N 26 |
| VisitType | 10 | 8 | 2 | 0 |  |
| **Total** | 6188 | 2585 | 2820 | 783 | N 229, P 392, U 162 |

## Reproduction

Run in the repository root with Blood and the read-only 0.751 checkout.
Use the remote runner for each step on a shared machine. The last command
prints the table and writes `scratch/uncovered.tsv` with the source location,
suite, case name and reason for each uncredited case.

```sh
. tools/env.sh
mkdir -p scratch
for t in UnitTest Conformance CLI.Test; do
    "$LUAU_REF/build/Luau.$t" --list-test-cases --reporters=xml
done >scratch/list.xml
blood test
tools/build.sh bluau-vm replay
build/bluau-vm --conformance "$LUAU_REF"/tests/conformance/*.luau >scratch/cons 2>&1
build/replay --solver both --file .test >scratch/replay.out 2>scratch/replay.err
python3 tools/audit.py
```

The [counter](../tools/audit.py) joins the source line and case name to
the recording and checks its totals against the live runner. It looks up
Blood declarations by package and test name, with explicit mappings for
grouped and renamed tests. A new equivalent test under another name can be
missed. A passing replay can cover a case that also has a direct test.
