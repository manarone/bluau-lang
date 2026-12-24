# Embedding bluau in Blood

Run the two workspace examples from the repository root.

```sh
. tools/env.sh
blood run luau.examples.embed.main
blood run luau.examples.check.main
blood test examples/embed/main_tests.blood examples/check/main_tests.blood
```

The [VM example](../examples/embed/main.blood) prints `42.0 true`. The
[checker example](../examples/check/main.blood) prints a deliberate type
error on line 2. Each package's `package.blood` lists its dependencies.
Adjust the relative paths if you move one into your own workspace.

## Calling Blood from Luau

The VM dispatches host functions by integer ID. Start at
`luau.vm.HOST_FUNCTION` to avoid the standard library's IDs. A layer supplies
the implementation and can hold state shared by the callbacks. This one
holds a monotonic deadline in nanoseconds. Its two numeric callbacks work
on their own. The module example below adds a branch to `call`.

```blood
priv const DOUBLE: u32 = luau.vm.HOST_FUNCTION
priv const POSITIVE: u32 = DOUBLE + 1

priv layer ScriptHost(deadline: u64): luau.vm.Host {
    fn call(mut vm: luau.vm.Vm, id: u32) -> i32 fails { luau.vm.LuaError } {
        provide { ScriptHost(deadline) } {
            let n = vm.check_number(1)?
            match id {
                x if x == DOUBLE => vm.push_number(n * 2.0)?
                x if x == POSITIVE => vm.push_boolean(n > 0.0)?
                _ => fail vm.run_error("unknown host function")
            }
            1
        }
    }

    fn interrupt(mut vm: luau.vm.Vm, gc: i32) fails { luau.vm.LuaError } {
        if gc < 0 && std.perf.now_ns() >= deadline { fail vm.run_error("script timed out") }
    }
}
```

Argument 1 is the first argument from Luau. Push each return value in order
and return the count. The inner `provide` gives `check_number` access to the
same host for any VM work it triggers. A bad argument raises a Luau error.

## Loading and calling a chunk

`luau.compiler.compile` accepts source bytes, including a Blood string.
It encodes syntax errors in its result. The VM accepts bytecode, so a host
that already has trusted bytecode can omit the compiler. Load bytecode only
from a trusted compiler.

Inside the example's `run` function, `code` comes from
`luau.compiler.compile(source)`. The host provides the same deadline to all
callbacks during the call.

```blood
let deadline = std.perf.now_ns().saturating_add(budget_ns)
provide { ScriptHost(deadline) } {
    let vm = luau.vm.Vm.new()
    defer luau.vm.Vm.close(move vm)
    vm.open_libs()?
    vm.register_function("double", DOUBLE)?
    vm.register_function("positive", POSITIVE)?
    luau.require_vm.open_require(mut vm)?
    vm.sandbox()?
    vm.sandbox_thread()?
    if !vm.load("=example", code, 0)? { return .Err(message(mut vm)) }
    vm.hooks.interrupt = true
    if vm.pcall(0, 2, 0)? != luau.vm.LUA_OK { return .Err(message(mut vm)) }
    let .Some(n) = vm.to_number(-2) else { return .Err("expected a number") }
    if !vm.is_boolean(-1) { return .Err("expected a boolean") }
    .Ok((n, vm.to_boolean(-1)))
}
```

Register globals before freezing the shared environment. The thread then
gets a writable environment that reads through to those globals. Optional
runtime bytecode inlining is enabled with `vm.enable_jit_inliner()` before
execution. It requires safe environments.

Successful loading pushes a closure. `pcall(0, 2, 0)` consumes it, passes zero arguments, requests two
results and uses no error handler. Index `-1` denotes the stack top and
`-2` the value immediately below it. Pop the results if reusing the VM.
Keep collectable values rooted on a Luau stack or in the registry while
calling allocating operations. A Blood handle alone does not keep them alive.

A failed load or protected call leaves the error on top. The example copies
its bytes before closing the state and handles non-string error objects.

```blood
priv fn message(mut vm: luau.vm.Vm) -> str needs { luau.vm.Host } {
    let .Some(s) = vm.to_string(-1) else { return "script raised a non-string error" }
    std.text.from_utf8_lossy(vm.str_bytes(s))
}
```

The deadline starts after compilation. The VM checks it at interrupt points
such as calls and loop back edges. A nonnegative `gc` denotes collector
activity, where the hook must avoid raising. This is a cooperative limit.
Long-running host callbacks need their own checks. The example's outer
`catch` handles failures of VM setup and stack operations.

For an application that loads bytecode lazily, use
`vm.load_lazy("=example", move code, 0, .Some(token))?`. The token is a
`u64` that identifies the host resource. Implement `Host.release_bytecode`
to receive it once the bytes are no longer needed. This includes a failed
load, decoding the last pending function, garbage collection or
`Vm.close`. Keep the layer in scope until the VM has closed.

## Loading a module from memory

```luau
local n = double(require("./input"))
return n, positive(n)
```

The example uses `luau.require` for path resolution and `luau.require_vm`
for stack operations, caching and continuations. It installs the global
with `luau.require_vm.open_require(mut vm)?` before sandboxing. To put the
function somewhere else, use `push_require` and store the value it leaves on
the stack. `push_proxy_require` takes the same approach but creates a function
that takes a second argument, the chunk name to resolve from.

Reserve seven consecutive host IDs starting at `luau.require_vm.FN_REQUIRE`.
Dispatch those IDs inside `Host.call`, before checking arguments for the
numeric functions. The [example's navigator](../examples/embed/main.blood)
starts at the script, steps up to its directory and recognizes one child
named `input`. Return `.NotFound` at the root to stop alias searches.
`NoConfig` is suitable for a navigator that never returns a Luau config file.

```blood
if id >= luau.require_vm.FN_REQUIRE {
    provide { Modules(std.cell.Cell.new(Location.Script)), luau.require_vm.NoConfig } {
        return luau.require_vm.call(mut vm, id) { mut state, _, _ =>
            state.push_integer(21)?
            1
        }?
    }
}
```

The loader runs on a cache miss. It gets the original path and a resolved
module with a chunk name, load name and cache key. The example pushes 21
and returns one result. For a cycle between table exports, call
`create_placeholder(mut state)?` before running the module. Importers in the
cycle receive a locked table that the library fills when the loader returns.

A loader may instead return `-1` with its stack unchanged. In a coroutine,
resume with the result and forward `CONT_REQUIRE` from `Host.resume_call`
to `luau.require_vm.require_cont(mut vm)?`. The path, key, chunk name and
load name stay on the suspended frame. The [host tests](../require_vm/require_tests.blood)
show how to resume and how to evict one entry with `clear_cache_entry` or
all entries with `clear_cache`. Aliases installed by `register_module` take
an `@` path and a result on the stack. They survive both kinds of eviction.

## Inspecting the heap

Collect first to leave unreachable objects out of the snapshot. The writer
appends JSON to a byte buffer. Its callback can name each memory category.
Return an empty string to omit the name.

```blood
vm.gc(luau.vm.LUA_GCCOLLECT, 0)
let out = std.bytes.Bytes.new()
vm.memory_dump(mut out) { cat => if cat == 0 { "main" } else { "" } }
std.sys.Stdio.write_out(out.view_of())?
```

Send only the JSON to standard output and redirect it to `heap.json`.
Upstream's tools can then produce an SVG graph or a Chrome heap snapshot.

```sh
python3 "$LUAU_REF/tools/heapgraph.py" heap.json >heap.svg
python3 "$LUAU_REF/tools/heapsnapshot.py" heap.json heap.heapsnapshot
```

For programmatic access use `vm.enum_heap`. Its first callback receives a
`GcRef`, the category, the byte size and an optional name. The second gets
the source and destination references and an edge label. Save edges until
the walk ends because the destination may appear later. Start a reachability
walk at the main thread and the registry. A reference's `address()` agrees
with `vm.to_pointer` while the object lives. The collector can reuse a slot.

The visitor reports shared lazy bytecode metadata once and links original
and optimized prototypes. JSON includes the lazy metadata in the memory
totals. For heaps with experimental classes, use the visitor to follow
class and instance fields. The 0.751 Chrome converter rejects these types.

## Checking one source string

The checker obtains modules through a resolver. For one string, supply a
single module and let the default configuration and frontend callbacks
handle the rest. The source starts with `--!strict` to request strict mode.

```blood
priv layer Source(text: str): luau.analysis.FileResolver {
    fn read_source(name: str) -> Option<luau.analysis.SourceCode> {
        if name != "example" { return .None }
        .Some(luau.analysis.SourceCode { source: std.bytes.of_str(text), kind: .Module })
    }
}

priv fn diagnostics(text: str) -> Vec<str> fails { luau.analysis.InternalCompilerError } {
    let f = luau.analysis.Frontend.new(.New, luau.analysis.FrontendOptions {})
    luau.analysis.register_builtin_globals(mut f.types, f.globals)?
    f.types.freeze(f.globals.arena)
    let result = provide { Source(text), luau.analysis.ConfigResolver.Default, luau.analysis.FrontendCallbacks.Default } {
        f.check("example", .None)?
    }
    let messages: Vec<str> = []
    for err in result.errors {
        let pos = err.location.begin
        let message = if err.data is .SyntaxError(bytes) { std.text.from_utf8_lossy(bytes) }
            else { std.text.from_utf8_lossy(f.types.error_to_string(err)?) }
        messages.push("example(${pos.line + 1},${pos.column + 1}): $message")
    }
    messages
}
```

Registering the builtins supplies types for globals such as `math.abs`.
Diagnostic positions count from zero. The example adds one for display and
formats errors while the frontend still owns their types. A successful check
may report several source errors. An `InternalCompilerError` indicates a
failure of the checker itself. To report errors programmatically,
`err.code()` returns the numeric Luau diagnostic code and `err.summary()`
returns the location, module name ID and code. Resolve the ID through
`f.types.names.text` before dropping the frontend.

For editor queries, set `retain_full_type_graphs: true` on `FrontendOptions`.
After `check`, use `f.get_module("example", false)` and
`f.get_source_module("example")` to get the checked and parsed modules.
Pass the pair and a zero-based position to `find_type_at_position` or
`find_expected_type_at_position`. For `find_binding_at_position`, pass
`f.types` first. Each query returns `None` when there is no matching entry.

To complete while the user types, call `try_fragment_autocomplete` with the new
text: it checks only the statement around the cursor against the last checked
module. Read the suggestions, then return the result with
`f.release_fragment(move result)` before the next request. Otherwise its types
stay in memory as long as the frontend.
