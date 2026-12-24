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
   Measure only what `tools/build.sh` built: it aligns the interpreter's code, which makes about 6%, and a plain `blood build`
   doesn't. A build from before e083cd4 can't be compared with one from after it. See build.md.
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
- **Copying a value that was just written in parts stalls.** The CPU can't take a load out of two waiting stores, so it waits
  until both are in the cache, which takes many cycles. An enum with a payload is written as a tag and a payload, and a struct field by
  field, but both are copied as a whole: into a list, out of it, or as an argument in memory. Work lists do this for every
  entry. Keep such values in one `u32` or `u64` (`NodeKey` is a type or a pack in one number), and flags in the same number as
  what is read together with them. On AMD, `perf record -e ls_bad_status2.stli_other:u` shows where it happens, a few
  instructions late. The type checker did this 1.4 to 4 times as often as upstream, depending on the file. Work lists of numbers
  and inlined accessors together saved it 2.9% of its cycles.
- `Map` and `Set` make four allocations for their first entry, and an empty one takes 128 bytes. For many small ones, see below.

### Collections for few entries

In `analysis/`, for any package that depends on it. Both allocate little or nothing while they are small, which most are.

- **`NodeSet`** ([type_or_pack.blood](../../analysis/type_or_pack.blood)): a set of types and packs, for what a walk has seen. The
  first eight are in the set itself, where one vector comparison finds them. A larger set has one hash table.
- **`SmallMap<K, V>`** ([small_map.blood](../../analysis/small_map.blood)): a map from ids that keeps the order of insertion, with
  the methods of `Map` except for removing one entry. It compares up to eight keys one by one, and has one hash table for more.
  A key needs `DenseId` ([node_map.blood](../../analysis/node_map.blood)), a trait of two short functions.

If walks can share memory, a list of marks with the number of the last walk is cheaper still: see `InstanceWalk` in
[type_function_instances.blood](../../analysis/type_function_instances.blood).

## Where things stand (2026-12-24)

Ratios to upstream 0.751, a plain CMake release build; below 1 is less. Means of `perfsuite` on a core of its own, with the worst benchmark
in brackets. Before this phase, parsing took 1.0x the cycles, compiling 1.3 to 1.5x, machine code 1.75x and type checking 0.5 to 1.9x.

| Work | Instructions | Cycles | Memory |
|---|---:|---:|---:|
| Start | 0.25x | 0.33x | 0.67x |
| Parse | 0.41x | 0.47x (0.59x) | 0.98x |
| Compile | 0.38x | 0.35x (0.47x) | 0.95x |
| Generate machine code | 0.59x | 0.48x (0.59x) | 0.78x |
| Syntax tree as JSON | 0.21x | 0.20x (0.26x) | 0.58x |
| Type check, new solver | 0.33x | 0.25x (0.42x) | 0.51x |
| Type check, old solver | 0.40x | 0.34x (0.40x) | 0.89x |
| Scripts, default settings on both sides | 0.43x | 0.47x (1.03x) | 0.99x |
| Scripts, machine code on both sides | 0.93x | 0.92x (1.68x) | 0.89x |
| Scripts, interpreters only | 1.49x | 1.11x (1.53x) | 0.86x |

Single benchmarks move by some percent with the load of the machine. In the first run, parsing the conformance scripts took 0.73x and machine
code for chess 0.65x; in three repeats both took at most 0.59x.
