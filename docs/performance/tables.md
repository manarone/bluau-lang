# Table access and metatables

Owner of this file: the `tables` area (vm/table.blood, vm/access.blood, vm/vmtable.blood, vm/tm.blood, vm/vmutils.blood, vm/class.blood and
the arms of the interpreter that access tables). State: work in progress.

## How it is measured

One script per operation runs it 16 times per iteration, so what remains is the operation and its dispatch. `getks` is GETTABLEKS, `gett`
GETTABLE, `sett` SETTABLE and so on. Instructions depend on nothing but the build. Cycles vary by 5 to 15% on the shared machine, so
small differences in them say nothing.

## What helped

- **One function per kind of access, with everything in registers** (vm/access.blood). The lookups through `__index` and `__newindex` were
  chains of small functions that passed 16-byte values through memory and looked up the hash of the name, and of `"__index"`, in the
  string pool each time. Now a string key comes with its hash in the upper half of one register, a value goes back in two registers
  (the slot to remember is in bits that the type doesn't use), and `field_get` needs no stack, because everything unusual is a tail
  call. Instructions per operation, without the fast paths of the loop: fractional number as key 296 to 209, large integer 247 to 197,
  string 179 to 134, table 212 to 169, number through `__index` 269 to 214.
- **Names keep their hash**: string constants of a function in `Value.extra`, keys of nodes in `Node.kextra`. Growing a table and resolving a
  collision no longer read the string pool.
- **Integer keys** are recognized by adding 2^52 - 1: the low bits of the sum are the index less one, and subtracting it again gives the key
  back exactly if it was an integer. This needs no conversion in either direction, and no key at or above 2^32 passes for a small one.

## What did not help

- **Weights on branches.** Blood lays out the failure edge of a call as rare. `fn likely(c: bool) fails { Rare }` with
  `try { likely(a)?; likely(b)?; .. } catch { Rare {} => {} }` therefore moves slow paths behind the fast ones, which nothing else in the language can.
  In a small function it also keeps spills out of the fast path. In the interpreter loop it did not: hits got 7 to 10% more
  instructions than with plain conditions, because the loop has more live values than registers and LLVM split them differently.
- **No calls in the arms** of the loop, leaving everything but the hit to a function that takes the whole VM: 6 instructions fewer for a hit,
  about 110 more for every miss, since the loop has to load its views of code, constants and registers again.

## Known noise

- A single loop can take 3 times the cycles in one build and not in the next, with the same instructions: `test_MT_OOP_field_access` had
  1.75 mispredicted branches per iteration in the build of 14d11c2, and none in the same code with symbols. The loop has one
  indirect jump, and the history that the processor predicts it from can collide. Look at the counter of mispredictions
  before believing such a number.
