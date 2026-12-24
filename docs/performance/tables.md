# Table access and metatables

Owner of this file: the `tables` area (vm/table.blood, vm/access.blood, vm/layout.blood, vm/vmtable.blood, vm/tm.blood, vm/vmutils.blood,
vm/class.blood and the arms of the interpreter that access tables).

## How it is measured

One script per operation runs it 16 times per iteration, so what remains is the operation, its operands and the dispatch. `getks` is
GETTABLEKS, `gett` GETTABLE, `sett` SETTABLE and so on. Instructions depend on nothing but the build. Cycles vary by 5 to 15% on the shared
machine, so small differences in them say nothing. All numbers are of the interpreter, `--no-codegen`.

## What helped

### Values in registers, hashes that come along

- **One function per kind of access, with everything in registers** (vm/access.blood). The lookups through `__index` and `__newindex` were
  chains of small functions that passed 16-byte values through memory and looked up the hash of the name, and of `"__index"`, in the
  string pool each time. Now a string key comes with its hash in the upper half of one register, a value goes back in two registers
  (the slot to remember is in bits that the type doesn't use), and `field_get` needs no stack, because everything unusual is a tail
  call.
- **Names keep their hash**: string constants of a function in `Value.extra`, keys of nodes in `Node.kextra`. Growing a table and resolving a
  collision no longer read the string pool.
- **Integer keys** are recognized by adding 2^52 - 1: the low bits of the sum are the index less one, and subtracting it again gives the key
  back exactly if it was an integer. This needs no conversion in either direction, and no key at or above 2^32 passes for a small one.
- **One loop moves the nodes** when a table grows (`move_nodes`), for all kinds of keys. It was one call per node.

### Layouts

A name that a table doesn't have costs more than one that it has: every method call and every access to a class looks into the object
first, finds nothing, and goes on with the metatable. Guessing the node, as upstream does, helps only for what is there.

So a table knows its layout (vm/layout.blood): a number that says which keys are in which nodes. Two tables that got the same names in the
same order have the same one, because every step from a layout to the next is remembered. An instruction remembers the layout that it saw
last, in the half of AUX that the index of the constant doesn't need, and

- finds the field after one comparison of two numbers (GETFIELD, SETFIELD),
- knows that the table doesn't have it, and goes straight to `__index` (GETBEHIND, METHOD),
- adds the field without looking for it, and writes the next layout into the table (ADDFIELD).

The layout also says where every name goes when the hash part grows for one more. The first table that grows like that leaves the new nodes
as a pattern (`Layouts.growths`), and the next ones copy it and move their values: no hashing, no collisions. That made growing cheaper
than without layouts, after it had been 40% dearer.

A field without a value is an ordinary case (`packet.link = nil`), and dear if it is forgotten: instructions that took it for a miss went
through the slow function each time, 643 instead of 255 instructions for setting a field to nil and back.

Tables that are used as maps, or got too large, have no layout, and instructions that meet them, or many different layouts, become
Luau's own again: one of eight changes does that, whichever instruction it hits, so nobody has to count.

Two things that are easy to get wrong:

- The collector replaces a name without a value by a dead key, but the table keeps its layout, because another one with this layout
  still has the name. So nobody may conclude from a table with a dead key that tables of its layout don't have the name
  (`has_key_or_dead`). The conformance tests don't notice this mistake; the generator `fields` of tests/fuzz does, in 1 of 200 programs.
- Whoever writes a node by itself has to write the hash of its name, and the table's layout, or 0. The heap check of
  `BLUAU_VM_STRESS=1` compares all tables of a layout with each other, and every name with its hash.

### Arms for arrays

- GETTABLE and SETTABLE start as GETINDEX and SETINDEX, whose arms know only numbers in the array part. Everything else is one call, which
  puts Luau's instruction back if the key isn't a number, and for one out of eight otherwise. Luau's instruction has to find array elements
  by itself as well: without that, `LargeTableSum` took 40% more cycles, because a few misses had turned its instructions into Luau's.

## Numbers

Instructions per operation. "Before" is 4e4a344, the main line before the first step of this area (with a star: b7d9997, after the
first step), "now" is a353137. Upstream's cycles were measured in another session than ours.

| | Operation | Upstream | Before | Now | Cycles now, to upstream |
|---|---|---:|---:|---:|---:|
| `getks_hit` | field of the table itself | 46 | 72 | 62 | 1.4x |
| `getks_poly` | the same, tables of four layouts | 90 | 142 | 122 | 1.6x |
| `getks_none` | field without a value | 79 | 149* | 64 | 0.7x |
| `getks_nil` | field that is nowhere | 74 | 155 | 52 | 0.7x |
| `getks_index` | field behind `__index` | 225 | 232 | 125 | 0.6x |
| `getks_index2` | field two tables behind | 324 | 306 | 279 | 1.1x |
| `getks_nil_mt` | nowhere, with `__index` | 226 | 229 | 208 | 1.1x |
| `getks_proxy` | userdata with an `__index` table | 226 | 366 | 343 | 1.9x |
| `getks_func` | `__index` is a function | 355 | 733 | 674 | 2.2x |
| `getks_vec` | component of a vector | 42 | 71 | 34 | 1.1x |
| `getglobal` | global variable | 33 | 69 | 56 | 1.6x |
| `namecall` | method call, with the call itself | 244 | 426 | 397 | 1.5x |
| `gett_num` | array element | 40 | 69 | 63 | 1.5x |
| `gett_num_mt` | the same, table with a metatable | 106 | 206 | 63 | 0.4x |
| `gett_str` | computed name | 100 | 203 | 87 | 0.8x |
| `gett_hashint` | large integer | 153 | 271 | 206 | 1.2x |
| `gett_frac` | fractional number | 159 | 307 | 217 | 1.4x |
| `gett_table` | table as key | 107 | 235 | 147 | 1.3x |
| `gett_vec` | vector as key | 196 | 529 | 318 | 1.3x |
| `setks_hit` | write to a field | 58 | 120 | 107 | 1.0x |
| `setks_toggle` | write nil and then a value | 157 | 370* | 255 | 1.3x |
| `setks_new` | empty table and two new fields | 728 | 1165 | 600 | 0.7x |
| `grow8` | empty table that grows for eight fields | 3511 | 4964* | 3813 | 0.9x |
| `setks_newindex` | field behind `__newindex` | 244 | 385 | 324 | 1.0x |
| `setks_func` | `__newindex` is a function | 348 | 835 | 786 | 1.6x |
| `setglobal` | write to a global variable | 49 | 122 | 102 | 1.3x |
| `sett_num` | write to an array element | 56 | 110 | 100 | 1.2x |
| `sett_num_mt` | the same, table with a metatable | 131 | 279 | 105 | 0.6x |
| `sett_str` | write to a computed name | 125 | 245 | 122 | 0.8x |
| `sett_table` | write with a table as key | 132 | 277 | 224 | 1.3x |
| `append` | `t[#t + 1] = v` | 177 | 255 | 240 | 1.1x |
| `oopnew` | `setmetatable({x = .., y = ..}, C)` | 555 | 555 | 520 | 0.7x |

Whole programs, a353137 without its last merge against b7d9997, the main line then: 6.8% fewer cycles in the mean of 20 programs, least of 4
alternating runs, from 1.23x to 1.15x of upstream's. Instructions stay the same (-0.8%). Cycles are between -16%
(mesh-normal-scalar) and +3% (crypto-aes). richards isn't among the 20; it has 11% fewer instructions.

## What did not help

- **Weights on branches.** Blood lays out the failure edge of a call as rare. `fn likely(c: bool) fails { Rare }` with
  `try { likely(a)?; likely(b)?; .. } catch { Rare {} => {} }` therefore moves slow paths behind the fast ones, which nothing else in the
  language can. In a small function it also keeps spills out of the fast path. In the interpreter loop it did not: hits got 7 to 10% more
  instructions than with plain conditions, because the loop has more live values than registers and LLVM split them differently.
- **No calls in the arms** of the loop, leaving everything but the hit to a function that takes the whole VM: 6 instructions fewer for a hit,
  about 110 more for every miss, since the loop has to load its views of code, constants and registers again. It is worth it only where the
  instruction changes when it misses, as the ones above do.
- **A view of the table pool in the loop**, like the one of the registers. It saves the test for shared storage in every write and one load in
  every read, but it is two more values that live everywhere: array reads got 6 instructions cheaper, field reads 5 to 10 more
  expensive, and the dispatch block moved closer to using the stack.
- **A call in the arm that has the hit of an array write**, to assign to other keys without loading the views again: such assignments took 13%
  fewer instructions, and writes to arrays 10 more each.
- **Several small calls in place of one** in GETTABLE and SETTABLE, one per type of the key: the loop ran out of registers, and the dispatch
  block stored the instruction on the stack.
- **Arguments for the slow call.** What an arm hands to its slow function is prepared before the hit is ruled out, as the `interpreter` area
  found. The arms above pass the instruction and its position, and the function reads the registers itself: 3 to 6 instructions fewer
  per hit, about 35 more for `__index` functions, which always take that way.
- **Reading the instruction again after a call**, so that it doesn't have to live across it: 1 to 7 instructions more for nearly every operation.

## The register that the opcode took

With all arms of this area in it, the loop had run out of registers: the dispatch stored one on the stack, and an empty loop took 26 instead
of 23 instructions. The reason was the line after the match, which looks at the opcode again to find special instructions that failed. The
compiler kept the opcode from the dispatch for it, in a register that survives calls, through every arm that can get there. With
`black_box` it takes it from the instruction again. If the stack comes back into the dispatch (`tools/check-dispatch.py`), look for more
such uses: other arms compare the opcode too.

## Known noise

- A single loop can take 3 times the cycles in one build and not in the next, with the same instructions: `test_MT_OOP_field_access` had
  2.3 mispredicted branches per iteration in two builds and none in others. All of them are the one indirect jump of the dispatch: its history
  can be the same for two instructions that alternate, and then every prediction is the target of the other one. Look at the counter
  of mispredicted indirect jumps (event 0xca on Zen 4) before believing such a number.

## What is left

**Hits stay above 0.6x of upstream's cycles in the interpreter.** An array read takes 63 instructions, 13 of them the dispatch, about 45 the
arm, and the rest the loop around it. Upstream takes 40 for all of it. What the arm does: decode three operands, look at two types, load the
table from the pool with its bounds check (5 instructions; upstream has a pointer), turn the key into an index and back, compare with the
length, look for nil and copy 16 bytes. 0.6x of upstream's work would be 24 instructions, not even twice the dispatch. interpreter.md has
the measurement for it: with one opcode for the whole body of `matrixmult`, which reads arrays four times per iteration, and every check in
place, the loop is at 0.83x, and only without any dispatch in it at 0.52x. So this takes loop bodies that run without dispatch, or machine
code, which is the default for whatever is hot.

What is behind `__index`, in tables with a metatable, and new fields are where upstream does more than one step, and there the interpreter is
at 0.6x to 1.0x now.

Worth doing:

- **Functions as `__index` and `__newindex`** (2.0 to 2.2x). Half of the 670 instructions find the metamethod, twice, and build the frame. Much of
  the other half goes into leaving the inner loop twice, to enter the function and to come back. Finding it once and returning
  within the loop, like other returns do, should save 100 to 150 (an estimate).
- **Writes** (1.2 to 1.5x for hits): see Asks.
- **Objects and vectors as keys** (1.3 to 1.7x): a third of it is the loop, which loads its views again after an assignment; `calls` changes that.
- **Several classes at one place**: an instruction remembers one layout. A second one in a table of the function would keep places with
  two classes from becoming Luau's own instruction. `getks_poly` would then take about 75 instead of 122 (an estimate).
- **Leaving the loop after a miss**: the arms for hits do that now. The `interpreter` area expects no gain from it; it wasn't measured by
  itself.

## Asks

- `gc`: with all parts of tables in two pools, writes test one `Vec` for shared storage instead of two. That is about 25 of the 73
  instructions of an array write, and 20 of the 80 of a field write.
- `native`: machine code guesses nodes as before, and could compare layouts as the interpreter does. It has to set the layout in AUX to
  0xffff when it changes the node (`emit_patch_slot` does).
