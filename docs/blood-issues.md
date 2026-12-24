# Blood issues found while porting

Minimal examples of compiler refusals, crashes and gaps, with the workaround this port uses.

## Inline closure on an indexed mutable field (0.0.19)

With `struct Block { ops: Vec<u32> }`, the call
`blocks[i].ops.retain { op => op != 0 }` in a function taking `mut blocks: Vec<Block>`
is refused with `block_expand: a mut argument that is not a place cannot be expanded yet`.
Pass `mut blocks[i].ops` to a free function that calls `retain` on its parameter.

## Floating-point constant folding and glibc (0.0.19)

Blood's f64 math functions can differ by a last bit from glibc on Linux x64.
For example, compare the bits of `x.sin()` to C `sin(x)` with
`x = i.to_f64() / 2051.0` for i from 1 through 2048. With that sample,
sin, cos, tan, asin, acos, atan, exp, sinh, cosh, tanh, ln, log2 and log10
all differed at least once. With y = i / 151.0, so did x.pow(y) and
x.atan2(y). The differences are visible in serialized Luau constants. Use
the shared `luau.libm` routines for the compiler and VM.

## A second `main` in a package (0.0.19)

`blood build NS.main` for a `main` with `needs { .. }` that isn't the package's `entry` is refused with
`[solve] unsupported generics`, whatever its body is. Only the declared entry gets its services wired. Make the second
program a mode of the first, or a package of its own.

## A layer can't call code that needs its own service (0.0.19)

An operation of `layer L: S` doesn't hold `S`, so it can't call a function with `needs { S }` (`service_wiring`), and
`layer L: S needs { S }` means a wrapped outer layer. For a stateless layer, provide it again inside the operation:
`fn op(..) { provide { L } { f(..) } }`.

## Re-entering an AST visitor through its callback (0.0.19)

A recursive walk like this passes `blood check`, but preparing a test
that reaches it fails with `[solve] unsupported link: bad_callback`.

```blood
priv fn walk(a: luau.ast.Ast, root: luau.ast.StatId) {
    a.visit(.Stat(root)) { node =>
        let descend = true
        if node is .Expr(x) && a.expr(x).kind is .Function(id) {
            walk(a, a.function(id).body)
            descend = false
        }
        descend
    }
}
```

Use `Ast.children` with an explicit work list or direct recursion for
passes that re-enter the visitor. Non-recursive uses of `Ast.visit` work.

## A borrowed value or an owned fallback as an argument (0.0.20)

`blood check` refuses this with `[lower] unsupported ownership: BIR ownership rule BorrowedDef: borrowed register defined
by a non-borrowing op`, at the `??`. The left side is borrowed from `items` and the right side is a new value.

```blood
struct Item { keys: Vec<u32> = [] }
fn make() -> Item { Item { keys: [1] } }
fn len_of(i: Item) -> u64 { i.keys.len() }
test "fallback" {
    let items: Vec<Option<Item>> = [.Some(make()), .None]
    assert len_of(items[0] ?? make()) == 1
}
```

Match instead: `if items[0] is .Some(item) { len_of(item) } else { .. }`.
## A default that calls a function inside a recursive struct (0.0.20)

This passes `blood check`, but a test or build that reaches `Norm` is refused with
`[contract] rejected unsupported_type` for all three structs and the function:

```blood
struct Map2 { slots: Vec<Item> = [] }
struct Item { ty: u32, inner: Norm }
fn empty() -> Map2 { Map2 {} }
struct Norm { a: u32 = 0, items: Map2 = empty() }
```

It needs both: the recursion, and a default that calls a function whose result is part of it. Leave out the default
and give the struct a constructor, as `NormalizedType.new()` does.

## A local between two closures in a loop (0.0.20)

This passes `blood check`, but a test or build that reaches `run` is refused with `[lower] unsupported ownership: BIR
ownership rule UseUninit: reading from an uninitialized or already-moved slot`. The message points at the first `l.with`.

```blood
struct Log { n: u32 = 0 }

fn Log.with(mut l: Log, f: |mut u32| -> ()) { f(mut l.n) }

fn run(mut l: Log, f: |mut u32| -> ()) {
    for k in 0..3u32 {
        l.with { mut n => f(mut n) }
        let offset = k + 1
        l.with { mut n => n += offset }
    }
}
```

It takes the loop, a closure that calls the closure parameter `f`, and a later one that captures a local declared in
between. Declare `offset` in front of the first closure, or don't forward `f` into the loop: `luau.codegen` collects what
its `annotate` closure says before it lowers a function.

## Matching on a field of a call's result copies it (0.0.20)

`match a.expr(id).kind { .Call { args, .. } => .. }` borrows when `id` is a parameter that is never assigned, and makes a deep copy
of the enum, with an allocation for each list in it, everywhere else: when `id` was bound by a pattern, a loop or `let`, or is an
expression. `if a.expr(id).kind is .X` and `let .X = a.expr(id).kind else` do the same, even without bindings. It is silent, and `@inline` on
`Ast.expr` doesn't help. These three never copy:

```blood
match a.exprs[id.raw].kind { .. }
let node = a.expr(id)             // then `match node.kind`
match a.expr_kind(id) { .. }      // an accessor that returns `view Expr`
```

`blood profile ENTRY --alloc` lists the copies as `clone<Buf_..>`.

Reduced, without a syntax tree. Each call of `copies` allocates; it should borrow, as it does when `id` is a parameter:

```blood
@derive(Copy) struct Id { raw: u32 }
struct Node { items: Vec<u32> }
fn by_id(nodes: Vec<Node>, id: Id) -> view Node from nodes { nodes[id.raw] }

fn copies(nodes: Vec<Node>, raw: u32) -> u32 {
    let id = Id { raw }
    let sum: u32 = 0
    for x in by_id(nodes, id).items { sum += x }
    sum
}
```

It takes all three: a field of the result, a key that is a struct, and a key that isn't a parameter. With `raw: u32` as the key of
the accessor nothing is copied, nor after `let n = by_id(nodes, id)`. `match`, `is` and even `let v: view Vec<u32> = by_id(nodes,
id).items` copy like `for`; `by_id(nodes, id).items.len()`, `.items[0]` and passing `.items` to a function don't. The result
borrows only from `nodes`, so the lifetime of `id` shouldn't matter.

## A layer that provides itself can't reach `std.os.current_pid` (0.0.20)

`blood check` refuses the layer, not the call: "cannot provide `p.MyHost`: package does not declare capability `.Ffi`". In a package that
declares `ffi`, the message is "cannot provide layer `MyHost` in a non-entry function without holding its service". With `7u32` in
place of the call it is accepted, and so is the call if the layer doesn't provide itself.

```blood
pub service Host default NoHost { fn call(n: u32) -> u32 { 0 } }
pub layer NoHost: Host {}
layer MyHost(n: u32): Host { fn call(x: u32) -> u32 { provide { MyHost(n) } { work(x) } } }

fn work(x: u32) -> u32 needs { Host } { if x == 0 { std.os.current_pid() } else { Host.call(x - 1) } }

pub fn main() -> u8 { provide { MyHost(3) } { if work(2) > 0 { 0 } else { 1 } } }
```

`bluau --codegen-perf` reads `/proc/self/stat` instead.

## What an interpreter loop pays for (0.0.20)

Not refusals, but what `Vm.run` in vm/execute.blood had to work around. All of it was found by counting the instructions of
each opcode; there is no attribute or option for any of it.

- **A `mut` slice parameter.** `fn f(mut regs: [Value])` may replace the slice itself, so the caller has to reload pointer and
  length afterwards, and a length that was a known constant is lost, with every bounds check that depended on it. Pass the
  `Vec` and take the slice again.
- **Copy structs of 16 bytes** go to functions that aren't inlined by address, which forces them into memory. Pass indexes.
- **Writing an element of a `Vec`** tests for shared storage each time, and making a slice of a `Vec` tests for an empty one.
  There is no view with a fixed length, such as `[Value; 256]`, that would need one test for all registers.
- **Branches.** Nothing marks a branch as unlikely or keeps it from becoming a conditional move. `black_box` around the result
  of a jump keeps the branch, which halved the time of loops. `@cold` on the functions that rare paths call made things slower.
- **Small loops in the arms of a `match`** get the registers that the surrounding code needs. Calling a function for them made
  the whole loop faster.
- **Moving a struct** of 96 bytes uses 32-byte loads, which wait for fields that were stored one by one just before. Assigning
  field by field with `black_box` avoids that.

## No way to align a loop (0.0.20)

A function with a loop is aligned to 64 bytes, but the blocks inside it only to 16 or less, and nothing in the language or in
`blood build` changes that. For the interpreter loop it decides up to 10% of the cycles: all opcodes go through one block of 40 to 60
bytes, and the processor (Ryzen 9 7900X) takes longer when it crosses a 64-byte line, the more so the less is in the first one. Which one it is changes with
every edit anywhere in the function, and is the same in every build of the same source.

Measured with copies of one binary in which only this block was moved, least cycles of 8 alternating runs, mean of 4 programs:
within one line 0.97 to 1.04, across two lines 1.02 to 1.13, worst when only the first bytes are in the first line. LLVM has
what is needed (`!llvm.loop.align`, which clang writes for `[[clang::code_align(64)]]`): an attribute for a loop, next to `@align` for types,
would do. `tools/check-dispatch.py` tells which of the two a build got.
