# Porting Luau to Blood

Status: normative. Decisions here are settled; change this file in the same commit as code that departs from it.

This repository ports [Luau](https://github.com/luau-lang/luau) 0.751 (commit `658989e5`) from C++ to
[Blood](https://github.com/anomalyco/blood) 0.0.20. The upstream checkout is the specification: read the C++
file you are porting, all of it, before you write its Blood version.

## What "done" means

Behavior is identical to upstream, byte for byte, wherever upstream has observable output: `luau-ast` JSON,
`luau-compile` text and binary, script stdout and exit status, error messages, and `luau-analyze` reports.
`tools/parity.sh` measures this against the real upstream binaries. A stage is done when its parity run over the
whole upstream corpus has no mismatches, its upstream unit tests are ported and pass, and
`blood check && blood lint` are clean.

Never weaken a comparison, skip a file, special-case a test input or copy an upstream answer into the code to
get there. A gap you can't close is reported with its file and cause. Deliberate differences are listed in
[differences.md](differences.md).

Where upstream crashes, reads uninitialized memory or depends on addresses, there is nothing to match: do the sensible
thing and leave a comment that says what upstream does.

## Scope and flags

- Port the behavior with every `Luau*` fast flag **on**, except the ones in `ExperimentalFlags.h`, which are off
  along with every `Debug*` flag. This is what the upstream commands do by default. Port only the live branch
  of each `if (FFlag::...)`, and don't add a flag system. `FInt` limits become constants with the default value.
- `LUA_VECTOR_SIZE` is 3 with float components. Skip Windows, web and profiler-only code (`Luau::TimeTrace`).
  The constraint solver JSON logger (`DcrLogger`) is a debugging aid and is outside the port.
- Skip upstream's own containers and allocators (`DenseHash`, `SmallVector`, `Variant`, `Allocator`,
  `lmem.cpp`): use `Vec`, `Map`, enums and the pools below. Where upstream's hash iteration order reaches its
  output, reproduce that order and say so in a comment.

## Names

This port is called bluau. Its commands are upstream's with a `b` in front (`bluau`, `bluau-ast`, `bluau-compile`,
`bluau-analyze`), and environment variables of its own start with `BLUAU_`. A command name without the `b` in these documents
is upstream's. Blood packages and namespaces stay `luau.*`, after the language they implement.

## Packages

| Package | Folder | Upstream | Depends on |
|---|---|---|---|
| `luau.libm` | `libm/` | the C library's math | |
| `luau.ast` | `ast/` | `Ast/`, `AstJsonEncoder` | |
| `luau.bytecode` | `bytecode/` | `Bytecode/`, `Common/Bytecode*.h` | |
| `luau.compiler` | `compiler/` | `Compiler/` | libm, ast, bytecode |
| `luau.vm` | `vm/` | `VM/` | libm, bytecode |
| `luau.config` | `config/` | `Config/` | ast |
| `luau.require` | `require/` | `Require/` | config |
| `luau.codegen` | `codegen/` | `CodeGen/` | libm, bytecode, vm |
| `luau.native` | `native/` | runtime side of `CodeGen/` | codegen, vm |
| `luau.require_vm` | `require_vm/` | `Require/` stack and registry bindings | require, config, vm |
| `luau.analysis` | `analysis/` | `Analysis/` | ast, config, then compiler and vm for type functions |
| `luau.cli.*` | `cli/*` | `CLI/` | whatever it runs |

A package is one namespace. Split it into files along upstream's file boundaries (`Parser.cpp` becomes
`ast/parser.blood`), and split a file over about 1,500 lines into a folder of the same name
(`ast/parser/expr.blood`). Tests go in `*_tests.blood` next to the file they test.

The VM knows nothing about the compiler: it runs serialized bytecode. That lets every stage be tested with
upstream's output in place of the stage before it.

## Memory: ids and pools, never pointers

Blood values have one owner and there is no implicit sharing, so every upstream pointer into a graph becomes a
small typed id into a `Vec` that owns the nodes:

```blood
@derive(Copy, Eq, Hash) pub struct ExprId { pub raw: u32 }
```

- Code is fully safe: no `std.Unsafe`, no `ffi`, no C sources. The one exception is `luau.native`, see below.
- `Option<ExprId>` stands for a nullable pointer. In hot or bulk structures a `NONE` constant (`std.u32.MAX`)
  is fine.
- A `DenseHashMap<Node*, T>` becomes a `Vec<T>` indexed by the id when most nodes have an entry, and a
  `Map<ExprId, T>` otherwise.
- Pass the owning structure as the first parameter: `fn parse_block(mut p: Parser) -> StatId`.
- To write to one part while reading another, use sibling fields rather than cloning. The checker tracks loans
  per field, also across calls.

## Syntax tree (`luau.ast`)

`Ast` owns one `Vec` per family: expressions, statements, types, type packs, locals, attributes and so on, and
an interned name table. `ExprNode { loc: Location, kind: Expr }`, where `Expr` is an enum with one variant per
`AstExpr*` class. Children are ids; lists are `Vec<ExprId>` (or a range into one shared `Vec` if profiling
says so). `Name { raw: u32 }` replaces `AstName`, and two names are equal exactly when their ids are. Source
text is `[u8]`: Luau source need not be UTF-8.

## Virtual machine (`luau.vm`)

A prototype of this design ran `fib(35)` as fast as upstream's interpreter and array loops within 1.5x, with all
of Blood's checks on.

```blood
@derive(Copy) @repr(C) pub struct Value { pub bits: u64, pub extra: u32, pub tag: u32 }  // 16 bytes

pub struct Vm { pub cur: Thread, pub cur_id: ThreadId, pub heap: Heap, /* global state */ }
```

- **Values.** `tag` is upstream's `lua_Type`. A number keeps `f64.to_bits()` in `bits`; a vector keeps x and y in
  `bits` and z in `extra`; a light userdata keeps its tag in `extra`; a collectable value keeps its handle in `bits`.
- **Heap.** One pool per object type (strings, tables, closures, protos, upvalues, threads, userdata, buffers,
  classes, objects) with typed handles, a free list, and mark bits. Port upstream's incremental collector on
  top: the same phases, barriers, weak tables and step accounting. A handle is reused only after its object is
  swept. Charge the byte sizes upstream would allocate, so `gcinfo` and `collectgarbage` behave alike.
- **Threads.** The running thread lives in `vm.cur`, so a register is `vm.cur.stack[base + a]`. Resume and yield
  move threads in and out of the pool with `std.mem.replace`. An open upvalue is a thread handle and a stack
  index. The stack may grow: hold indexes across calls, never views.
- **Interpreter loop.** Keep `code: [u32]` and `k: [Value]` of the running function in locals, which the
  prototype showed is worth 1.5x to 2x. Load them again after anything that takes `mut vm`, where upstream uses
  `VM_PROTECT`. Dispatch is one `match insn & 0xff` over the `LOP_*` constants, with rare work in `@cold`
  functions. Use `@overflow(wrap)` on the loop.
- **Errors.** `lua_error` is `fail LuaError { status }` with the error value left on the stack as upstream does.
  Everything that can raise says `fails { LuaError }`. `pcall` catches it and restores the call depth and stack.
- **Native functions.** Closures can't be stored, so a native function is a `u32` id, and one `match` calls it.
  Continuations have ids too. The embedder supplies its own functions, and hooks such as `interrupt`, through a
  service that is resolved at compile time:

  ```blood
  pub service Host default NoHost {
      fn call(mut vm: Vm, id: u32) -> u32 fails { LuaError }
  }
  ```

- **C API.** `lapi.cpp` and `laux.cpp` become methods on `Vm` in snake case without the prefix:
  `lua_pushnumber(L, n)` is `vm.push_number(n)`, and `luaL_checkinteger` is `vm.check_integer(i)`.
- **Tables.** Port `ltable.cpp` exactly, including string hashes, the node layout and collision handling:
  the order of `pairs` is visible to scripts.
- **Libraries.** `vm/kernel/` has all the work that needs no VM, on byte slices and numbers; `vm/*lib.blood` check
  arguments and move values. A kernel can't call back: where upstream's pattern matcher calls the `interrupt` hook, the
  kernel's stops with `.Paused`, and the binding calls the hook and resumes it.
- Strings are bytes, interned, and equal exactly when their handles are.

## Type checker (`luau.analysis`)

- **Types.** One `TypeStore` owns every type and type pack of a frontend: `TypeId { raw }` and `TypePackId { raw }`
  index its pools, and `TypeNode { ty: Type, arena: ArenaId, persistent: bool }` holds the enum upstream calls
  `TypeVariant`. (`luau.ast.TypeId` is a type *annotation* in source; write it in full.) An `ArenaId` stands for
  upstream's `TypeArena*`: it answers "does this module own that type?" and lets a module's types be dropped or
  frozen together. Binding a type to another writes `.Bound(id)` over its node, and `store.follow(id)` chases it.
- **Other pointers** become ids the same way: `ScopeId`, `ConstraintId`, `DefId`, `RefinementId`, `ModuleId`. A scope or
  constraint is never cloned to get past the ownership checker.
- **Passing state.** A pass is a struct of its own state, and takes the store and the tree as separate parameters:
  `fn check_expr(mut c: TypeChecker2, mut types: TypeStore, tree: luau.ast.Ast, id: luau.ast.ExprId)`. Put what
  upstream keeps in `NotNull<...>` members there too, instead of hiding it behind a global.
- **Builtins.** Upstream type checks the definitions of the builtin globals each time it starts. We store the result in the source:
  `Frontend.with_builtins` reads it from `builtin_image_data.blood`. After a change to the definitions, to how they are
  registered, or to a struct that the store keeps, run `tools/builtin_image.sh`. A test says when that is needed. On a merge
  conflict in the image, take either side and run it. Nothing else may write to that file.
- **Order.** Upstream iterates sets of pointers, so its order isn't meaningful where the output doesn't sort. Iterate in
  insertion order. Where upstream sorts or uses an ordered container, do the same.
- **Threads.** Modules are checked in several stores at once, and a store has other modules in it from run to run, so the same
  type gets another id. The output must not depend on that, byte for byte. `tools/threads.sh` checks it; parity can't, as
  upstream itself varies there. For everything in the type checker this means:
  - Never sort or choose by a raw `TypeId` or `TypePackId`. Ask `TypeStore.cmp_age` or `cmp_pack_age`, which go by module.
  - Never hash a raw id in a table whose order shows. As a key it is fine if nobody iterates the table, or if it keeps
    insertion order, as `Map` and `Set` do.
  - Never change a type that isn't from the module being checked. A worker's next module would see it.
  - What is remembered about ids lives no longer than the check of one module. After it the store is cut back
    (`TypeStore.rewind`), and the same ids stand for other types. New state in `TypeStore` has to be cut back there too.
  - A new field with an id or a name, in a type, an error or `Module`, also goes into analysis/frontend/relocate.blood, which
    translates everything that moves between stores. The compiler only notices a new variant of an error.
- **Changing a type in place.** Whoever changes a type that exists already, during a check, adds one to `TypeStore.changes`. Answers
  that were remembered (which types are related, whether one is inhabited) only hold as long as that number stays the same, and
  the compiler doesn't notice when it is forgotten. The methods of `TypeStore` that change types do it.
- **Recursion and limits.** Keep every recursion and iteration limit (`LuauTarjanChildLimit` and friends) at its default,
  with upstream's error.
- **Many modules.** One thread checks them one by one in the frontend's store. With more, each worker has a copy of that store,
  and types travel between stores as a `ModuleImage` (analysis/frontend/image.blood), where every id is translated. One thread
  is the reference for what comes out, and "Threads" above says what the type checker has to do for it to stay the same.
- **Checking again.** What a check leaves in the store is a region, and the results move down into one that isn't needed any more
  (analysis/frontend/regions.blood). So a new field that holds an id has to be translated: in types and errors in
  analysis/frontend/relocate.blood, in `Scope`, `Module` and `ModuleTypes` in regions.blood. An id of a type, scope or arena is
  only good until its module is checked again.
- **Solvers.** The new solver is the default and comes first. The old one (`TypeInfer.cpp`, `Unifier.cpp`) follows, and
  shares the store, errors and printing.

Everything here can be checked against upstream: `luau-analyze` on the corpus, and `tests/golden/`, which records what
every upstream unit test asked the type checker and what it answered.

## Native code (`luau.codegen`)

Intermediate code already uses indexes upstream (`IrOp`, `IrInst`), so the port keeps its shape. Assembly text and
encoded bytes must equal upstream's, including the field offsets of upstream's C++ VM structures on x64 Linux: keep those
as named constants in one file.

### Running it (`luau.native`)

Generated code can't be run from safe Blood, so this is the one exception to the rule above. It lives in a package of its
own, `native/`, the only one that may use `ffi`. Everything else stays as safe as before, and a program that doesn't depend on
`luau.native` contains none of it.

- **On by default in `bluau`, unlike upstream.** Without a flag it does what `--codegen-lazy` does: it interprets and compiles the
  functions that run a lot. `--no-codegen` only interprets, and so does every machine that `luau.native` doesn't support, without a
  message. `--counters` alone interprets too, because it writes down what machine code counted. What a script prints must not depend on
  whether or when a function was compiled.
- **Off in the library.** An embedder that wants machine code asks for it. The VM reaches it through four
  operations of `luau.vm.Host`, whose defaults do nothing. They are resolved at compile time, so with the default
  `has_machine_code() -> bool { false }` nothing about machine code is left in the interpreter. (A service of its own would have
  had to be named by every function that can call a script.)
- **Two layouts.** `VmLayout` is a parameter of the lowering: upstream's for output that is compared as text, this VM's for
  execution. The offsets are in `codegen/bluau_layout.blood`, the structs are `@repr(C)`, and `luau.native.create` reads every one of
  these fields with machine code and refuses to go on if a value differs from what Blood reads. `bluau-compile --target=bluau` prints
  the code that this VM executes.
- **Requests.** Machine code never calls a function of the VM. It notes where it goes on, *returns* with the number of a request,
  and `Vm.run_machine_code` serves the request and enters the code again (`vm/machine_code.blood`). So no frame of machine code is ever
  below a function of the VM: errors, yields, hooks and `pcall` work as in the interpreter without any status to check, and
  what serves a request is ordinary checked Blood, which treats the operands as untrusted. A round trip costs about 6 ns. Lookups, calls,
  returns and common builtins that happen all the time are done in machine code that all functions of a block share.
- **Handles.** An object's address is its pool's base plus handle times slot size. A pool can only move during a request, so machine
  code computes such an address in the instruction that uses it and keeps only handles. The parts of a table and the upvalues of a
  closure are in memory of their own and move exactly when upstream's do. Entering the code again finds out the addresses of the
  running frame anew if the stack, the call frames or the closures have moved. `Heap.shuffle` moves everything at the requests, to
  test this.
- **Registers.** r15 has the VM, r14 the first register of the function, r13 the pool of tables, r12 the constants and rbp a frame for
  spilled values. A request loses all others.
- **Fallback.** Whatever isn't lowered for this layout leaves to the interpreter at a bytecode position, or keeps its whole function
  interpreted. As upstream, a call that left goes on interpreted until it returns, and machine code is only entered at calls and
  where one returns, never in the middle of a loop.
- **Compiling while a script runs.** The interpreter counts calls and loop iterations if the host has machine code, and machine code
  counts which types its guards meet. The collector shows each function it marks to the host, and at the end of a cycle the host
  can compile them, or compile them again (`native/promotion.blood`), with upstream's thresholds.
- **Memory** is never writable and executable at once. A block is released when all functions that were compiled together are gone.
- **Unsafe code.** All of it is the service `luau.native.Machine`: `mmap`, `mprotect`, `munmap`, `memcpy` and the call into machine code.
  Only a `main` or a test can hand out the right to use it. Everyone else needs `luau.native.Engine`. It relies on `Vm.machine`,
  `Proto.exectarget` and `Proto.execdata` having what `luau.native` put there; nobody else may write to them.
- **Trust.** What can go wrong is a wrong offset or address in generated code, which nothing else catches. Hence the check in `create`,
  the moving memory, and the comparison of random programs with upstream (`tests/fuzz/fuzz.py run native`, `shuffle` and `native-stress`).
- **A64** has only upstream's layout: its code can be printed but not executed, and `--codegen` says so and interprets.

## Working on the port

1. `. tools/env.sh` in every shell. It sets the path and a job limit.
2. Read Blood's skill first: `~/.blood/default/share/skill/SKILL.md`, then its `references/`. Blood is newer than
   your training data: look things up with `blood guide TOPIC`, `blood map --sig 'std.text.*'` and `blood show`
   instead of guessing. The compiler's own source, `std` and many programs are in `~/.cache/luau-blood-ref/blood`.
3. Upstream is in `$LUAU_REF`, with built commands and tests in `$LUAU_REF/build`. Treat it as read-only.
4. Loop: edit, `blood test FILE`, and once a piece works, `tools/build.sh NAME` and `tools/parity.sh MODE FILE...`.
5. Port the upstream unit tests of your files (`$LUAU_REF/tests/*.test.cpp`), keeping their names.
6. Finish with `blood check`, `blood lint` and the full parity run.

Keep names close enough to upstream's to find one from the other: `parseTableType` is `parse_table_type`. Keep
upstream comments that explain *why*. Every ported file starts with the license line that the existing files have.

The machine is shared and short on memory. Don't run more than one build or test at a time, and don't raise
`BLOOD_JOBS`. If your task names a remote runner, use it for every build, test and comparison. A crash or refusal that looks like a Blood compiler bug goes in `docs/blood-issues.md` with a
minimal example and the workaround; don't report it upstream yourself.
