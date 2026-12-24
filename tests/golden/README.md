# Luau 0.751 checker and IR fixtures

These snapshots come from the upstream doctest binaries, including the assertions
inside helpers, generated cases and subcases. Each `*.test.jsonl` corresponds
to one upstream `tests/*.test.cpp`. The separate analyzer corpus covers 806
files in four configurations. All indexes are zero-based except C++ line numbers
and the line and column strings printed by the CLI.

## Run one case

From the port root, with `. tools/env.sh` loaded, run

```sh
tools/build.sh replay
build/replay --file ConstraintSolver --case constraint_basics
build/replay --solver both
```

The [live checker](../../cli/replay/README.md) starts a new frontend for each
case. It uses `$LUAU_REF/tests/require` for the REPL fixtures. The default
solver is new. Specify `--solver old` for the old recording or `--solver both`
to count each case once across its recorded runs. The original test may switch
solvers within either recording.

`--file` and `--case` match substrings. Omit both to run everything. Use
`--file .test` to see the unsupported operations in all files. The default
directory is `tests/golden`. Exit 1 indicates a mismatch and 2 indicates a
usage, input or I/O error, including an empty selection.

To verify the reader and dispatch in isolation, build
`blood build luau.tests.replay.main -o scratch/reader` and run
`scratch/reader --mirror`. The `--lie` mode deliberately changes `check`
answers to exercise the comparison and failure reporting.

Provide the [Checker service](../replay/checker.blood) around
`luau.tests.replay.run("tests/golden", Filter {})` with filesystem and stdio
services. Implement `reset(solver)` to start a fresh test and the operations
your port supports. A `Request` carries only `index`, `op` and `args`. Grouped
methods distinguish operations by `op`. Return `Some(value)` including
`Some(Null)` for a successful mutation, or `None` to stop that execution as
unsupported. Implementations must derive their own results. In particular,
check callback requests against the transcript before supplying its replies.
The runner expands references and compares the entire JSON value in order.
One exception applies to `simplify`. A detached `blocked` node has no index,
so its process-wide index in the printed result is compared by identity
within that result. Repeated labels must still refer to the same node,
including on subsequent prints of a returned handle.
The runner reports the first differing operation and byte with surrounding text.

## Reading replay results

A case without operations in the selected recording is unsupported. Check
the row's `why` and the other solver before investigating a missing method.
For example, RequireByString has native C API assertions and alias callbacks
without recorded operations. The live runner supports `repl`, `require`,
`runCode`, `output`, `replMain`, `registerModule` and `proxyRequire`.

The baseline is the [command-line configuration](../../docs/porting.md#scope-and-flags).
Every `Luau*` flag is enabled except the flags in upstream
`Common/include/Luau/ExperimentalFlags.h`. Those experiments and debug
features start disabled. `DebugLuauForceOldSolver` selects the initial
solver. A test may change flags within a subcase.

* `unsupported` is an optional object keyed by solver. Each value explains
  which settings would take that stream outside the port's scope.
  146 new and 144 old streams are marked. A restoration
  after the last operation does not count. The live runner prints the
  reason. Reader self-tests still exercise the recorded answers.
* The fixture always enables arena freezing and incomplete-solve diagnostics.
  Its `ClassesFixture` also enables class declarations in the new solver,
  identified by `fixtureFlags: ["DebugLuauUserDefinedClasses"]`. Ad hoc
  flag changes in other fixtures, including class runtime operations, have
  no such exemption.
* Replay applies limits exposed by the checker and reports any required
  change to a compiled limit. The solver selected by an operation matters
  even if the test sets the limit before constructing the frontend.
* An IR dump must round-trip before it can be optimized. Unrecorded
  instruction state, missing blocks and unknown passes stop replay.

The fixture allocates frozen arenas with `mmap` on Linux. This affects
pointer order in diagnostic text, including recursive type names and union
arms. For an ordinary single-source strict check with a recursive diagnostic,
the recorder also runs the C++ frontend in a separate process. It requires
an exact match to the original frozen diagnostics before changing the allocator.
If the command-line heap yields a different message, all three heap runs must
agree and the locations, modules, kinds and payloads must remain identical.

`heapCheck` optionally maps each affected solver to `[operationIndex,answer]`.
The original stream keeps the frozen answer. Live replay sets the initial
`DebugLuauFreezeArena` to 0 for this stream and uses the heap answer at that
index. It compares the entire value, including every diagnostic string.
The mirror replays the original frozen stream.

See [the replay comparison](differences.md) for the results by solver
and how the upstream answers were verified. The direct Blood tests under
`analysis/` also exercise identity, callbacks, scope contents and cache
invalidation. The coverage column below always describes the recording.

## Reproduce

Start with the clean upstream checkout at `658989e5` and its built
`build/luau-analyze` (`tools/oracle.sh`). The recorder uses Bash, Git, tar,
rsync, CMake, Ninja, a C++ compiler and Python 3.10 or later. Run

```sh
. tools/env.sh
tests/golden/recorder/record.sh
```

Upstream stays read-only. [build.sh](recorder/build.sh) extracts HEAD under
`scratch/gold`, applies [luau.patch](recorder/luau.patch) and performs the
repeated call-site edits in [instrument.py](recorder/instrument.py). It reuses
the private build on subsequent runs. [run.sh](recorder/run.sh) runs the
complete UnitTest, CLI.Test and Conformance executables three times per setting
with `--fflags=true` and `--fflags=DebugLuauForceOldSolver,true`.
The patch changes the test binary's bulk switch to enable only `Luau*`
and explicitly turn off all entries in `ExperimentalFlags.h`. This does
not change the reference CLI used for the corpus.
A failing test stops regeneration. [pack.py](recorder/pack.py) checks registration
and event stability before writing data. This README comes from
[format.md](recorder/format.md). When updating Luau, review the patch, suite
list, enum layouts and coverage rules, reset [unstable.txt](recorder/unstable.txt)
and regenerate at least twice. Review any new unstable cases.

## Files and coverage

One JSON object per registered case, ordered by original line, suite and name.
`suite`, `name` and `line` identify the original test. `new` and `old` contain
separate ordered streams of `[operation, arguments, answer]`. An integer in
`old` refers to the **whole operation** at that index in `new`. `reset` marks
doctest re-entry. A solver guard may leave one stream empty. A test can change
solver mid-stream. Numeric booleans are 0 and 1. Null denotes absence or no
return value. Positions are `[line,column]` in bytes, locations are half-open
`[beginLine,beginColumn,endLine,endColumn]`. Enum values use the upstream
declaration order, starting at zero.

Coverage is a per-case estimate across both executions. The recorder listens
to the assertions doctest actually executed. The packer matches each expression
against the recorded operations and checks for missing setup, opaque graphs
and unstable results. The rules are explicit in `covered` and `convert` in the
packer. This is a heuristic, especially for helper functions and indirect
assertions. Matching all recorded values can check more than the original test.

* `full` means every observed assertion maps to a recorded behavior and no
  known missing input was detected.
* `partial` has useful operations, plus at least one unrepresented assertion
  or setup step. The runner counts a successful replay as `partial`, or as a pass if
  the only gap is a guard that limits the test to one solver. A difference
  counts as a failure.
* `manual` needs a port of the test body. No stable, testable stream remains.
  `why` lists gaps for both partial and manual cases. `uncoveredLines` lists
  original assertion lines where the recorder could map them back to this
  test file. Helper assertions and missing setup may have no such line.
  Unstable streams, such as
  REPL output containing addresses, are omitted instead of choosing a run.

## Resolver and frontend

* `flag` and `int` take `[name,value]` and include scoped restorations.
  `frontend [solver,prepareAutocomplete]` creates the fixture frontend.
  `solver [name]` changes its solver. `setup [preset]` applies upstream fixture
  initializers in order. Queue presets seen before frontend creation until
  that frontend exists. `builtins` registers builtin globals and `testTypes`
  binds game, workspace and script as any. `hidden` and `extern` run the
  corresponding type registrations in Fixture.cpp. `externFixture` uses
  ExternTypeFixture.cpp. `ac` adds math and table, `acGame` adds game and
  `frontendTests` adds game and script. `swap`, `magicRequire` and
  `refinementExtern` refer to the native helpers in their respective tests.
* `binding [target,name,graph,replacement?,documentationSymbol?]` installs a
  detached type graph in the fixture. Targets are a value in `global` or
  `autocomplete`, an exported `type`, or a value introduced by the `module`
  scope callback. A non-null replacement means the global is deprecated.
  The empty string denotes no suggested alternative.
  `deprecate [global,property,replacement]` updates an existing table member.
* `source`, `sourceType`, `environment` and `config` take `[module,value]`.
  These are deltas of the test resolver before a consumer runs. Null removes a
  key. Use Fixture.cpp's TestFileResolver rules, including script-relative and
  game paths. The empty config key is the default. The config array is
  `[mode,enabledLintMask,fatalLintMask,lintErrors,typeErrors,globals,aliases,allowDeclarationSyntax,captureComments,storeCstData,noErrorLimit]`.
  Masks are decimal strings. Aliases are sorted `[key,value,configLocation,originalCase]`
  rows. `parseConfig [source,initialConfig,compat]` returns `[config,error?]`.
* `extractConfig [format,input]` returns `[table?,errorText]` with recursively
  sorted key-value pairs. `extractLuauConfig [format,input,initialConfig,aliases?,interrupt]`
  returns `[config,error?]`. The alias options are `[configLocation?,overwrite]`.
  Formats `source`, `compile` and `bytes` mean execute source, compile source
  then load bytecode, and load the supplied bytes. An enabled interrupt throws
  "interrupted" on first invocation.
* `definition [sourceId,package,captureComments,forAutocomplete,autocompleteGlobals,globalScope]`
  returns `[success,parseErrors,moduleErrors?]`. Each parse error is
  `[location,message]`. The runner replaces the first argument with the string
  at that line index of [definitions.jsonl](definitions.jsonl).
* `check` and `lint` take `[module,solver,retainFullTypeGraphs,forAutocomplete,enabledLintMask?,randomSeed?,seconds?,scaleLimits,cancellationToken,customModuleCheck,collectTypeAllocationStats]`.
  `lint` runs the checker with lint enabled. `throw` records a throwing call
  with the same inputs and exception text. `result [module,nested,forAutocomplete]`
  requests a cached result, possibly null. A result is
  `[typeErrors,fatalWarnings,warnings,timeoutHits]`. Each warning has
  `[location,name,text]`. Each error has `[location,module,kind,fullMessage]`
  and sometimes a fifth field. `TypeMismatch` adds `[wanted,given,context,reason]`,
  `CheckedFunctionCallError` adds `[function,index,expected,passed]` and
  `NonStrictFunctionDefinitionError` adds `[function,argument,type]`.
  Unknown symbols or properties add the name or key. Syntax and generic errors
  add the raw message. Error order follows the checker.
* `dirty [module,collect]` returns affected modules when requested.
  `isDirty` and `dependenciesValid` take `[module,forAutocomplete]` and return
  a boolean. `requiredScripts [module]` and `checkQueue []` return module lists.
  `queue` and `clearModules` take `[modules]`, `parseModule` takes `[module]`
  and `clear` takes no arguments. `parse [source,allowDeclarations,captureComments]`
  returns a parse error count. `getErrors []` returns the fixture display
  text for the last check. `decorateWithTypes [module]` returns the
  annotated source text.

## Types and printing

The following queries return null for a missing type or `[handle,printedType]`.
Handles start at 1 on reset and increase on each successful query, including
calls nested in another helper. A fresh frontend invalidates prior handles.
If printing itself raised an exception the text is `["exception",message]`.

* `global [name]`, `getType [name,forAutocomplete]`, `requireType [module,name]`,
  `lookupType [name]`, `lookupImportedType [moduleAlias,name]`,
  `requireTypeAlias [name]`, `requireExportedType [module,name]`.
* `findTypeAtPosition` and `requireTypeAtPosition` take `[module,position]`.
  `findExpectedTypeAtPosition [position]` uses the main module.
* `parseType [text]`, `normalize [annotation]`, `generalize [graph]`,
  `simplify [functionName,graph]` and `traverseType [graph,path]`.

`toString [type,options]` returns the exact printed text. A type is a query
handle or a graph. For error index `i` of the latest check result, `-2*i-1`
and `-2*i-2` denote the wanted and given types (or expected and passed).
Options are `[field,value]` overrides to `ToStringOptions` defaults, including
`scope` ("module"), `namedFunctionOverrideArgNames` and `nameMap` pairs of type
and name. `namedFunction [name,graph,options]` returns text. `detailed [type,options]`
returns `[text,invalid,error,cycle,truncated,spans]` with `[start,end,typeText]`
spans. `dot [graph,duplicatePrimitives]` returns DOT source.

### Standalone type graphs

`[left,right?,nodes]` contains root indexes and an ordered list of nodes.
Allocate all nodes before connecting references to preserve sharing and
cycles. All type/pack references inside nodes are indexes into this same list.
For example `["subtype",[[0,1,["number","any"]]],1]` asks if number is a
subtype of any. String nodes use printed primitive or singleton syntax or one
of `any`, `never`, `unknown`, `blocked`, `error`, `freePack`, `errorPack`.
Composite nodes use these shapes.

```text
["union" | "intersection", refs]
["not", ref]
["bound" | "boundPack", ref]
["fn", generics, genericPacks, argumentPack, returnPack, hasSelf, argumentNames, checked]
["table", state, properties, indexer?, name?, syntheticName?, typeArguments, packArguments, boundTo?]
["meta", table, metatable, syntheticName?]
["extern", name, parent?, properties, metatable?, indexer?]
["free", lower?, upper?, polarity, "outer"?]
["generic" | "genericPack", explicitName?]
["apply", typeFunctionName, typeArguments, packArguments, userFunctionName?]
["pack", head, tail?]
["variadic", element, hidden]
["opaque", optionalPrintedDescription]
```

States are sealed, unsealed, free and generic. Properties are
`[key,readType?,writeType?,deprecatedReplacement?]` and indexers are
`[keyType,valueType,readOnly]`. A non-null replacement marks a deprecated
property. The optional `outer` tag on a free variable preserves ownership
by the parent of the scope being generalized. `dot` keeps forwarding edges
on bound types, packs and tables because they appear in the diagram.
An `apply` node with type function `user` preserves the name used by
`toString`. It carries no function body for evaluation.
Opaque nodes preserve a best-effort rendering of unsupported forms or cut off
traversal after 384 nodes. Other operations follow bound aliases. Graphs describe values
at the call boundary. Detached graphs can lose the link to a previous source
query, and scopes, cache contents and allocation identity may need a manual test.

* `primitive [type]` returns the PrimitiveType ordinal or null. `isString`,
  `isBoolean` and `subset` take a graph and return the predicate value.
  `subset` takes the superset first. `iterateUnion [graph]` returns each
  visited option in order as printed text.
* `subtype` (Subtyping) and `isSubtype` (fixture helper) take one binary
  graph and return the verdict. `tryUnify` returns errors and `unify` returns
  `[result,updatedGraph]`. `iteratePack [graph]` returns `[printedHead,tailGraph?]`.
* `overload [functionGraph,argumentsGraph,bounds]` returns lists of printed
  candidates grouped by success, non-function, potential, incompatible and
  arity mismatch. `reduce [graph,force]` returns
  `[resultGraph,errors,messages,reducedCount,blockedCount]`.
* `traversePack [graph,path]` returns optional text. `pathPrefix [path]`
  returns the rendered prefix. The component lists use TypePath.h order
  `[0,property,isRead]`, `[1,index,variant]`, `[2,typeField]`, `[3,packField]`,
  `[4,sliceStart]`, `[5,reductionGraph]` and `[6,mappingGraph]`.

## Autocomplete and fragments

`autocomplete [module,position,calls]` supplies callback rows
`[tag,externName?,contents?,replyEntries?]` and returns `[context,entries]`.
Each entry is `[name,kind,printedType?,correctness,flags,parens,externName?,documentationSymbol?,tags,insertText?]`.
Maps are sorted by encoded row in the recorder (compact JSON with non-ASCII
and control bytes escaped individually as lowercase Unicode escapes). Flags
are deprecated (1), wrong index type (2), indexed with self (4), and replace
dot with colon (8). AutocompleteTypes.h defines these ordinal lists.

| Field | Values in order |
|---|---|
| Context | Unknown, Expression, Statement, Property, Type, Keyword, String, HotComment |
| Kind | Property, Binding, Keyword, String, Type, Module, GeneratedFunction, RequirePath, HotComment |
| Correctness | None, Correct, CorrectFunctionResult |
| Parens | None, CursorAfter, CursorInside |

* `documentation [position]` returns an optional symbol. `builtinDocumentation []`
  returns sorted `[name,symbol?]` pairs.
* `fragmentAutocomplete [module,position,source,end?,forAutocomplete,retainFullTypeGraphs]`
  returns `[status,completion?]`. `checkFragment [module,document,position,end?,forAutocomplete]`
  returns `[status,errors?]`. `parseFragment [document,position,end?]` returns
  `[fragment,scopePosition]` or null.
* `fragmentAncestry [source,position]` returns `[locals,ancestryLocations,selection]`
  with `[name,location]` locals. `fragmentRegion [source,position]` returns
  locations for the fragment, optional parent block and optional nearest statement,
  followed by the optional statement class name.

## Flow, require and IR

* `cfg [source]` returns the CFG dump and `reachingDef [position]` the versioned
  name. `dfg [source]` builds the graph. `def [location,isLocal]` returns
  `[id,definitionLocation,phiOperandIds?]` with IDs assigned on first observation
  within that graph. `toposort [blockLocation]` returns statement indexes in
  sorted order from the last parse.
* `traceRequires [source,module]` returns `[expressions,requires]` with sorted
  `[location,module,optional]` and ordered `[path,location]` rows respectively.
  `resolvePath [input,baseFile]` returns an optional path and `normalizePath [input]`
  returns a path. `repl [prettyPrintSource]` initializes the path fixture,
  `require [path]` requires a module, `runCode [source]` returns the REPL result,
  `output []` reads captured text and `replMain [path]` returns the exit status.
  `registerModule [path,key,value]` installs a runtime module with one string
  property. `proxyRequire [name]` sets a global to the CLI proxy function.
  Use upstream's tests/require fixtures. `$LUAU_REF` represents the checkout root.
* `ir [original,passes,includeUseInfo]` takes a textual IrBuilder dump before
  the first pass, the cumulative named pass list and the requested display
  option. It returns the final text. The dump format can omit private IR state.
* `lower [source,cApi,clip,optimization,debug,typeInfo,irTypes,outlinedCode,registerSpills,cfgInfo,registerFlowInfo,flags,runtimeFeedback,atomicAccess,userAtom]`
  uses IrLowering's LoweringFixture vector, library and userdata callbacks and
  ConformanceIrHooks on the X64 System V target. The atomic access option
  enables the CallAtomicNoGcNum callback from IrLowering. The user atom
  callback maps Foo to 1 and everything else to -1. The answer is the complete
  IR string from getAssembly **before** any requested clipping at the first return. This compares the text
  used by assertions. Additional native code generation smoke checks run in C++.
  When a test changes `LuauCodeGenMinLinearBlockPath`, the recorder keeps
  that lowering and also records the same input under the default limit
  of 3. The codegen test selects the default-budget answers. Full replay
  requires both answers and reports the custom limit as unsupported.

## Analyzer corpus

[analyze.jsonl](analyze.jsonl) is ordered by upstream relative path. Each line
has `[path,newDefault,newStrict,oldDefault,oldStrict]`. Every configuration is
`[exitStatus,stdout,stderr]` from running `luau-analyze --solver=new|old`
with or without `--mode=strict` on the basename in its parent directory.
Use `FLAGS="--solver=new --mode=strict" tools/parity.sh analyze` for live parity.
The Blood service replays doctest files. CLI comparisons use the parity tool.

Each stream is an array of references into [messages.jsonl](messages.jsonl).
An integer appends a whole line. `[pathId,line,column,messageId]` appends
`path(line,column): ` followed by the message. Newlines belong to the referenced
text. Strings encode UTF-8, `{"hex":"..."}` preserves arbitrary bytes, and
`$LUAU_REF` expands to the absolute upstream root. The recorder round-trips
each retained stream to its original bytes using [analyze.py](recorder/analyze.py).
An empty stream is `[]`. Exactly 61 stderr streams are `null` because
upstream differed across runs. The manifest records the configuration index
(1–4) and file for intermittent differences. Exit status and stdout remain
checked for all cases.

## Coverage by upstream file

| Upstream file | Cases | Full | Partial | Manual | Gaps |
|---|---:|---:|---:|---:|---|
| [AstQuery.test.cpp](AstQuery.test.jsonl) | 26 | 10 | 16 | 0 | AST ancestry or scope |
| [Autocomplete.test.cpp](Autocomplete.test.jsonl) | 295 | 280 | 15 | 0 | callback, AST or property detail, detached type graph, solver guard |
| [BuiltinDefinitions.test.cpp](BuiltinDefinitions.test.jsonl) | 1 | 1 | 0 | 0 | — |
| [Config.test.cpp](Config.test.jsonl) | 17 | 17 | 0 | 0 | — |
| [ConstraintSolver.test.cpp](ConstraintSolver.test.jsonl) | 4 | 4 | 0 | 0 | — |
| [ControlFlowGraph.test.cpp](ControlFlowGraph.test.jsonl) | 54 | 26 | 28 | 0 | block or instruction inspection, detached type graph |
| [DataFlowGraph.test.cpp](DataFlowGraph.test.jsonl) | 30 | 0 | 30 | 0 | definition identity or phi operands |
| [Error.test.cpp](Error.test.jsonl) | 4 | 3 | 0 | 1 | constructed error |
| [FragmentAutocomplete.test.cpp](FragmentAutocomplete.test.jsonl) | 227 | 187 | 35 | 5 | detached type graph, fragment AST or scope |
| [Frontend.test.cpp](Frontend.test.jsonl) | 117 | 32 | 80 | 5 | custom environment, detached type graph, exception, module graph, callbacks or cache, solver guard |
| [Generalization.test.cpp](Generalization.test.jsonl) | 24 | 12 | 12 | 0 | scope, bounds or identity |
| [IrBuilder.test.cpp](IrBuilder.test.jsonl) | 217 | 204 | 0 | 13 | IR objects or control flow |
| [IrLowering.test.cpp](IrLowering.test.jsonl) | 206 | 206 | 0 | 0 | — |
| [LValue.test.cpp](LValue.test.jsonl) | 5 | 0 | 3 | 2 | refinement map |
| [Linter.test.cpp](Linter.test.jsonl) | 105 | 103 | 2 | 0 | custom environment, solver guard |
| [Module.test.cpp](Module.test.jsonl) | 22 | 1 | 10 | 11 | detached type graph, module internals or comments |
| [NonStrictTypeChecker.test.cpp](NonStrictTypeChecker.test.jsonl) | 53 | 46 | 7 | 0 | error fields or structural assertion, exception |
| [NonstrictMode.test.cpp](NonstrictMode.test.jsonl) | 21 | 18 | 3 | 0 | detached type graph, error fields or structural assertion |
| [Normalize.test.cpp](Normalize.test.jsonl) | 82 | 55 | 18 | 9 | detached type graph, normal form internals |
| [OverloadResolver.test.cpp](OverloadResolver.test.jsonl) | 12 | 0 | 8 | 4 | overload identity or reasons |
| [RequireByString.test.cpp](RequireByString.test.jsonl) | 108 | 86 | 6 | 16 | VM state or custom navigation, unstable output |
| [RequireTracer.test.cpp](RequireTracer.test.jsonl) | 9 | 0 | 9 | 0 | AST identity |
| [RuntimeLimits.test.cpp](RuntimeLimits.test.jsonl) | 9 | 7 | 2 | 0 | error fields or structural assertion |
| [Simplify.test.cpp](Simplify.test.jsonl) | 59 | 14 | 42 | 3 | blocked types or identity, opaque type |
| [Subtyping.test.cpp](Subtyping.test.jsonl) | 247 | 218 | 22 | 7 | reasoning paths, cache or bindings |
| [Symbol.test.cpp](Symbol.test.jsonl) | 3 | 0 | 0 | 3 | symbol identity |
| [ToDot.test.cpp](ToDot.test.jsonl) | 20 | 17 | 2 | 1 | error fields or structural assertion, pointer labels |
| [ToString.test.cpp](ToString.test.jsonl) | 69 | 59 | 10 | 0 | detached type graph, printer metadata or type identity |
| [TopoSort.test.cpp](TopoSort.test.jsonl) | 17 | 15 | 2 | 0 | error fields or structural assertion |
| [TxnLog.test.cpp](TxnLog.test.jsonl) | 3 | 0 | 0 | 3 | mutation log |
| [TypeFunction.test.cpp](TypeFunction.test.jsonl) | 107 | 22 | 85 | 0 | detached type graph, disabled upstream body, reducer state or error fields, solver guard |
| [TypeFunction.user.test.cpp](TypeFunction.user.test.jsonl) | 171 | 166 | 5 | 0 | error fields or structural assertion |
| [TypeInfer.test.cpp](TypeInfer.test.jsonl) | 164 | 146 | 18 | 0 | detached type graph, error fields or structural assertion, solver guard |
| [TypeInfer.aliases.test.cpp](TypeInfer.aliases.test.jsonl) | 83 | 62 | 21 | 0 | error fields or structural assertion, solver guard |
| [TypeInfer.annotations.test.cpp](TypeInfer.annotations.test.jsonl) | 65 | 41 | 24 | 0 | custom environment, detached type graph, error fields or structural assertion, exception |
| [TypeInfer.anyerror.test.cpp](TypeInfer.anyerror.test.jsonl) | 28 | 24 | 4 | 0 | detached type graph, error fields or structural assertion |
| [TypeInfer.builtins.test.cpp](TypeInfer.builtins.test.jsonl) | 125 | 103 | 22 | 0 | detached type graph, error fields or structural assertion, solver guard |
| [TypeInfer.cfa.test.cpp](TypeInfer.cfa.test.jsonl) | 42 | 42 | 0 | 0 | — |
| [TypeInfer.classes.test.cpp](TypeInfer.classes.test.jsonl) | 76 | 49 | 27 | 0 | detached type graph, error fields or structural assertion |
| [TypeInfer.const.test.cpp](TypeInfer.const.test.jsonl) | 10 | 9 | 1 | 0 | error fields or structural assertion |
| [TypeInfer.definitions.test.cpp](TypeInfer.definitions.test.jsonl) | 31 | 21 | 10 | 0 | detached type graph, error fields or structural assertion |
| [TypeInfer.externTypes.test.cpp](TypeInfer.externTypes.test.jsonl) | 57 | 52 | 5 | 0 | error fields or structural assertion |
| [TypeInfer.functions.test.cpp](TypeInfer.functions.test.jsonl) | 215 | 174 | 41 | 0 | detached type graph, error fields or structural assertion, solver guard |
| [TypeInfer.generics.test.cpp](TypeInfer.generics.test.jsonl) | 117 | 91 | 25 | 1 | error fields or structural assertion, solver guard |
| [TypeInfer.intersectionTypes.test.cpp](TypeInfer.intersectionTypes.test.jsonl) | 58 | 51 | 7 | 0 | error fields or structural assertion, solver guard |
| [TypeInfer.loops.test.cpp](TypeInfer.loops.test.jsonl) | 81 | 65 | 12 | 4 | disabled upstream body, error fields or structural assertion, solver guard |
| [TypeInfer.metatableOOP.test.cpp](TypeInfer.metatableOOP.test.jsonl) | 39 | 26 | 13 | 0 | detached type graph, error fields or structural assertion, solver guard |
| [TypeInfer.modules.test.cpp](TypeInfer.modules.test.jsonl) | 52 | 34 | 18 | 0 | detached type graph, error fields or structural assertion |
| [TypeInfer.negations.test.cpp](TypeInfer.negations.test.jsonl) | 6 | 4 | 2 | 0 | error fields or structural assertion, solver guard |
| [TypeInfer.operators.test.cpp](TypeInfer.operators.test.jsonl) | 79 | 65 | 13 | 1 | detached type graph, disabled upstream body, error fields or structural assertion, solver guard |
| [TypeInfer.primitives.test.cpp](TypeInfer.primitives.test.jsonl) | 9 | 7 | 2 | 0 | detached type graph, error fields or structural assertion |
| [TypeInfer.provisional.test.cpp](TypeInfer.provisional.test.jsonl) | 59 | 52 | 6 | 1 | cache or type state, detached type graph, solver guard |
| [TypeInfer.refinements.test.cpp](TypeInfer.refinements.test.jsonl) | 192 | 161 | 31 | 0 | custom magic refinement, detached type graph, error fields or structural assertion, solver guard |
| [TypeInfer.singletons.test.cpp](TypeInfer.singletons.test.jsonl) | 54 | 49 | 5 | 0 | detached type graph, error fields or structural assertion, solver guard |
| [TypeInfer.tables.test.cpp](TypeInfer.tables.test.jsonl) | 357 | 281 | 76 | 0 | detached type graph, error fields or structural assertion, solver guard |
| [TypeInfer.tryUnify.test.cpp](TypeInfer.tryUnify.test.jsonl) | 24 | 14 | 9 | 1 | transaction or identity |
| [TypeInfer.typeInstantiations.test.cpp](TypeInfer.typeInstantiations.test.jsonl) | 27 | 27 | 0 | 0 | — |
| [TypeInfer.typePacks.test.cpp](TypeInfer.typePacks.test.jsonl) | 60 | 48 | 12 | 0 | detached type graph, error fields or structural assertion |
| [TypeInfer.typestates.test.cpp](TypeInfer.typestates.test.jsonl) | 45 | 37 | 8 | 0 | error fields or structural assertion, solver guard |
| [TypeInfer.unionTypes.test.cpp](TypeInfer.unionTypes.test.jsonl) | 62 | 55 | 7 | 0 | error fields or structural assertion, solver guard |
| [TypeInfer.unknownnever.test.cpp](TypeInfer.unknownnever.test.jsonl) | 30 | 28 | 2 | 0 | solver guard |
| [TypePack.test.cpp](TypePack.test.jsonl) | 13 | 5 | 7 | 1 | pack iteration or identity |
| [TypePath.test.cpp](TypePath.test.jsonl) | 42 | 6 | 20 | 16 | detached type graph, path components or type identity |
| [TypeVar.test.cpp](TypeVar.test.jsonl) | 26 | 18 | 2 | 6 | type graph internals |
| [Unifier2.test.cpp](Unifier2.test.jsonl) | 10 | 10 | 0 | 0 | — |
| [VisitType.test.cpp](VisitType.test.jsonl) | 10 | 4 | 6 | 0 | visitor state |
| **Total** | 4692 | 3670 | 908 | 114 | |
