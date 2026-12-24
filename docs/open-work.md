# Open work

Known gaps, with what is known about them. Delete an entry in the commit that closes it.

- **Speed of scripts.** Everything else takes at most 0.6x upstream's CPU cycles in each benchmark of the suite. Scripts take 0.47x with
  the default settings, where upstream interprets, but machine code takes 0.92x upstream's and the interpreters alone compare at 1.11x
  (means of 37 benchmarks). docs/performance/interpreter.md shows why the interpreter can't reach 0.6x everywhere, native.md what is left there.
- **Machine code on A64.** It needs `ir_lowering_a64` with this VM's layout, like `ir_lowering_x64/bluau_*.blood`, and a machine to test it
  on. Until then `--codegen` interprets there.
- **Collections after many objects lived at once.** A pool never gets smaller, and each cycle sweeps all of its slots. After 4 million closures
  were alive, a script that keeps 100 KB of them runs cycles that take five times as long as before (append 2e7 numbers to a table, then
  create closures, with `--codegen`). Upstream gives empty pages back.
  After 20 stack overflows that each left some ten thousand buffers, each `collectgarbage()` takes about 0.2 ms instead of 0.014.
- **Depth of library functions.** At the limit of nested calls, some library functions that run without a call frame, for example
  `s:sub()`, `math.random()` and `ipairs(t)`, still work one call deeper than upstream's, so the error names another call.
- **Stack use of `bluau-analyze`.** On a two-line strict script, varying the Linux stack limit in
  steps of 8 or 16 KiB, ten runs out of ten reported the expected error at 80 KiB, down from
  120 KiB. Upstream did so at 48 KiB. At 72 KiB the port succeeded once, at 32 KiB upstream
  succeeded nine times. Environment size and stack layout affect the threshold. Keeping the
  two cache entries off the stack reduced the frame of `record_result` from 40,264 to 8,072
  bytes and that of `check_build_item` from 41,400 to 2,984. The next largest frames include
  `check_old_solver`, `generate_module` and `load_builtin_source`, all about 8 KiB. Measure
  the deepest live chain before changing how these functions move module data.
- **Memory that the system refuses.** Under `ulimit -v 2500000`, `print(pcall(function() local t = {} while true do t[#t + 1] = {} end end))`
  prints `false not enough memory` upstream. `bluau` stops with the trap `arena_out_of_memory` and status 101, because a Blood
  allocation can't fail. Without a limit the system kills both. The VM already raises this error when an allocation is larger than
  `heap.alloc_limit`, and type functions keep that at what is left of a budget: a command could do the same with `RLIMIT_AS`.
