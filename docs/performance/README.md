# Performance

Status: normative for performance work. **The goal: at most 0.6x upstream Luau's cycles (40% less) in every area**, with the
same output. Every area means each line of the table below, and within it every benchmark, not only the mean. Like is compared
with like: interpreter with interpreter, machine code with machine code, one thread with one thread. Gains from more threads
or from profile-guided builds are reported separately and don't count towards it.

Where local tuning runs out before that, change the design: another data layout, another algorithm, work done once instead of
per call, or not at all. If the goal can't be reached somewhere, show by measurement what the limit is and what it would take.

One file per area in this folder records what was measured, what helped and what didn't, so that nobody tries it twice.

## Rules

1. **Measure first.** Start from a profile (`blood profile ENTRY --sample --lines -- ARGS`, `--fn SUBSTR --asm`, `--alloc`,
   `--static`), not from a guess. Say what share of the time a change can win before you write it.
2. **Count work, not time.** Judge by instructions and cycles, which hardly depend on what else the machine does. A change that
   saves instructions but costs cycles (cache misses, mispredicted branches, stores that a load has to wait for) is no win.
   Two builds of the interpreter can differ by 10% in cycles only because of where its dispatch block lies: run
   `tools/check-dispatch.py` on both before comparing, see interpreter.md.
3. **Look at the whole.** Keep a change only if the benchmarks of its area get at least 0.5% better in the mean and none of
   the others gets worse. Complexity has to earn its place: 3% for ten lines is good, 0.5% for three hundred is not.
4. **Change nothing visible.** Output, errors, the order of `pairs`, memory accounting that scripts can see and limits stay as
   they are. Run the comparison with upstream for your area after each step, not at the end.
5. **Stay safe.** No `std.Unsafe` or `ffi` outside `native/`. A bounds check goes away because the compiler can prove it, for
   instance through a slice of known length, not because it is assumed.
6. **Prefer less work to faster work.** In this order: don't do it, do it once, do it on fewer objects, do it closer in memory,
   and only then make the instructions cheaper.
7. **One commit per win,** with the numbers before and after in its message. Revert what didn't help, and write that down.

## What costs in Blood

See "What an interpreter loop pays for" in [blood-issues.md](../blood-issues.md). In short:

- A `mut` slice parameter makes the caller reload pointer and length. Pass the `Vec`, or indexes.
- A struct goes to a function that isn't inlined through memory, however small it is, unless its only field is an integer or
  another such struct. Pass its parts or an index, or pack it: `struct IrOp { raw: u32 }` with methods for the parts.
- `@inline` is ignored for functions of another compilation unit, also for tiny ones. Accessors need `@inline(always)`.
- Reading an element of a `const` array of `str` clones the whole array. Use a `match`, or numbers.
- `.clone()`, `get` on a `Vec` or `Map`, and slices without `: view` can allocate. `blood profile --alloc` shows where.
- **`f(a, id).field` clones the field**, with all its vectors, if `f` returns a view of a struct and one of its other arguments
  is a struct that isn't a parameter of the current function (a name from a pattern, a loop variable, a local, a temporary).
  `match`, `if .. is`, `for .. in` and `let` on it all do. No copy happens if the accessor returns a view of the field itself, if
  its key is a plain `u32`, or after `let n: view T = f(a, id)`. So use `ast.expr_kind(id)`, not `ast.expr(id).kind` (that alone
  made the compiler 20% faster), and bind `let n: view NormalizedType = normalizer.normal(id)` before reading its fields.
- Each write to an element of a `Vec` tests for shared storage. Take `slice_mut` once outside the loop.
- A `match` on an enum with payload copies the payload unless you match on a view of it.
- Small functions: `@inline` helps when it removes a memory round trip, and hurts when it adds a spill to a hot function.
- Storing a struct field by field and loading it whole right after stalls. Keep the widths the same.

## Where things stand (2026-12-23, before this phase)

Ratios to upstream 0.751, a plain CMake release build; below 1 is faster.

| Work | Instructions | Cycles | Memory |
|---|---:|---:|---:|
| Start | 0.3 to 0.5x | 0.4x | 1x |
| Parse, 1.3 MB | 1.3x | 1.0x | 1x |
| Compile, 0.4 to 1.3 MB | 1.6 to 1.8x | 1.3 to 1.5x | 1.3 to 1.9x |
| Generate machine code | 1.8x | 1.75x | 0.9x |
| Syntax tree as JSON | 0.4x | 0.4x | 0.8x |
| Type check, new solver | 0.7 to 1.4x | 0.5 to 1.3x | 0.5 to 0.7x |
| Type check, old solver | 1.6 to 1.9x | 1.0 to 1.9x | 1 to 1.4x |
| Interpret, time over 150 benchmarks | | 1.2x | |
