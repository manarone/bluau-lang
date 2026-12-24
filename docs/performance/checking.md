# Checking, linting and printing

The final passes over a module: `analysis/type_checker2/`, `analysis/non_strict_type_checker.blood`, `analysis/linter/`, the
printer of types and errors, the require tracer, and what `bluau-analyze` writes.

## Where it stands

Whole runs of `bluau-analyze` with all areas together, on the merge of 2026-12-24 (`perfsuite analyze`): 0.40x upstream's
instructions in the mean, from 0.17x (new `air`) to 0.66x (old `richards`), and 0.74x its memory. Before this phase it was
0.99x and 0.76x. Most of that is the work of other areas; the table below is what this one did.

Cycles in millions, ours / upstream's, by phase, on 2026-12-24 after the printer had landed (`perf` with call stacks, `-j1`).
These were taken on cores that other builds shared, so read them as "about": phases under 2 M vary by half.

| Module | Lint | Check (with copying errors) | Print |
|---|---:|---:|---:|
| strict `typeset` | 2.2 / 9.7 | 26 / 83 | 1.2 / 1.1 |
| strict `zef` | 0.7 / 7.9 | 67 / 252 | 5.5 / 333 |
| strict `air` | 6.2 / 60 | 303 / 608 | 40 / 96 |
| strict `cdx` | 0.4 / 3.3 | 78 / 500 | 1.0 / 5.9 |
| strict `chess` | 0.3 / 4.0 | 20 / 52 | 0.7 / 7.1 |
| strict `regex` | 1.1 / 7.1 | 21 / 49 | 0.4 / 0.6 |
| strict `markdown` | 0.3 / 3.0 | 9.9 / 15 | 0.4 / 0.1 |
| nonstrict `air` | 5.8 / 60 | 20 / 19 | 1.6 / 0.5 |
| nonstrict `typeset` | 1.7 / 11 | 4.6 / 4.6 | 0.1 / 0.1 |
| `air`, old solver | 3.9 / 75 | | |

Linting is at 0.05x to 0.4x everywhere it takes more than a million cycles. The strict check is at 0.16x to 0.67x. **The
nonstrict check was even with upstream** at that point. Three commits after that take work out of it (pooled contexts, known
globals, sets of types as bits), but it wasn't measured by phase again: in instructions of the whole run they gave 1 to 2%.

## What helped

| Change | Effect |
|---|---|
| One walk over the syntax tree for all lint rules | -8.6% instructions of `perfsuite analyze`, -10 to -28% with the old solver. Linting `air`: 196 to 17 M cycles |
| Remember the text of each type while errors are printed | `air` prints 22,655 types with 1,731 texts, `chess` 719 with 41 |
| One buffer and a small table of marks in the printer | with the line above: strict `zef` -37% instructions, strict `chess` -25%, strict `air` -16% |
| Look for `require` in the list of expressions, and walk only to the calls | `air` 5.3 to 1.1 M cycles, old `air` -3% instructions |
| Contexts of the nonstrict checker as ids of pooled maps | new `typeset` -1.5% instructions |
| Answers for literals, leaf types and other obvious types without subtyping, reduction or normalization | strict `typeset` -7% with the printer, not measured alone |
| Ask once for known globals, and for the type functions of the functions around an expression | strict `air` -4%, new `air` -1%, with the line above in its final form |

### How the linter works now

`linter/walk.blood` visits each node once, in the order of upstream's visitors, and every rule looks at it there. Where a
visitor of upstream skips a part of the tree, a field of `Linter` says so while the walk is in there (`skips_lines`,
`is_dead` and others). The order of warnings within a rule is upstream's, and the end sorts them by place anyway.

- Rules that need the whole file collect into vectors that are indexed by the ids of names and locals, and report at the end.
- `LintGlobalLocal` visits the condition of `repeat` before its body, and all others after it. So uses of globals go into a
  list of events, and `repeat` swaps the two parts.
- Checks for duplicate keys and functions compare hashes first. Only if two are equal does the code run that finds out which.

### How the printer works now

- Marks for "inside of it", "seen", "contains itself" and "has a name" are in one hash table of 8-byte entries
  (`type_marks.blood`) that is emptied by counting up. Types that refer to nothing never get in.
- Options of unions are printed at the end of the one buffer and sorted by moving ranges, instead of a string for each.
- Text that nobody can see any more isn't made: loops stop at the length limit.
- `MessagePrinter` keeps the text of each type for as long as the store doesn't change.

## Limits count too

Upstream's normalizer fails when its caches have more than 100,000 entries, and says "Code is too complex to typecheck!". A
strict script with that many literals gets there. So a shortcut around `normalize` has to go through
`Normalizer.count_normal`, which counts the type as if it was in the cache. A first version of the shortcuts didn't, and
reported the error two lines later than upstream. No file of the corpus is large enough to show it.

## Tried and dropped

- **Knowing in advance which names are deprecated, without telling anyone.** The linter only looks at members whose names were
  noted in the store. The first version noted them on one path only, and a type that a host builds by hand lost its warnings.
  Reading the flag from the types instead was written too, but dropped for the present rule: whoever inserts a deprecated
  property or function by hand has to say so (see `Property.deprecated`).
- **Skipping normalization without counting it.** See "Limits count too".
- **Stopping at 16 calls in the require tracer** and walking everywhere with more. A binary search over the places of the calls
  made the exception unnecessary.

## What is left

- **The old solver takes 1 to 3% more instructions with this branch than without it** (`typeset` 93.9 to 96.7 M, `richards`
  +3.1%), while cycles were the same within the noise. It was there after the printer and after each merge, and I didn't find
  the cause: nothing of the printer or the checker runs in these files, so it may be how the compiler divides or inlines the
  package. It is small next to what the old solver gained since, but it is there. `perf record -e instructions:u` with a period of 200,003 over 40 runs of a build with and one without should show it.
- `--annotate` was only compared for its output, never for its speed. `enclosing_scope` in `type_attach.blood` goes through all
  scopes of the module for each local, as upstream does.
- Errors are copied into the interface twice (`check`, then `finish_group`), as upstream does. The second copy is about 0.5%
  of strict `zef`. Leaving it out changes the ids of types, and with them the names `t1`, `t2`.
- In the strict check, what is left is subtyping (a third of `air`), overload resolution (15%) and looking up locals through
  the chain of scopes (3%). A table from a local to its scope would do away with the last.
- The checker prints types into errors while it runs, without `MessagePrinter`, because the store changes in between. With
  `TypeStore.changes` it could keep texts too.

- `parity analyze --mode=strict` has one difference, tests/conformance/events.luau: upstream numbers the recursive types of a
  type longer than 500 characters otherwise (`t9` for our `t3`), in the same way each time. It is older than the new printer.
  See "Maps keyed by address" in [differences.md](../differences.md).

## Asks

- **Frontend:** with several threads, strict mode names cyclic types differently from run to run (`t1 where ..` or
  `t3 where ..`): 5 of 12 runs of vibemark67/charonvg-rgba-classes.luau. With `-j1` it is always the same.
- **Whoever adds an id type:** two ids with a public `.raw` can be mixed up without an error. `names[prefix.raw]` with the id of
  a prefix compiled, and made the linter report used imports as unused in 26 files of the corpus.
