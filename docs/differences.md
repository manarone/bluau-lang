# Known differences from upstream

Everything else is meant to be identical. A difference belongs here only if it is deliberate, with its reason.

- **Names.** The commands are `bluau`, `bluau-ast`, `bluau-compile` and so on, so they can be installed next to upstream's.
  Their arguments and output are the same, apart from their own name in messages. The language is still Luau: `_VERSION`,
  `.luau` files, `.luaurc` and the `@luau` packages keep their names.
- **Trigonometry.** `math.sin`, `cos`, `tan`, `asin`, `acos`, `atan` and `atan2`, and `vector.angle`, are correctly rounded
  here. glibc's are not, and differ in the last bit for about one argument in 400 to 1,500. Its code for them is under
  the LGPL, so it can't be ported into this MIT-licensed repository.
- **NaN payloads.** `math.floor` and `math.ceil` of a signaling NaN, and `math.map` with several NaN arguments, can return a
  NaN with other payload bits.
- **Strings of more than 700 MB.** A buffer in which upstream builds a string grows by half each time, and "string too
  big" is about the buffer. So `string.gsub`, `string.format`, `string.pack` and `table.concat` can fail there for a
  result of about 700 MB, depending on the sizes of the parts. Here they fail when the result itself exceeds 1 GiB.
- **Heap snapshots.** The JSON writer quotes class names. Luau 0.751 writes the name without quotes,
  making a snapshot with a class invalid JSON.
- **Time zones.** Leap-second zones (`right/`), `TZDIR` and a `posixrules` file are not supported. A `TZ` string without
  rules gets the current rules of the United States.
- **Crashes.** `bluau-ast` prints its errors and fails with status 1 where `luau-ast` crashes: when a file reaches
  the limit of 100 syntax errors. `bluau-bytecode` appends each script's summary to its output. Upstream indexes
  an empty vector after reserving space and can crash on valid files. A cyclic table returned by a configuration
  file is rejected because upstream recurses until the host stack overflows.
- **0xffffffffffffffff.** Upstream warns that this literal is imprecise or not depending on whether an earlier number, also in another
  file, left an error in `errno`. We don't warn.
- **Large annotations.** `bluau-analyze --annotate` leaves out an annotation of more than 1,000,000 types, and after 4,000,000 in a
  file every one of more than 1,000. A type is written out at each use, so upstream runs out of memory on such files.
- **Type packs in annotations.** For a table type that has type packs as parameters, upstream's `--annotate` writes them past the end
  of a list, over the name that it allocates next. With `type a<b...> = {x: number}` and `local g: (a<T...>, T...) -> T...` in a
  function `f<T...>` it prints `(a,...)->(...)`. Here it is `(a,T...)->(T...)`.
- **Interactive input.** A Blood terminal editor handles history, navigation and completion. Its prompts use plain
  text and it omits isocline's syntax colors, brace highlighting and completion menu. The history file is
  `~/.bluau_history`, with the same escaping as isocline.
- **Profiling.** `--profile` samples at VM interrupt points using elapsed time. This keeps the VM on one thread.
  Timing and stack attribution can vary from upstream's timer thread.
- **Machine code.** `bluau` compiles functions that run a lot unless `--no-codegen` is given, where `luau` needs `--codegen-lazy`
  for that. `--codegen` and its variants execute machine code on x64 Linux only. Elsewhere they print the warning of a Luau
  build without support and interpret. The code is another one than upstream's, so `--dump-promotion` gives other sizes. Hooks that
  call C functions by their address (`CALL_ATOMIC_*`) can only be printed. A loop over `next` or a call of a builtin like `table.unpack`,
  either of them taken from a local, can use what the register held before in upstream's machine code, and even call it. Ours does
  what the interpreter does. It also gives the interpreter's numbers, where upstream's can differ in the last bits: `math.lerp`,
  `vector.lerp`, `vector.dot` and `//` with vectors. `math.sin` and others can differ in the last digit, with and
  without machine code, because they are ported too.
- **Folder order.** A command given a folder visits its files in sorted order. Upstream visits them in the order the file
  system returns them, which differs between machines.
- **Maps keyed by address.** Where the type checker of upstream goes through a hash map of pointers, its results change from
  one run to the next. Ours are those of insertion order. It matters for modules that make more constraints than the solver's
  limit, for the names `t1`, `t2` of cyclic types, for the order of members in some unions and intersections, and for which
  generic a failed instantiation is reported for. Where autocomplete finds several bindings of one name in a scope, ours takes the
  newest, and upstream nearly always does.
- **Suggestions are text.** The names that autocomplete suggests are UTF-8: other bytes in a table key become U+FFFD.
- **Warnings at the same place.** Several warnings of one rule at one place keep the order of the source here, for example one
  for each `return` of a function that can also end without. Upstream's sort may exchange them in a file with more than 16 warnings.
- **The line of a stack overflow.** Most library functions run without a call frame of their own here, which makes them faster. So
  when a recursion reaches the limit of 20,000 calls, the error comes at the next call of a Luau function, where upstream reports
  it at a call of a library function in front of that. The message and the depth are the same. Next to the limit of 200 native calls
  inside each other, a loop over `string.gmatch` can still run where upstream already fails.
- **When the collector runs.** A step of a collection can come a little earlier or later than upstream's, because upstream also counts
  the buffers in which it builds strings. Scripts can see it in `gcinfo()`, in weak tables before a full collection, and in where
  a key goes that was removed and added again, which changes the order of `pairs`. With the same collections at the same places the
  order is the same. An example: after `local t = {one = 1, two = 2, three = 3} for i = 1, 2 do t.old = nil end` both list one,
  three, two, and with `collectgarbage()` in the loop both list three, one, two.
